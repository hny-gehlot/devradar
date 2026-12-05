"""Bounded, descriptive public-repository health indicators (not ML predictions)."""
import os
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from statistics import median
from time import monotonic

import httpx
from fastapi import APIRouter, HTTPException, Query

router = APIRouter()
BASE = 'https://api.github.com/repos/'
NAME = re.compile(r'[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})/[A-Za-z0-9_.-]{1,100}')


def parse_date(value):
    try:
        dt = datetime.fromisoformat(value.replace('Z', '+00:00'))
        return dt.astimezone(timezone.utc) if dt.tzinfo else None
    except (AttributeError, ValueError):
        return None


def github_get(path, params=None, *, token=None):
    headers = {'Accept': 'application/vnd.github+json', 'User-Agent': 'DevRadar-local',
               'X-GitHub-Api-Version': '2022-11-28'}
    if token:
        headers['Authorization'] = f'Bearer {token}'
    try:
        response = httpx.get(BASE + path, headers=headers, params=params, timeout=15, follow_redirects=False)
    except httpx.RequestError as exc:
        raise HTTPException(502, 'Could not reach GitHub.') from exc
    if response.status_code == 404:
        raise HTTPException(404, 'Public repository or resource not found.')
    if response.status_code in (401, 403, 429):
        raise HTTPException(503, 'GitHub access denied or rate limited. Try later.')
    if response.status_code in (301, 302, 307, 308):
        raise HTTPException(404, 'Repository moved. Use its current GitHub name.')
    if response.status_code == 409 and path.endswith('/commits'):
        # GitHub returns 409 for an empty repository. Do not treat every conflict as empty.
        try:
            if 'empty' in str(response.json().get('message', '')).lower():
                return [], False
        except (ValueError, AttributeError):
            pass
    if response.status_code != 200:
        raise HTTPException(502, 'GitHub resource unavailable.')
    try:
        return response.json(), 'next' in response.links
    except ValueError as exc:
        raise HTTPException(502, 'Invalid GitHub response.') from exc


def sample(path, params, token, name, warnings):
    try:
        data, more = github_get(path, params, token=token)
        if not isinstance(data, list) or any(not isinstance(x, dict) for x in data):
            raise HTTPException(502, 'Invalid GitHub sample.')
        return data, more
    except HTTPException as exc:
        warnings.append(f'{name} unavailable: {exc.detail}')
        return None, None


@lru_cache(maxsize=64)
def inspect_repository(repo, bucket):
    # Public access only. Never forward user-supplied URLs or private repo data.
    token = os.getenv('GITHUB_TOKEN')
    meta, _ = github_get(repo, token=token)
    if not isinstance(meta, dict) or meta.get('private') is not False or meta.get('visibility', 'public') != 'public':
        raise HTTPException(404, 'Public repository not found.')
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=30)
    warnings = []
    commits, more_commits = sample(repo + '/commits', {'since': since.isoformat(), 'per_page': 100}, token, 'Commits', warnings)
    issues, more_issues = (None, None)
    if meta.get('has_issues') is True:
        issues, more_issues = sample(repo + '/issues', {'state': 'all', 'sort': 'created', 'direction': 'desc', 'per_page': 100}, token, 'Issues', warnings)
    else:
        warnings.append('Issue tracking is disabled or its status is unavailable.')
    releases, more_releases = sample(repo + '/releases', {'per_page': 10}, token, 'Releases', warnings)
    commit_summary = None
    if commits is not None:
        authors = {c['author']['login'].lower() for c in commits if isinstance(c.get('author'), dict) and isinstance(c['author'].get('login'), str)}
        commit_summary = {'count': len(commits), 'has_more': more_commits, 'identified_authors': len(authors), 'window_days': 30}
        if not commits:
            warnings.append('No default-branch commits returned for the last 30 days. This alone does not imply abandonment.')
    issue_summary = None
    if issues is not None:
        actual = [i for i in issues if 'pull_request' not in i and i.get('state') in ('open', 'closed')]
        closed = [i for i in actual if i['state'] == 'closed']
        durations = []
        for i in closed:
            start, end = parse_date(i.get('created_at')), parse_date(i.get('closed_at'))
            if start is not None and end is not None and end >= start:
                durations.append((end - start).total_seconds() / 86400)
        issue_summary = {'entries_sampled': len(issues), 'has_more': more_issues, 'issues_sampled': len(actual),
                         'open': len(actual) - len(closed), 'closed': len(closed),
                         'closed_fraction': len(closed) / len(actual) if actual else None,
                         'median_days_to_close': round(median(durations), 2) if durations else None,
                         'timed_closed_issues': len(durations)}
    release_summary = None
    if releases is not None:
        published = [(parse_date(r.get('published_at')), r) for r in releases if not r.get('draft')]
        published = [(d, r) for d, r in published if d is not None]
        newest = max(published, key=lambda pair: pair[0], default=None)
        release_summary = {'entries_sampled': len(releases), 'has_more': more_releases, 'published_in_sample': len(published),
                           'latest_in_sample': {'tag': newest[1].get('tag_name'), 'published_at': newest[0].isoformat(), 'prerelease': bool(newest[1].get('prerelease'))} if newest else None}
    if meta.get('archived'):
        warnings.append('GitHub marks this repository as archived (read-only).')
    return {'repository': {'name': meta.get('full_name') or repo, 'description': meta.get('description'),
                           'url': 'https://github.com/' + repo, 'stars': meta.get('stargazers_count'),
                           'forks': meta.get('forks_count'), 'language': meta.get('language'),
                           'archived': meta.get('archived'), 'pushed_at': meta.get('pushed_at'),
                           'default_branch': meta.get('default_branch')},
            'commits': commit_summary, 'issues': issue_summary, 'releases': release_summary,
            'fetched_at': now.isoformat(), 'warnings': warnings}


@router.get('/api/repository-health')
def repository_health(repository: str = Query(..., min_length=3, max_length=140)):
    repo = repository.strip()
    if not NAME.fullmatch(repo) or repo.split('/')[1] in ('.', '..'):
        raise HTTPException(422, 'Enter a public GitHub repository in owner/name format.')
    return inspect_repository(repo.lower(), int(monotonic() // 120))
