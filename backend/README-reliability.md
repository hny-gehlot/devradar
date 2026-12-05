# GitHub search reliability

The public repository, opportunity and recommendation search endpoints share an in-memory bounded cache (128 entries, fresh for ten minutes). If a temporary upstream failure or request budget prevents refreshing, an exact-query cached response up to one hour old may be served with `stale: true` and its original timestamp. Recommendations propagate the oldest timestamp and stale flag across searches. Verify issue availability on GitHub before contributing.

The search budget is 24 upstream calls per rolling minute when authenticated, or eight without a token. Cache hits do not use this budget. Searches are serialised within a process to avoid duplicate simultaneous fetches. HTTP 403/429 responses trigger a cooldown based on Retry-After and the primary rate-limit reset header when present; the default is 60 seconds. No automatic retries are sent. Requests with no cached result receive HTTP 503 and a Retry-After header during a cooldown. Invalid credentials are not masked by fallback. GITHUB_TOKEN remains server-side; use a read-only token for public data.

These are conservative application settings, not guarantees about GitHub's quota. This cache and budget are per process, not distributed, and are cleared on restart. Repository health, PyPI and offline historical collection have separate request paths and are not protected by this search budget. Before scaling public traffic, add host-level throttling and a shared cache/budget as appropriate. Run a single backend worker for the initial MVP.

Run `python -m pytest -q` from backend. Mocked tests cover fresh/stale timestamps, expiration, concurrent deduplication, rate limits and cooldowns. Live requests need local verification.
