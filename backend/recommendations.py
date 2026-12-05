"""Bounded, diversified text ranking; not a success or difficulty predictor."""
import re
from collections import Counter

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

TOKEN = re.compile(r'(?u)\b\w[\w+#.-]*')
GENERIC = {'good', 'first', 'issue', 'issues', 'beginner', 'friendly', 'help', 'wanted'}


def profile_terms(skills, interests='', language='All'):
    """Use specific terms in preference to the already-selected language."""
    tokens = [t.lower().strip('.') for t in TOKEN.findall(f'{interests} {skills}')]
    tokens = list(dict.fromkeys(t for t in tokens if t and t not in ENGLISH_STOP_WORDS and t not in GENERIC))
    specific = [t for t in tokens if t != language.lower()]
    return specific or tokens


def search_terms(skills, interests, language):
    # Restrict inserted search terms to simple words, not user-provided qualifiers.
    return [t for t in profile_terms(skills, interests, language)
            if re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9.-]{1,29}', t) and t != language.lower()][:3]


def rank_issues(items, profile, *, language='All', limit=15, per_repo=2):
    candidates, titles, bodies = [], [], []
    seen = set()
    for item in items:
        if ('pull_request' in item or item.get('state') != 'open' or item.get('locked')
                or item.get('assignees') or item.get('assignee') or not item.get('title')
                or item['id'] in seen):
            continue
        seen.add(item['id'])
        repository = item['repository_url'].split('/repos/')[-1]
        candidates.append({
            'id': item['id'], 'title': item['title'], 'repository': repository,
            'url': item['html_url'], 'comments': item.get('comments', 0),
            'updated_at': item.get('updated_at'),
        })
        titles.append(item['title'][:1000])
        bodies.append((item.get('body') or '')[:12000])
    terms = profile_terms(profile, language=language)
    if not candidates or not terms:
        return []
    vectorizer = TfidfVectorizer(stop_words='english', token_pattern=TOKEN.pattern,
                                 max_features=30000, sublinear_tf=True)
    try:
        vectorizer.fit([f'{title} {body}' for title, body in zip(titles, bodies)])
    except ValueError:
        return []
    title_vectors = vectorizer.transform(titles)
    body_vectors = vectorizer.transform(bodies)
    query = vectorizer.transform([' '.join(terms)])
    if not query.nnz:
        return []
    title_scores = cosine_similarity(query, title_vectors)[0]
    body_scores = cosine_similarity(query, body_vectors)[0]
    scores = .65 * title_scores + .35 * body_scores
    vocabulary = vectorizer.get_feature_names_out()
    ranked = []
    for i, score in enumerate(scores):
        if score <= 0:
            continue
        contribution = (title_vectors[i] * .65 + body_vectors[i] * .35).multiply(query).tocoo()
        top = sorted(zip(contribution.col, contribution.data), key=lambda p: (-p[1], vocabulary[p[0]]))[:5]
        ranked.append(dict(candidates[i], similarity=float(min(1, score)),
                           title_similarity=float(title_scores[i]), body_similarity=float(body_scores[i]),
                           matched_terms=[str(vocabulary[j]) for j, _ in top]))
    ranked.sort(key=lambda item: (-item['similarity'], item['id']))
    counts, results = Counter(), []
    for item in ranked:
        repo = item['repository'].lower()
        if counts[repo] >= per_repo:
            continue
        counts[repo] += 1
        results.append(item)
        if len(results) >= limit:
            break
    return results
