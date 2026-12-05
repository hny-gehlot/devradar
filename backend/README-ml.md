# Experimental response predictor
Run from backend with its existing virtual environment active:

    python -m pip install -r requirements-ml.txt
    python -m pytest -q
    python train_model.py

Requires the existing PostgreSQL schema and populated `issues` and `repositories` tables. Uses `DATABASE_URL` or local `dbname=devradar`. No GitHub calls. Features are repository name, UTC weekday, and 6-hour UTC time bucket at issue creation. Excludes edited titles, comments and current repository snapshots. Fits a constant prior, repository-only logistic regression, logistic regression and random forest. Chooses lowest validation Brier score, refits before the test period, then evaluates once against the prior baseline on held-out newer issues. Seven-day gaps ensure earlier labels could have matured before later periods. Splits fail explicitly if too small or single-class.

Output: `artifacts/metrics.json` and `artifacts/response_model.joblib`. Keep generated outputs local until reviewed; never load untrusted joblib files. The model estimates responses within seven days of issue creation, not remaining wait for existing issues. Team association is a proxy and the sampled repositories and dates limit generalization. If baseline wins or test results are poor, report that honestly before integrating predictions. Synthetic tests verify pipeline behavior, not model quality.
