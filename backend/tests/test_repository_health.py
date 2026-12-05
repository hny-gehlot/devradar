from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from main import app
from repository_health import inspect_repository

client = TestClient(app)
META = {'private': False, 'full_name': 'example/project', 'stargazers_count': 250, 'forks_count': 15,
        'has_issues': True, 'archived': False, 'default_branch': 'main'}
URL = '/api/repository-health?repository=example/project'

@pytest.fixture(autouse=True)
def clear_cache():
    inspect_repository.cache_clear()
    yield
    inspect_repository.cache_clear()


def mock_response(meta=None):
    def get(url, **kwargs):
        if url.endswith('/commits'):
            return httpx.Response(200, json=[{'author': {'login':'alice'}}, {'author': {'login':'alice'}}, {'author': {'login':'bob'}}, {'author':None}], headers={'Link':'<https://api.github.com/example?page=2>; rel="next"'})
        if url.endswith('/issues'):
            return httpx.Response(200, json=[{'state':'closed','created_at':'2026-01-01T00:00:00Z','closed_at':'2026-01-03T00:00:00Z'}, {'state':'open'}, {'state':'closed','pull_request':{}}])
        if url.endswith('/releases'):
            return httpx.Response(200, json=[{'tag_name':'v1','published_at':'2026-01-01T00:00:00Z'}, {'tag_name':'v2','published_at':'2026-02-01T00:00:00Z','prerelease':True}])
        return httpx.Response(200,json=meta if meta is not None else META)
    return get


def test_metrics_and_sample_boundaries():
    with patch('repository_health.httpx.get', side_effect=mock_response()) as get:
        response = client.get(URL)
        assert response.status_code == 200
        data = response.json()
        assert data['repository']['stars'] == 250
        assert data['commits'] == {'count':4,'has_more':True,'identified_authors':2,'window_days':30}
        assert data['issues']['closed_fraction'] == .5
        assert data['issues']['issues_sampled'] == 2
        assert data['issues']['median_days_to_close'] == 2
        assert data['releases']['latest_in_sample']['tag'] == 'v2'
        assert data['releases']['latest_in_sample']['prerelease'] is True
        assert get.call_count == 4
        assert get.call_args_list[1].kwargs['params']['per_page'] == 100


def test_invalid_repository():
    with patch('repository_health.httpx.get') as get:
        for value in ['https://github.com/a/b', 'a/..', 'a/b/c', 'a/%2e%2e']:
            assert client.get('/api/repository-health',params={'repository':value}).status_code == 422
        get.assert_not_called()


def test_private_repository_not_exposed():
    with patch('repository_health.httpx.get', side_effect=mock_response(dict(META,private=True))) as get:
        assert client.get(URL).status_code == 404
        assert get.call_count == 1


def test_rate_limit_at_metadata():
    with patch('repository_health.httpx.get', return_value=httpx.Response(429)):
        assert client.get(URL).status_code == 503


def test_partial_failure_not_zero():
    def get(url, **kwargs):
        if url.endswith('/issues'):
            return httpx.Response(503)
        return mock_response()(url, **kwargs)
    with patch('repository_health.httpx.get', side_effect=get):
        data = client.get(URL).json()
        assert data['issues'] is None
        assert data['commits']['count'] == 4
        assert any('Issues unavailable' in w for w in data['warnings'])


def test_archived_disabled_issues_and_empty_commits():
    def get(url, **kwargs):
        if url.endswith('/commits'):
            return httpx.Response(409,json={'message':'Git Repository is empty.'})
        if url.endswith('/releases'):
            return httpx.Response(200,json=[])
        return mock_response(dict(META,archived=True,has_issues=False))(url,**kwargs)
    with patch('repository_health.httpx.get', side_effect=get) as call:
        data = client.get(URL).json()
        assert data['commits']['count'] == 0
        assert data['issues'] is None
        assert data['releases']['latest_in_sample'] is None
        assert data['repository']['archived'] is True
        assert call.call_count == 3
        assert any('archived' in w for w in data['warnings'])
