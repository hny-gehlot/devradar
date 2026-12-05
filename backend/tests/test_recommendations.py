from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from main import app, search_github
from recommendations import rank_issues

client = TestClient(app)

def issue(id, title, body='', **kw):
    return dict({'id':id, 'title':title, 'body':body, 'state':'open', 'assignees':[],
                 'repository_url':'https://api.github.com/repos/example/project',
                 'html_url':f'https://github.com/example/project/issues/{id}', 'comments':0,
                 'labels':[{'name':'good first issue'}]}, **kw)


def test_rank_and_explain():
    ranked = rank_issues([issue(1, 'Fix HTML layout'), issue(2, 'Pandas CSV parser', 'Python CSV parsing')], 'Python pandas CSV')
    assert [x['id'] for x in ranked] == [2]
    assert 0 < ranked[0]['similarity'] <= 1
    assert 'pandas' in ranked[0]['matched_terms']


def test_filter_unavailable_and_pr():
    assert rank_issues([issue(1,'Python',state='closed'),issue(2,'Python',assignees=[{}]),issue(3,'Python',pull_request={})], 'Python') == []


def test_no_overlap_or_empty():
    assert rank_issues([], 'Python') == []
    assert rank_issues([issue(1,'CSS styling')], 'Pandas') == []


def test_body_missing():
    assert rank_issues([issue(1,'Python tests',None)], 'Python')[0]['id'] == 1


def test_endpoint():
    search_github.cache_clear()
    with patch('main.httpx.get', return_value=httpx.Response(200,json={'items':[issue(1,'Pandas CSV'), issue(2,'CSS')], 'incomplete_results':True})) as get:
        response = client.get('/api/recommendations',params={'skills':'pandas','language':'Python'})
        assert response.status_code == 200
        data = response.json()
        assert data['sample_size'] == 2 and data['incomplete'] is True
        assert data['items'][0]['id'] == 1 and len(data['items']) == 1
        assert 'language:Python' in get.call_args.kwargs['params']['q']
        assert 'pandas' not in get.call_args.kwargs['params']['q']


def test_input_and_upstream_error():
    assert client.get('/api/recommendations?skills=%20').status_code == 422
    assert client.get('/api/recommendations?skills=Python&language=invalid').status_code == 422
    search_github.cache_clear()
    with patch('main.httpx.get',return_value=httpx.Response(429)):
        assert client.get('/api/recommendations?skills=Python').status_code == 503
