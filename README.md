<div align="center">
  <img src="frontend/public/devradar.svg" width="76" alt="DevRadar logo" />
  <h1>DevRadar</h1>
  <p><strong>See what's next.</strong></p>
  <p>Developer intelligence, open-source discovery and experimental machine learning — in one workspace.</p>
  <p><a href="https://devradarapp.vercel.app">Live application</a> · <a href="https://devradar-gbdi.onrender.com/docs">API documentation</a> · <a href="#getting-started">Local setup</a></p>
  <p>
    <img src="https://img.shields.io/badge/release-v1.2-7560ba" alt="Release v1.2" />
    <img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12" />
    <img src="https://img.shields.io/badge/React-Vite-646CFF?logo=vite&logoColor=white" alt="React and Vite" />
    <img src="https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
    <img src="https://img.shields.io/badge/PostgreSQL-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL" />
    <img src="https://img.shields.io/badge/scikit--learn-F7931E?logo=scikitlearn&logoColor=white" alt="scikit-learn" />
  </p>
</div>

## Overview

Finding a suitable open-source contribution often means switching between repository searches, issue lists, project activity statistics and package download websites. DevRadar brings these signals together, helps developers discover issues that overlap with their technical skills, and exposes the assumptions and limitations of its experimental models.

The application combines live GitHub and PyPI Stats data, a historical PostgreSQL data pipeline, supervised classification, content-based NLP ranking and weekly time-series forecasting. The React frontend is hosted on Vercel and the Python API on Render. Historical collection and model retraining are separate from the deployed request path.

## Application showcase

| Overview · Light | Recommendations · Dark |
| --- | --- |
| ![Light mode overview](docs/screenshots/overview-light.webp) | ![Dark mode recommendations](docs/screenshots/recommendations-dark.webp) |

*Actual screenshots captured during v1.1 development and production verification, before the final v1.2 version label and message updates. The latest interface may differ slightly.*

## Features

| Workspace | Function |
| --- | --- |
| Overview | Current search counts, repository discovery, recent opportunities and shortcuts |
| Explore | Popular public repositories by stars, filtered by language and keyword |
| Opportunities | Open, unassigned, beginner-labelled GitHub issues |
| Recommendations | Skill- and interest-based issue matching using TF-IDF and cosine similarity |
| Response insights | Experimental seven-day response probability for hypothetical new issues in known repositories, with held-out metrics |
| Repository health | Bounded samples of commits, authors, issues and releases; descriptive indicators rather than a health score |
| Forecasts | Four-week download forecasts for ten Python packages, with historical charts and model evaluation |
| Watchlist | Save and remove repository names locally, with shortcuts to repository analysis |

The Aurora interface supports light and dark modes, browser-persisted preferences, responsive navigation, and a keyboard-accessible page palette (`Cmd/Ctrl + K`). Watchlists are browser-local, not synced accounts or automated alerts.

## System architecture

```mermaid
flowchart LR
    U[Developer / browser] --> UI[React + Vite<br/>Vercel]
    UI <-->|HTTPS JSON API| API[FastAPI<br/>Render]
    UI <--> LS[(Browser localStorage)]
    API --> S[GitHub search cache<br/>budget and cooldown]
    S <--> GH[GitHub REST API]
    API --> NLP[TF-IDF issue ranking]
    API --> H[Repository health]
    H <--> GH
    API --> P[Response inference]
    M[Trusted joblib artifact] --> P
    API --> F[Weekly forecasting]
    F <--> PY[PyPI Stats API]
    subgraph Offline[Offline collection and training]
        C[collect_history.py] --> DB[(PostgreSQL)]
        DB --> T[train_model.py]
        T --> A[Model and metrics artifacts]
    end
    GH --> C
    A -. reviewed release artifact .-> M
```

PostgreSQL is needed for historical collection and retraining, not for serving the published model. Production inference loads the reviewed model artifact. The public API does not require access to the development database.

### Technology stack

