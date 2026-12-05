from datetime import date, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from main import app
from package_forecast import complete_weeks, build_forecast


def fixture_history(start, weeks=20):
    return [{'date': (start + timedelta(days=i)).isoformat(), 'category': 'without_mirrors', 'downloads': 100 + 10*(i//7)} for i in range(weeks*7)]


def test_aggregation_and_mirror_exclusion():
    start = date(2026, 1, 5)
    rows = fixture_history(start, 2)
    rows.append({'date': start.isoformat(), 'category': 'with_mirrors', 'downloads': 900})
    assert complete_weeks(rows, start + timedelta(days=14)) == [(start, 700), (start + timedelta(days=7), 770)]


def test_gap_and_partial_week():
    start = date(2026, 1, 5)
    rows = fixture_history(start, 4)
    del rows[8]
    result = complete_weeks(rows, start + timedelta(days=25))
    assert result == [(start + timedelta(days=14), 840)]


def test_linear_trend_and_holdout():
    start = date(2026, 1, 5)
    today = start + timedelta(weeks=20)
    out = build_forecast(complete_weeks(fixture_history(start), today), today)
    assert out['selected_model'] == 'linear_regression'
    assert out['test_mae'] < 1e-8
    assert out['split'] == {'train': 12, 'validation': 4, 'test': 4}
    assert out['forecast'][0] == {'week': today.isoformat(), 'downloads': 2100}


def test_constant_prefers_baseline():
    start = date(2026, 1, 5)
    rows = [(start+timedelta(weeks=i), 100) for i in range(20)]
    assert build_forecast(rows, start+timedelta(weeks=20))['selected_model'] == 'last_week'


def test_short_and_stale_rejected():
    start = date(2026, 1, 5)
    with pytest.raises(ValueError, match='16'):
        build_forecast([(start, 100)], start+timedelta(weeks=1))
    with pytest.raises(ValueError, match='too old'):
        build_forecast([(start+timedelta(weeks=i),100) for i in range(20)], start+timedelta(weeks=25))


def test_invalid_package():
    assert TestClient(app).get('/api/package-forecast?package=unknown').status_code == 422


def test_endpoint_mocked():
    from datetime import datetime, timezone
    today = datetime.now(timezone.utc).date()
    monday = today - timedelta(days=today.weekday())
    rows = fixture_history(monday-timedelta(weeks=20))
    with patch('package_forecast.fetch_history', return_value={'rows': rows, 'fetched_at': 'test'}):
        r = TestClient(app).get('/api/package-forecast?package=pandas')
    assert r.status_code == 200
    assert len(r.json()['forecast']) == 4
