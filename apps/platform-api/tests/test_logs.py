from __future__ import annotations

from app.routers import logs as logs_router


def test_logs_requires_auth(client):
    assert client.get("/api/v1/logs/query").status_code == 401


def test_logs_returns_entries(client, admin_token, auth_headers, monkeypatch):
    calls = {}

    class FakeLoki:
        def __init__(self, *a, **k):
            pass

        async def query_logs(self, query: str, limit: int = 100, since_minutes: int = 60):
            calls.update(query=query, limit=limit, since_minutes=since_minutes)
            return [{"ts": "1797704223634913000", "line": "hello", "job": "forgeops-journal", "container": "forgeops-api", "level": "info"}]

    monkeypatch.setattr(logs_router, "LokiAdapter", FakeLoki)
    response = client.get(
        "/api/v1/logs/query?limit=10&since_minutes=1440",
        headers=auth_headers(admin_token),
    )
    assert response.status_code == 200
    body = response.json()
    assert body[0]["line"] == "hello"
    assert body[0]["container"] == "forgeops-api"
    assert calls == {"query": '{job=~".+"}', "limit": 10, "since_minutes": 1440}


def test_logs_rejects_out_of_range_time_window(client, admin_token, auth_headers):
    headers = auth_headers(admin_token)
    assert client.get("/api/v1/logs/query?since_minutes=1", headers=headers).status_code == 422
    assert client.get("/api/v1/logs/query?since_minutes=5000", headers=headers).status_code == 422
