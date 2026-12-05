
from unittest.mock import patch

import httpx
import pytest
from fastapi.testclient import TestClient
from main import app, search_github

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_cache():
    search_github.cache_clear()
    yield
    search_github.cache_clear()


def make_repository(repo_id):
    return {
        "id": repo_id,
        "full_name": f"example/project-{repo_id}",
        "stargazers_count": 100,
        "html_url": f"https://github.com/example/project-{repo_id}"
    }


def make_issue(issue_id):
    return {
        "id": issue_id,
        "title": "Test issue",
        "repository_url": "https://api.github.com/repos/example/project",
        "html_url": f"https://github.com/example/project/issues/{issue_id}",
        "comments": 0,
        "updated_at": "2026-12-01",
        "state": "open",
        "assignees": []
    }


def test_repository_total_count():
    payload = {
        "total_count": 4500,
        "items": [make_repository(1)]
    }

    with patch(
        "main.httpx.get",
        return_value=httpx.Response(200, json=payload)
    ):
        response = client.get("/api/repositories")

        assert response.status_code == 200

        result = response.json()

        assert result["total_count"] == 4500
        assert result["returned_count"] == 1
        assert result["page"] == 1
        assert result["page_size"] == 20


def test_repository_page_two():
    payload = {
        "total_count": 100,
        "items": [make_repository(21)]
    }

    with patch(
        "main.httpx.get",
        return_value=httpx.Response(200, json=payload)
    ) as get:

        response = client.get("/api/repositories?page=2")

        assert response.status_code == 200
        assert response.json()["page"] == 2

        params = get.call_args.kwargs["params"]

        assert params["page"] == 2
        assert params["per_page"] == 20


def test_separate_page_cache():
    first = {
        "total_count": 100,
        "items": [make_repository(1)]
    }

    second = {
        "total_count": 100,
        "items": [make_repository(21)]
    }

    with patch(
        "main.httpx.get",
        side_effect=[
            httpx.Response(200, json=first),
            httpx.Response(200, json=second)
        ]
    ) as get:

        page_one = client.get("/api/repositories?page=1").json()
        page_two = client.get("/api/repositories?page=2").json()
        cached = client.get("/api/repositories?page=1").json()

        assert page_one["items"][0]["id"] == 1
        assert page_two["items"][0]["id"] == 21
        assert cached == page_one

        assert get.call_count == 2


@pytest.mark.parametrize(
    "endpoint",
    ["repositories", "opportunities"]
)
@pytest.mark.parametrize("page", [0, -1, 51])
def test_invalid_page(endpoint, page):
    with patch("main.httpx.get") as get:
        response = client.get(
            f"/api/{endpoint}?page={page}"
        )

        assert response.status_code == 422
        get.assert_not_called()


def test_missing_total_count():
    payload = {
        "items": [make_repository(1)]
    }

    with patch(
        "main.httpx.get",
        return_value=httpx.Response(200, json=payload)
    ):
        result = client.get("/api/repositories").json()

        assert result["total_count"] is None
        assert result["returned_count"] == 1


def test_opportunities_total_and_filtered_count():
    payload = {
        "total_count": 800,
        "items": [
            make_issue(1),
            dict(make_issue(2), assignees=[{}]),
            dict(make_issue(3), pull_request={})
        ]
    }

    with patch(
        "main.httpx.get",
        return_value=httpx.Response(200, json=payload)
    ):
        result = client.get("/api/opportunities").json()

        assert result["total_count"] == 800
        assert result["returned_count"] == 1
        assert result["page"] == 1
        assert result["page_size"] == 20


def test_opportunities_page_two():
    payload = {
        "total_count": 200,
        "items": [make_issue(21)]
    }

    with patch(
        "main.httpx.get",
        return_value=httpx.Response(200, json=payload)
    ) as get:

        response = client.get("/api/opportunities?page=2")

        assert response.status_code == 200
        assert response.json()["page"] == 2
        assert get.call_args.kwargs["params"]["page"] == 2
