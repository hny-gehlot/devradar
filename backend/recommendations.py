"""Content-based issue ranking, not a trained difficulty/acceptance predictor."""
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


def rank_issues(items, profile):
    candidates, documents = [], []
    for item in items:
        if ('pull_request' in item or item.get('state') != 'open'
                or item.get('assignees') or not item.get('title')):
            continue
        repository = item['repository_url'].split('/repos/')[-1]
        labels = ' '.join(label.get('name', '') for label in item.get('labels', []) if isinstance(label, dict))
        candidates.append({
            'id': item['id'], 'title': item['title'], 'repository': repository,
            'url': item['html_url'], 'comments': item.get('comments', 0),
            'updated_at': item.get('updated_at'),
        })
        documents.append(' '.join([item['title'], item.get('body') or '', labels, repository])[:20000])
    if not documents:
        return []
    vectorizer = TfidfVectorizer(stop_words='english', token_pattern=r'(?u)\b\w[\w+#.-]*', ngram_range=(1, 2), max_features=20000, sublinear_tf=True)
    try:
        matrix = vectorizer.fit_transform(documents)
    except ValueError:  # Empty vocabulary, e.g. only English stop words.
        return []
    user_vector = vectorizer.transform([profile])
    if not user_vector.nnz:
        return []
    scores = cosine_similarity(user_vector, matrix)[0]
    terms = vectorizer.get_feature_names_out()
    ranked = []
    for i, score in enumerate(scores):
        if score <= 0:
            continue
        contributions = matrix[i].multiply(user_vector).tocoo()
        top = sorted(zip(contributions.col, contributions.data), key=lambda p: (-p[1], terms[p[0]]))[:5]
        ranked.append(dict(candidates[i], similarity=float(min(1, score)), matched_terms=[str(terms[j]) for j, _ in top]))
    return sorted(ranked, key=lambda item: (-item['similarity'], item['id']))
