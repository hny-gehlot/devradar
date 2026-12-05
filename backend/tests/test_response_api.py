import joblib
import pytest
from fastapi.testclient import TestClient
from main import app
import response_api
from train_model import train
from test_model import sample

client = TestClient(app)

@pytest.fixture(scope='module')
def bundle(tmp_path_factory):
    path = tmp_path_factory.mktemp('artifact') / 'model.joblib'
    model, report = train(sample())
    joblib.dump({'model': model, 'report': report}, path)
    return path, report

def test_missing_model(monkeypatch, tmp_path):
    monkeypatch.setattr(response_api, 'ARTIFACT', tmp_path / 'missing.joblib')
    assert client.get('/api/response-insights').status_code == 503

def test_corrupt_model(monkeypatch, tmp_path):
    path = tmp_path / 'bad.joblib'
    path.write_text('not a model')
    monkeypatch.setattr(response_api, 'ARTIFACT', path)
    assert client.get('/api/response-insights').status_code == 503

def test_predictions_and_metrics(monkeypatch, bundle):
    path, report = bundle
    monkeypatch.setattr(response_api, 'ARTIFACT', path)
    response = client.get('/api/response-insights')
    assert response.status_code == 200
    data = response.json()
    assert data['dataset']['n'] == 480
    assert data['test_metrics'] == report['test_metrics']
    assert data['selected_model'] == report['selected_model']
    assert {x['repository'] for x in data['predictions']} == set(report['known_repositories'])
    p = [x['probability'] for x in data['predictions']]
    assert all(0 <= x <= 1 for x in p)
    assert p == sorted(p, reverse=True)
    assert data['limitations']
