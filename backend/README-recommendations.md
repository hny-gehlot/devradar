# Recommendations v2

The existing GET /api/recommendations endpoint accepts language, skills and interests. It searches public, open, unassigned issues labelled good first issue, using one broad query (up to 100 results) and up to three targeted title/body searches (40 each). Results are deduplicated by GitHub ID; closed, assigned, locked and pull request entries are excluded. Upstream failures in targeted searches are marked as partial results; a failed initial search returns an API error. Existing search caching applies.

Ranking uses TF-IDF and a weighted combination of title cosine similarity (65%) and body cosine similarity (35%). The selected language alone is excluded from matching when specific profile terms exist. No-overlap issues are removed. At most two results per repository and 15 total are returned. These weights and caps are design heuristics, not tuned against relevance labels. Scores are textual similarities, not calibrated probabilities, difficulty estimates or guarantees of availability. The candidate pool remains bounded and search results may be incomplete. Actual recommendation quality needs user evaluation; check availability on GitHub before contributing.

Run `python -m pytest -q` from backend and `npm run build` and `npm run lint` from frontend. Stop Uvicorn before copying new files, then restart after all files are installed.
