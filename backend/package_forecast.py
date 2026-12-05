"""Experimental four-week package-download forecasts using complete UTC weeks."""
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
import json
from threading import Lock

import httpx
import numpy as np
from fastapi import APIRouter, HTTPException
from sklearn.linear_model import LinearRegression

router = APIRouter()
PACKAGES = ('numpy', 'pandas', 'polars', 'duckdb', 'flask', 'fastapi', 'scikit-learn', 'requests', 'pytest', 'pydantic')
CACHE = Path(__file__).resolve().parent.parent / 'data' / 'raw' / 'pypi'
LOCK = Lock()
HORIZON = 4


def fetch_history(package):
    """Cache successful upstream responses for 24 hours, including across restarts."""
    with LOCK:
        now = datetime.now(timezone.utc)
        path = CACHE / f'{package}.json'
        try:
            cached = json.loads(path.read_text())
            age = now - datetime.fromisoformat(cached['fetched_at'])
            if timedelta(0) <= age < timedelta(hours=24):
                return cached
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            response = httpx.get(f'https://pypistats.org/api/packages/{package}/overall',
                                 params={'mirrors': 'false'}, timeout=25,
                                 headers={'User-Agent': 'DevRadar-local/0.9'})
        except httpx.RequestError as exc:
            raise HTTPException(502, 'Could not reach PyPI Stats. Try again later.') from exc
        if response.status_code == 429:
            raise HTTPException(503, 'PyPI Stats rate limit reached. Try again later.')
        if response.status_code != 200:
            raise HTTPException(502, 'PyPI Stats did not return download history.')
        try:
            rows = response.json()['data']
            if not isinstance(rows, list):
                raise ValueError('Invalid history')
        except (ValueError, KeyError, TypeError) as exc:
            raise HTTPException(502, 'Unexpected PyPI Stats data format.') from exc
        result = {'fetched_at': now.isoformat(), 'rows': rows}
        try:
            CACHE.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(result))
            temp.replace(path)
        except OSError as exc:
            # Do not keep hitting the upstream if persistent caching is unavailable.
            raise HTTPException(503, 'Cannot save the local forecast cache.') from exc
        return result


def complete_weeks(rows, today):
    daily = {}
    for row in rows:
        if not isinstance(row, dict) or row.get('category') != 'without_mirrors':
            continue
        try:
            day = date.fromisoformat(row['date'])
            count = row['downloads']
            if day >= today or type(count) is not int or count < 0:
                continue
            if day in daily and daily[day] != count:
                raise ValueError('Conflicting duplicate daily observations.')
            daily[day] = count
        except (KeyError, TypeError):
            continue
    weeks = []
    for start in sorted(d for d in daily if d.weekday() == 0):
        days = [start + timedelta(days=i) for i in range(7)]
        if all(d in daily for d in days):
            weeks.append((start, sum(daily[d] for d in days)))
    # Do not bridge missing weeks or pretend gaps are zero downloads.
    consecutive = []
    for week in weeks:
        if consecutive and week[0] - consecutive[-1][0] != timedelta(days=7):
            consecutive = []
        consecutive.append(week)
    return consecutive


def predict(values, method):
    values = np.asarray(values, dtype=float)
    if method == 'last_week':
        return np.repeat(values[-1], HORIZON)
    x = np.arange(len(values)).reshape(-1, 1)
    model = LinearRegression().fit(x, values)
    return np.maximum(0, model.predict(np.arange(len(values), len(values)+HORIZON).reshape(-1, 1)))


def mae(actual, predicted):
    return float(np.mean(np.abs(np.asarray(actual) - predicted)))


def build_forecast(weeks, today):
    if len(weeks) < 16:
        raise ValueError('At least 16 consecutive complete weeks are required.')
    last_end = weeks[-1][0] + timedelta(days=6)
    if today - last_end > timedelta(days=14):
        raise ValueError('Latest complete week is too old for a current forecast.')
    values = np.array([v for _, v in weeks], dtype=float)
    train, validation, test = values[:-8], values[-8:-4], values[-4:]
    methods = ('last_week', 'linear_regression')
    validation_mae = {m: mae(validation, predict(train, m)) for m in methods}
    selected = min(methods, key=validation_mae.get)
    test_pred = predict(values[:-4], selected)
    baseline_pred = predict(values[:-4], 'last_week')
    future = predict(values, selected)
    return {
        'history': [{'week': d.isoformat(), 'downloads': v} for d, v in weeks],
        'forecast': [{'week': (weeks[-1][0] + timedelta(weeks=i+1)).isoformat(), 'downloads': int(round(v))} for i, v in enumerate(future)],
        'selected_model': selected, 'validation_mae': validation_mae,
        'test_mae': mae(test, test_pred), 'test_baseline_mae': mae(test, baseline_pred),
        'split': {'train': len(train), 'validation': len(validation), 'test': len(test)},
        'test_start': weeks[-4][0].isoformat(), 'last_observed_week_end': last_end.isoformat(),
        'recent_four_weeks_downloads': int(values[-4:].sum()),
        'forecast_four_weeks_downloads': int(sum(round(v) for v in future)),
    }


@router.get('/api/package-forecast')
def package_forecast(package: str = 'pandas'):
    package = package.lower().strip()
    if package not in PACKAGES:
        raise HTTPException(422, 'Select a supported Python package.')
    cached = fetch_history(package)
    today = datetime.now(timezone.utc).date()
    try:
        result = build_forecast(complete_weeks(cached['rows'], today), today)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {**result, 'package': package, 'fetched_at': cached['fetched_at'],
            'source': 'PyPI Stats (known mirrors excluded)',
            'limitations': ['Downloads include automated installs and repeated downloads; they are not unique users.',
                            'Only consecutive complete UTC weeks are used. The forecast starts after the last observed week, which may lag today.',
                            'Model selection uses four validation weeks; the final four observed weeks are held out for testing.',
                            'Forecasts are experimental point estimates, not confidence intervals or job-market predictions.']}