| Layer | Technologies |
| --- | --- |
| Frontend | React, JavaScript, Vite, custom CSS, SVG, localStorage |
| Backend | Python 3.12, FastAPI, Uvicorn, HTTPX |
| Data engineering | PostgreSQL, psycopg, SQL, pandas |
| ML / NLP | scikit-learn, NumPy, SciPy, joblib, TF-IDF, cosine similarity |
| Testing | pytest, Node.js test runner, ESLint, Vite production build |
| Infrastructure | Git, GitHub, Vercel, Render |
| External data | [GitHub REST API](https://docs.github.com/en/rest), [PyPI Stats API](https://pypistats.org/api/) |

## Historical data pipeline

`backend/collect_history.py` collects bounded samples of GitHub issues and comment metadata for selected repositories. It saves the issue creation timestamp, public repository and issue metadata, response label and comment association information. Comment text and usernames are not persisted in the historical database. Issues with incomplete comment histories are skipped; repeated collection updates existing issue records by GitHub ID instead of creating duplicate examples.

The initial four-repository pilot was expanded for the released model to 520 historical issues across seven Python projects: Flask, FastAPI, Requests, pandas, NumPy, scikit-learn and pytest. This is a selected sample, not a representative survey of GitHub.

### Database design

```mermaid
erDiagram
    REPOSITORIES ||--o{ REPOSITORY_SNAPSHOTS : has
    REPOSITORIES ||--o{ ISSUES : contains
    ISSUES ||--o{ ISSUE_COMMENTS : has
    REPOSITORIES {
        bigint github_id PK
        text full_name
        text language
        text url
    }
    REPOSITORY_SNAPSHOTS {
        bigint repository_id PK, FK
        timestamptz collected_at PK
        int stars
        int forks
        int open_issues
    }
    ISSUES {
        bigint github_id PK
        bigint repository_id FK
        int number
        timestamptz created_at
        boolean response_within_7d
        timestamptz first_team_response_at
    }
    ISSUE_COMMENTS {
        bigint github_id PK
        bigint issue_id FK
        timestamptz created_at
        text author_association
        boolean counts_as_team_response
    }
    COLLECTION_RUNS {
        bigint id PK
        timestamptz started_at
        timestamptz finished_at
        text status
        int issues_saved
        int issues_skipped
        text error
    }
```

`collection_runs` independently records collection outcomes. The diagram shows selected fields; the complete schema, constraints and indexes are in [`backend/schema.sql`](backend/schema.sql).

## Machine learning: issue response prediction

### Objective and target

Estimate whether a **hypothetical newly created issue** in a supported repository receives a qualifying team-associated response within seven days of creation. This is not a prediction of how much longer an already-open issue will wait.

A qualifying response is a comment from an `OWNER`, `MEMBER` or `COLLABORATOR`, excluding the issue author and recognized bots. GitHub author association is a proxy for project-team membership, not verified historical maintainer status.

### Features and leakage safeguards

Candidate predictors are repository name, UTC weekday and six-hour UTC creation-time bucket. Current repository snapshots, response-derived fields, comments and potentially edited titles are excluded from training features. The selected model uses repository name only.

Four candidates are compared: a constant-prior baseline, repository-only logistic regression, logistic regression with time features, and random forest. Model selection uses the validation Brier score, not the held-out test score. Seven-day gaps between chronological periods reduce the risk of using labels that would not yet have matured. The selected model is refit on eligible pre-test data and evaluated once on newer held-out observations.

### Dataset and evaluation

| Dataset property | Value |
| --- | ---: |
| Historical issues | 520 |
| Positive labels | 259 |
| Negative labels | 261 |
| Observation dates (UTC) | 3 Jun – 27 Nov 2026 |
| Initial training | 305 |
| Validation | 65 |
| Pre-test refit | 377 |
| Held-out test | 104 |

Refit overlaps the initial training and validation periods; these counts are not additive. Gap records are excluded as required by the split.

**Selected model:** repository-only logistic regression (`repository_logistic`).

| Held-out metric | Result |
| --- | ---: |
| Accuracy | 62.50% (65/104) |
| F1 | 0.6777 |
| ROC-AUC | 0.6358 |
| Average precision | 0.6251 |
| Brier score (lower is better) | 0.2361 |
| Constant-prior baseline Brier score | 0.2503 |
| Constant-prior baseline accuracy | 46.15% |

Confusion matrix (actual rows, predicted columns):

| | Predicted no response | Predicted response |
| --- | ---: | ---: |
| Actual no response | 24 | 24 |
| Actual response | 15 | 41 |

The model modestly improves on the prior baseline on this held-out sample. It is exploratory, not independently calibrated, and is restricted to repositories known during fitting. It should not be used to promise a response or rank individual maintainers. See the full [metrics artifact](backend/artifacts/metrics.json) for recorded results.

## NLP recommendations

The recommendation endpoint takes a language, required skills and optional interests. It combines a broad search of up to 100 issues with up to three targeted searches of 40 issues each, deduplicating by GitHub ID. Closed, assigned, locked and pull-request entries are excluded before ranking.

Text is represented using term frequency–inverse document frequency (TF-IDF). Candidate titles and bodies are compared with the user profile using cosine similarity. The final score is a weighted combination:

```text
score = 0.65 × title_similarity + 0.35 × body_similarity
```

The selected programming language alone is excluded from matching when more specific profile terms exist. No-overlap results are removed; at most 15 results and two per repository are returned. Partial upstream searches are marked explicitly. Ranking weights and diversity caps are design heuristics, not learned from labelled relevance data. Scores represent text overlap, not probability of acceptance, difficulty or successful completion.

## Technology forecasting

The forecasting endpoint retrieves daily PyPI Stats overall download counts excluding known mirrors. It aggregates them into complete Monday–Sunday UTC weeks, uses the latest consecutive complete sequence (minimum 16 weeks), rejects stale histories and never fills missing observations with zero.

1. Hold out the last four weeks as a test period and the preceding four as validation.
2. Compare last-week persistence and linear regression using validation mean absolute error (MAE).
3. Refit the selected method through validation and evaluate on the test period.
4. Fit on all complete observations and return four future weekly point estimates.

Supported packages: `numpy`, `pandas`, `polars`, `duckdb`, `flask`, `fastapi`, `scikit-learn`, `requests`, `pytest`, `pydantic`.

The simpler persistence baseline can win, and that result is reported rather than forcing a more complex model. Weekly downloads are not unique users, job openings or direct measurements of technology adoption. Forecasts are experimental, with a small test window; dates follow the last complete observed week.

## API and reliability

Public base URL: `https://devradar-gbdi.onrender.com` · [Interactive Swagger UI](https://devradar-gbdi.onrender.com/docs)

All routes are GET endpoints.

| Route | Example query / purpose |
| --- | --- |
| `/api/health` | Service health |
| `/api/repositories` | `?language=Python&keyword=machine%20learning&page=2` |
| `/api/opportunities` | `?language=Python&page=2` |
| `/api/recommendations` | `?language=Python&skills=pandas&interests=data%20analysis` |
| `/api/response-insights` | Model predictions and evaluation report |
| `/api/repository-health` | `?repository=pallets/flask` |
| `/api/package-forecast` | `?package=pandas` |


### Search totals and pagination

- Dynamic repository and open issue totals reported by GitHub.
- Language filtering and repository keyword search.
- Load More functionality with up to 20 results per page.
- Duplicate prevention using unique GitHub IDs.
- Independent caching for each search page.
- Existing rate-limit protection and stale-data handling.

GitHub allows access to a maximum of 1,000 results per search
(50 pages), even when the reported total is higher.

Reported totals may change over time and may differ from the
number of results displayed after additional filtering.
Repository keywords filter repositories only, not open issues.

Repository, opportunity and recommendation searches share a process-local cache and request budget:

- 128 cache entries; fresh for ten minutes, exact-query stale fallback up to one hour old for qualifying temporary failures.
- A rolling upstream budget of 24 search calls per minute with a token, eight without; cache hits do not consume this budget.
- Serialized searches prevent duplicate concurrent fetches within a process. HTTP 403/429 responses trigger a cooldown using upstream retry/reset headers when available, with a 60-second default.
- No automatic retries. If no suitable cached result exists during cooldown, return HTTP 503 with a `Retry-After` header. Invalid credentials are not hidden by stale fallback.
- Stale and partial search results retain their freshness metadata. Repository health has a separate bounded cache; PyPI Stats fetches use a 24-hour local disk cache.

These protections are application-level settings, not a guarantee about upstream API quotas. The shared search budget is not distributed and does not cover the separate health, forecast or offline collection paths.

## Project structure

```text
DevRadar/
├── backend/
│   ├── main.py                     # FastAPI routes and integration
│   ├── github_search.py            # Search caching and rate-limit handling
│   ├── collect_history.py          # Historical GitHub data collection
│   ├── schema.sql                  # PostgreSQL schema
│   ├── train_model.py              # Chronological model training and evaluation
│   ├── response_api.py             # Trusted artifact inference
│   ├── recommendations.py          # Content-based issue ranking
│   ├── repository_health.py        # Descriptive maintenance indicators
│   ├── package_forecast.py         # Weekly time-series forecasting
│   ├── artifacts/                  # Released model and metrics
│   ├── requirements*.txt           # Runtime / data / training dependencies
│   └── tests/                      # Backend tests
├── frontend/
│   ├── src/                        # React pages, UI, theme and watchlist
│   ├── public/                     # Static assets and logo
│   ├── tests/                      # Watchlist tests
│   └── package.json
├── docs/screenshots/
├── .gitignore
└── README.md
```

## Getting started

### Prerequisites

Python 3.12 (the released model was trained with 3.12.2), Node.js 24 recommended, npm and Git. PostgreSQL is optional unless collecting historical data or retraining. Commands below use macOS/Linux shell syntax.

```bash
git clone https://github.com/hny-gehlot/devradar.git
cd devradar
```

### Backend — terminal A

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-production.txt
```

An optional server-side GitHub token with minimum read-only access to public data improves the search allowance. For an interactive Bash session, use the following to enter it without echoing its value; in zsh use `read -rs 'GITHUB_TOKEN?GitHub token: '` instead of the `read` line.

```bash
read -rs -p 'GitHub token: ' GITHUB_TOKEN
export GITHUB_TOKEN
printf '\n'
```

Start the API:

```bash
python -m uvicorn main:app --reload
```

Visit `http://127.0.0.1:8000/docs`. The released `response_model.joblib` is included in this repository; only load trusted artifacts from a reviewed source. The pinned production dependencies match the released model environment.

### Frontend — terminal B

From the repository root:

```bash
cd frontend
npm ci
npm run dev
```

Visit `http://localhost:5173`. The frontend uses `http://127.0.0.1:8000` as its default local API URL. To use another API host, set `VITE_API_URL` in the build environment (or an ignored local `.env.local` file) and restart/rebuild the frontend.

### Optional: collect data and retrain

Start PostgreSQL and create a local `devradar` database with your local database role. From `backend/`, with the virtual environment active:

```bash
python -m pip install -r requirements-data.txt -r requirements-ml.txt
createdb devradar  # only if the database does not already exist
psql -X -d devradar -v ON_ERROR_STOP=1 -f schema.sql
python collect_history.py --help
```

The default collection is a small historical pilot, not the full released training dataset. For an expanded collection, use `--repos`, `--per-repo`, `--start` and `--end` with mature label windows. A run accepts 1–100 issues per repository and an end date at least eight days in the past. Multiple windows may be required. Do not treat repeated rows as new training examples.

```bash
python collect_history.py
psql -X -d devradar -P pager=off -c 'SELECT response_within_7d, count(*) FROM issues GROUP BY 1;'
# After collecting enough eligible, diverse historical issues:
python train_model.py
```

`DATABASE_URL` overrides the default local connection (`dbname=devradar`). The training script rejects too-small or single-class splits. New collection results will differ from the released historical snapshot; the raw database is not distributed here. Retraining overwrites generated artifacts locally; inspect the evaluation and review changes before publishing a new model. See the linked technical notes for details.

### Environment variables

| Variable | Where | Purpose |
| --- | --- | --- |
| `GITHUB_TOKEN` | Backend only | Optional GitHub API authentication |
| `DATABASE_URL` | Offline pipeline | PostgreSQL connection |
| `FRONTEND_URL` | Backend | Additional exact allowed frontend CORS origin |
| `VITE_API_URL` | Frontend build | Public backend base URL |
| `PYTHON_VERSION` | Render | 3.12.2 for the released model |
| `OMP_NUM_THREADS`, `OPENBLAS_NUM_THREADS`, `MKL_NUM_THREADS` | Render | Each set to 1 for constrained compute |

Never commit tokens, database credentials or private environment files. Vite variables are exposed in the built browser application and must not hold secrets.

## Testing

Backend, from `backend/` with its virtual environment active:

```bash
python -m pip install -r requirements.txt -r requirements-data.txt -r requirements-ml.txt -r requirements-production.txt
python -m pytest -q
```

Frontend, from `frontend/`:

```bash
node --test tests/watchlist.test.mjs
npm run lint
npm run build
```

Recorded local release checks: **66 backend tests passed**, **7 watchlist tests passed**, production build and ESLint passed. The backend run reported two dependency deprecation warnings. Tests include mocked upstream requests, historical labelling, split safeguards, model serving, recommendation ranking, forecast processing, repository health and search-cache behavior. They do not independently validate live upstream data quality or model accuracy beyond the recorded evaluation.

Production verification confirmed successful server startup, Swagger, major API responses, and live repository and opportunity counts on the public Overview. Full cross-device testing and sustained-load evaluation remain separate from these checks.

## Deployment

| Service | Configuration |
| --- | --- |
| Render | Python web service; root `backend`; build `pip install -r requirements-production.txt`; start `uvicorn main:app --host 0.0.0.0 --port $PORT` |
| Vercel | Vite project; root `frontend`; build `npm run build`; output `dist` |

Set `VITE_API_URL` to the Render origin before building the frontend and `FRONTEND_URL` to the production Vercel origin on Render. Keep the GitHub token on Render only. Deploy a single backend worker for this MVP. Free hosting was selected for the initial release; cold starts, memory limits, ephemeral storage and upstream quotas apply. Preview origins require their own allowed-origin configuration if used. CORS is not authentication or rate limiting.

## Limitations and future work

- Expand historical sampling and independently evaluate response-probability calibration and generalization; team association is an imperfect historical proxy.
- Evaluate recommendations with human relevance labels rather than treating lexical similarity as quality or beginner suitability.
- Compare forecasts across more rolling test windows; quantify uncertainty and account for changes in package download behavior.
- Add distributed caching, host-level throttling and monitoring before scaling traffic; free-host disk/cache state is not durable across all restarts or redeployments.
- Improve reproducibility with a versioned, shareable historical data extract where appropriate. The current database is local and not bundled.
- Add typed API response schemas, browser end-to-end tests and broader accessibility/mobile checks.
- Watchlists currently stay on one browser; account sync and notifications are not implemented.

## Further technical documentation

| Topic | Notes |
| --- | --- |
| Historical collection | [Data pilot](backend/README-data.md) |
| Model training | [ML methodology](backend/README-ml.md) · [Response insights](backend/README-insights.md) |
| Recommendation engine | [NLP ranking](backend/README-recommendations.md) |
| Repository health | [Health metrics](backend/README-health.md) |
| Forecasting | [Forecast methodology](backend/README-forecast.md) |
| Reliability | [Search cache and limits](backend/README-reliability.md) |
| UI | [Aurora UI](frontend/README-ui.md) · [Watchlist](frontend/README-watchlist.md) |

Some linked notes describe earlier milestones and their then-current defaults; this root README describes the v1.2 release, including the reviewed model artifact and two-mode appearance controls.

---

DevRadar is a portfolio and learning project developed with AI-assisted implementation and iterative local and cloud verification. It is not affiliated with GitHub or PyPI Stats.
