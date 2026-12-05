"""Collect a bounded pilot of public GitHub issues with seven-day response labels."""
import argparse
import os
import re
from datetime import datetime, timedelta, timezone

import httpx

BASE = 'https://api.github.com'
REPOS = ['pallets/flask', 'fastapi/fastapi', 'psf/requests', 'pandas-dev/pandas']
TEAM = {'OWNER', 'MEMBER', 'COLLABORATOR'}


def timestamp(value):
    return datetime.fromisoformat(value.replace('Z', '+00:00'))


def is_bot(user):
    return user.get('type') == 'Bot' or user.get('login', '').lower().endswith('[bot]')


def qualifies(issue, comment):
    author = issue.get('user') or {}
    commenter = comment.get('user') or {}
    return (comment.get('author_association') in TEAM
            and commenter.get('id') is not None
            and author.get('id') is not None
            and commenter['id'] != author['id']
            and not is_bot(commenter)
            and timestamp(comment['created_at']) >= timestamp(issue['created_at']))


def make_label(issue, comments, observed_at):
    created = timestamp(issue['created_at'])
    deadline = created + timedelta(days=7)
    if observed_at < deadline:
        raise ValueError('Issue is too recent to label')
    times = [timestamp(c['created_at']) for c in comments if qualifies(issue, c)]
    first = min(times, default=None)
    return first is not None and first <= deadline, first


class GitHub:
    def __init__(self, client):
        self.client = client

    def get(self, path, params=None):
        response = self.client.get(BASE + path, params=params)
        if response.status_code in (403, 429):
            raise RuntimeError('GitHub rate limit or access denial. Retry later or use a token.')
        response.raise_for_status()
        return response

    def comments(self, repo, number):
        result = []
        # Never silently label a truncated comment history as a negative.
        for page in range(1, 11):
            response = self.get(f'/repos/{repo}/issues/{number}/comments',
                                {'per_page': 100, 'page': page})
            payload = response.json()
            if not isinstance(payload, list):
                raise ValueError('Unexpected comments response')
            result.extend(payload)
            if 'next' not in response.links:
                return result
        return None

    def sample(self, repo, start, end, limit):
        response = self.get('/search/issues', {
            'q': f'repo:{repo} is:issue created:{start}..{end}',
            'sort': 'created', 'order': 'desc', 'per_page': limit})
        data = response.json()
        if data.get('incomplete_results'):
            raise RuntimeError('GitHub returned incomplete search results; retry later.')
        return [i for i in data['items'] if 'pull_request' not in i]


def save_repo(conn, repo, collected_at):
    with conn.transaction():
        conn.execute('''INSERT INTO repositories VALUES (%s,%s,%s,%s)
            ON CONFLICT (github_id) DO UPDATE SET full_name=EXCLUDED.full_name,
            language=EXCLUDED.language,url=EXCLUDED.url''',
            (repo['id'], repo['full_name'], repo.get('language'), repo['html_url']))
        conn.execute('''INSERT INTO repository_snapshots VALUES (%s,%s,%s,%s,%s)
            ON CONFLICT DO NOTHING''', (repo['id'], collected_at,
            repo['stargazers_count'], repo['forks_count'], repo['open_issues_count']))


def save_issue(conn, repo, issue, comments, collected_at):
    label, first = make_label(issue, comments, collected_at)
    with conn.transaction():
        conn.execute('''INSERT INTO issues VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (github_id) DO UPDATE SET title=EXCLUDED.title,
            url=EXCLUDED.url,collected_at=EXCLUDED.collected_at,
            response_within_7d=EXCLUDED.response_within_7d,
            first_team_response_at=EXCLUDED.first_team_response_at''',
            (issue['id'],repo['id'],issue['number'],issue['title'],issue['html_url'],
             timestamp(issue['created_at']),collected_at,label,first))
        conn.execute('DELETE FROM issue_comments WHERE issue_id=%s', (issue['id'],))
        for comment in comments:
            conn.execute('''INSERT INTO issue_comments VALUES (%s,%s,%s,%s,%s)
                ON CONFLICT (github_id) DO NOTHING''',
                (comment['id'],issue['id'],timestamp(comment['created_at']),
                 comment.get('author_association') or 'UNKNOWN', qualifies(issue,comment)))
    return label


def main():
    import psycopg
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--per-repo', type=int, default=8)
    parser.add_argument('--repos', nargs='+', default=REPOS)
    parser.add_argument('--start', type=datetime.fromisoformat)
    parser.add_argument('--end', type=datetime.fromisoformat)
    args = parser.parse_args()
    now = datetime.now(timezone.utc)
    start = args.start.date() if args.start else (now-timedelta(days=90)).date()
    end = args.end.date() if args.end else (now-timedelta(days=8)).date()
    if not 1 <= args.per_repo <= 100 or start > end or end > (now-timedelta(days=8)).date():
        parser.error('Use 1–100 issues per repo and an end date at least 8 days ago.')
    if any(not re.fullmatch(r'[\w.-]+/[\w.-]+', r) for r in args.repos):
        parser.error('Repositories must be owner/name.')
    headers = {'Accept':'application/vnd.github+json','User-Agent':'DevRadar-local',
               'X-GitHub-Api-Version':'2022-11-28'}
    if token := os.environ.get('GITHUB_TOKEN'):
        headers['Authorization'] = f'Bearer {token}'
    saved = skipped = 0
    with psycopg.connect(os.environ.get('DATABASE_URL', 'dbname=devradar'), autocommit=True) as conn:
        run = conn.execute("INSERT INTO collection_runs(status) VALUES ('running') RETURNING id").fetchone()[0]
        try:
            with httpx.Client(headers=headers, timeout=30) as client:
                gh = GitHub(client)
                for name in args.repos:
                    repo = gh.get(f'/repos/{name}').json()
                    save_repo(conn, repo, datetime.now(timezone.utc))
                    for issue in gh.sample(name, start, end, args.per_repo):
                        if not issue.get('user') or not issue['user'].get('id') or is_bot(issue['user']):
                            skipped += 1
                            continue
                        comments = gh.comments(name, issue['number'])
                        if comments is None or len(comments) != issue['comments'] or any(not c.get('user') for c in comments):
                            print(f'Skipped {name} #{issue["number"]}: incomplete or changed comment history', flush=True)
                            skipped += 1
                            continue
                        label = save_issue(conn, repo, issue, comments, datetime.now(timezone.utc))
                        saved += 1
                        print(f'{name} #{issue["number"]}: response within 7d={label}', flush=True)
            conn.execute("UPDATE collection_runs SET status='completed',finished_at=now(),issues_saved=%s,issues_skipped=%s WHERE id=%s", (saved,skipped,run))
        except (Exception, KeyboardInterrupt) as exc:
            # Avoid persisting credentials or connection strings in the error log.
            conn.execute("UPDATE collection_runs SET status='failed',finished_at=now(),issues_saved=%s,issues_skipped=%s,error=%s WHERE id=%s", (saved,skipped,type(exc).__name__,run))
            raise
    print(f'Collection complete: {saved} issue records saved, {skipped} skipped.')


if __name__ == '__main__':
    main()
