import os
from datetime import datetime, timezone
from github_search import SearchCache

import httpx
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(title="DevRadar API", version="0.1.0")
allowed_origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173"
]

frontend_url = os.getenv("FRONTEND_URL", "").strip().rstrip("/")

if frontend_url:
    allowed_origins.append(frontend_url)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_methods=["GET"],
    allow_headers=["*"],
)
LANGUAGES = {"Python", "JavaScript", "TypeScript", "Java", "Go", "Rust", "All"}

search_cache = SearchCache()
PAGE_SIZE = 20
MAX_SEARCH_PAGES = 50

def _fetch_search(resource, query, per_page, page=1):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "DevRadar-local", "X-GitHub-Api-Version": "2022-11-28"}
    if token := os.getenv("GITHUB_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    try:
        response = httpx.get(f"https://api.github.com/search/{resource}", headers=headers, params={"q": query, "sort": "stars" if resource == "repositories" else "updated", "order": "desc", "per_page": per_page, "page": page}, timeout=20)
    except httpx.RequestError as exc:
        raise HTTPException(502, "Could not reach GitHub. Try again later.") from exc
    if response.status_code in (403, 429):
        seconds = search_cache.defer(response.headers)
        raise HTTPException(503, f"GitHub denied or rate-limited the request. Try again in {seconds} seconds.", headers={"Retry-After": str(seconds)})
    if response.status_code == 401:
        raise HTTPException(503, "GitHub credentials rejected. Check the backend token.")
    if response.status_code != 200:
        raise HTTPException(502, "GitHub search failed.")
    try:
        data = response.json()
        if not isinstance(data.get("items"), list):
            raise ValueError("Missing items")
    except (ValueError, AttributeError) as exc:
        raise HTTPException(502, "Unexpected GitHub response.") from exc
    return data, datetime.now(timezone.utc).isoformat()

def search_github(resource, query, per_page=20, page=1):
    return search_cache.get(
        (resource, query, per_page, page),
        lambda: _fetch_search(resource, query, per_page, page),
        bool(os.getenv("GITHUB_TOKEN"))
    )

# Preserve the existing test reset interface.
search_github.cache_clear = search_cache.clear

def run_search(resource, query, per_page=20, page=1):
    return search_github(resource, query, per_page, page)

def language_filter(language):
    if language not in LANGUAGES:
        raise HTTPException(422, "Unsupported language")
    return "" if language == "All" else f" language:{language}"

@app.get("/api/health")
def health():
    return {"status": "ok"}

@app.get("/api/repositories")
def repositories(
    language: str = "Python",
    keyword: str = Query("", max_length=60),
    page: int = Query(1, ge=1, le=MAX_SEARCH_PAGES)
    ):
    # Only plain search words; callers cannot add their own search qualifiers.
    if keyword and not all(c.isalnum() or c in " -_" for c in keyword):
        raise HTTPException(422, "Use plain search words")

    data, fetched, stale = run_search(
    "repositories",
    f"{keyword} stars:>50 is:public archived:false fork:false{language_filter(language)}".strip(),
    PAGE_SIZE,
    page
    )
    items = [{"id": x["id"], "name": x["full_name"], "description": x.get("description"), "stars": x["stargazers_count"], "language": x.get("language"), "url": x["html_url"], "updated_at": x.get("pushed_at")} for x in data["items"]]
    return {
    "items": items,
    "total_count": data.get("total_count"),
    "returned_count": len(items),
    "fetched_at": fetched,
    "incomplete": data.get("incomplete_results", False),
    "stale": stale,
    "page": page,
    "page_size": PAGE_SIZE
    }

@app.get("/api/opportunities")
def opportunities(
    language: str = "Python",
    page: int = Query(1, ge=1, le=MAX_SEARCH_PAGES)):
    data, fetched, stale = run_search(
    "issues",
    f'is:issue is:open is:public no:assignee label:"good first issue"{language_filter(language)}',
    PAGE_SIZE,
    page
    )
    items = [{"id": x["id"], "title": x["title"], "repository": x["repository_url"].split("/repos/")[-1], "url": x["html_url"], "comments": x["comments"], "updated_at": x["updated_at"]} for x in data["items"] if "pull_request" not in x and x.get("state") == "open" and not x.get("assignees")]
    return {
    "items": items,
    "total_count": data.get("total_count"),
    "returned_count": len(items),
    "fetched_at": fetched,
    "incomplete": data.get("incomplete_results", False),
    "stale": stale,
    "page": page,
    "page_size": PAGE_SIZE,
    }

# Experimental historical response model, independent of live search.
from response_api import router as response_router
app.include_router(response_router)

from recommendations import rank_issues, search_terms

@app.get('/api/recommendations')
def recommendations(language: str = 'Python', skills: str = Query(..., min_length=1, max_length=200), interests: str = Query('', max_length=200)):
    profile = ' '.join([skills.strip(), interests.strip()]).strip()
    if not skills.strip():
        raise HTTPException(422, 'Enter at least one skill')
    base = f'is:issue is:open is:public no:assignee label:"good first issue"{language_filter(language)}'
    data, fetched, stale = run_search('issues', base, 100)
    candidates = {x['id']: x for x in data['items']}
    incomplete = bool(data.get('incomplete_results', False))
    partial = False
    queries = 1
    terms = search_terms(skills, interests, language)
    for term in terms:
        try:
            extra, timestamp, extra_stale = run_search('issues', f'{base} {term} in:title,body', 40)
        except HTTPException as exc:
            if exc.status_code not in (502, 503):
                raise
            partial = True
            break
        queries += 1
        stale = stale or extra_stale
        fetched = min(fetched, timestamp)  # Oldest retrieval time in this combined sample.
        incomplete = incomplete or bool(extra.get('incomplete_results', False))
        for item in extra['items']:
            candidates[item['id']] = item
    items = rank_issues(candidates.values(), profile, language=language)
    return {'items': items, 'fetched_at': fetched, 'sample_size': len(candidates),
            'incomplete': incomplete, 'partial': partial, 'stale': stale, 'queries_completed': queries,
            'search_terms': terms, 'repository_count': len({x['repository'].lower() for x in items}),
            'method': 'Weighted TF-IDF + cosine similarity; diversified ranking'}

from repository_health import router as health_router
app.include_router(health_router)

from package_forecast import router as forecast_router
app.include_router(forecast_router)
