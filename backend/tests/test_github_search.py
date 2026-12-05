from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock, patch

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from github_search import SearchCache
from main import app, search_github


@pytest.fixture
def cache():
    now = [100.0]
    c = SearchCache(clock=lambda: now[0], wall=lambda: 1000)
    return c, now


def test_fresh_cache_and_stale_fallback(cache):
    c, now = cache
    loader = Mock(return_value=({'items': []}, 'original'))
    assert c.get('x', loader, True)[2] is False
    now[0] += 599
    assert c.get('x', loader, True)[2] is False
    assert loader.call_count == 1
    now[0] += 2
    loader.side_effect = HTTPException(502, 'network')
    assert c.get('x', loader, True) == ({'items': []}, 'original', True)
    now[0] += 3600
    with pytest.raises(HTTPException):
        c.get('x', loader, True)


def test_concurrent_identical_requests(cache):
    c, _ = cache
    loader = Mock(return_value=({}, 't'))
    with ThreadPoolExecutor(max_workers=6) as executor:
        list(executor.map(lambda _: c.get('same', loader, True), range(12)))
    assert loader.call_count == 1


@pytest.mark.parametrize('authenticated,limit', [(True,24),(False,8)])
def test_search_budget(cache, authenticated, limit):
    c, now = cache
    loader = Mock(return_value=({}, 't'))
    for n in range(limit):
        c.get(n, loader, authenticated)
    with pytest.raises(HTTPException) as exc:
        c.get('new', loader, authenticated)
    assert exc.value.headers['Retry-After'] == '60'
    assert loader.call_count == limit
    now[0] += 60
    c.get('new', loader, authenticated)
    assert loader.call_count == limit + 1


def test_retry_headers_and_cooldown(cache):
    c, now = cache
    assert c.defer({'retry-after':'20','x-ratelimit-remaining':'0','x-ratelimit-reset':'1090'}) == 90
    loader = Mock(return_value=({}, 't'))
    with pytest.raises(HTTPException):
        c.get('x', loader, True)
    loader.assert_not_called()
    now[0] += 90
    c.get('x', loader, True)
    loader.assert_called_once()


def test_cache_capacity(cache):
    c, _ = cache
    c.capacity = 2
    for n in range(3):
        c.get(n, lambda: ({}, 't'), True)
    assert list(c.entries) == [1,2]


def test_endpoint_stale_label_and_original_timestamp():
    search_github.cache_clear()
    try:
        client = TestClient(app)
        with patch('main.search_cache.ttl', 0), patch('main.httpx.get', side_effect=[httpx.Response(200,json={'items':[]}),httpx.Response(429,headers={'Retry-After':'25'})]) as get:
            a = client.get('/api/repositories').json()
            b = client.get('/api/repositories').json()
            d = client.get('/api/repositories').json()
            assert a['stale'] is False and b['stale'] and d['stale']
            assert a['fetched_at'] == b['fetched_at'] == d['fetched_at']
            assert get.call_count == 2
    finally:
        search_github.cache_clear()
