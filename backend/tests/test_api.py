from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from main import app, search_github

client = TestClient(app)

def test_health():
    assert client.get('/api/health').json() == {'status':'ok'}

def test_repositories():
    search_github.cache_clear()
    payload = {'items':[{'id':1,'full_name':'example/project','stargazers_count':100,'html_url':'https://github.com/example/project'}]}
    with patch('main.httpx.get', return_value=httpx.Response(200,json=payload)) as get:
        result = client.get('/api/repositories').json()
        assert result['items'][0]['stars'] == 100
        assert 'language:Python' in get.call_args.kwargs['params']['q']
        assert result['fetched_at']

def test_opportunities():
    search_github.cache_clear()
    item = {'id':2,'title':'Test issue','repository_url':'https://api.github.com/repos/example/project','html_url':'https://github.com/example/project/issues/1','comments':0,'updated_at':'2025-01-01','state':'open','assignees':[]}
    with patch('main.httpx.get', return_value=httpx.Response(200,json={'items':[item,dict(item,id=3,assignees=[{}]),dict(item,id=4,pull_request={})]})):
        assert len(client.get('/api/opportunities').json()['items']) == 1

def test_rate_limit():
    search_github.cache_clear()
    with patch('main.httpx.get', return_value=httpx.Response(429)):
        assert client.get('/api/repositories').status_code == 503

def test_invalid_language():
    assert client.get('/api/opportunities?language=invalid').status_code == 422
