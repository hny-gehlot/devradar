# DevRadar – live GitHub milestone
Merge backend/ and frontend/src/ into the existing project. Preserve frontend/package.json and main.jsx. Merge .gitignore with existing root ignore rules if present.

From backend/: python3 -m venv .venv; source .venv/bin/activate; python -m pip install -r requirements.txt; python -m pytest -q; python -m uvicorn main:app --reload
From frontend/ in a separate terminal: npm run dev (port 5173). If using another Vite port, add that exact origin to the backend CORS list. Optional backend-only GITHUB_TOKEN environment variable for higher rate limits; do not commit secrets. Public search works without a token, subject to GitHub rate limits.

The API returns up to 20 GitHub results per search, cached in memory for up to two minutes. These are search samples, not ecosystem totals. No ML, historical collection or database is included yet. A good-first-issue label does not guarantee suitability or availability. Backend tests mock GitHub responses; live access must be verified locally. The frontend was not browser-tested in this environment.
