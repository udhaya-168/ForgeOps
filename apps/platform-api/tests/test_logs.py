from __future__ import annotations

from app.routers import logs as logs_router


def test_logs_requires_auth(client):
    assert client.get("/api/v1/logs/query").status_code == 401


def test_logs_returns_entries(client, admin_token, auth_headers, monkeypatch):
    class FakeLoki:
        def __init__(self, *a, **k):
            pass

        async def query_logs(self, query: str, limit: int = 100):
            return [{"ts": "1797704223634913000", "line": "hello", "job": "forgeops-journal", "container": "forgeops-api", "level": "info"}]

    monkeypatch.setattr(logs_router, "LokiAdapter", FakeLoki)
    response = client.get("/api/v1/logs/query?limit=10", headers=auth_headers(admin_token))
    assert response.status_code == 200
    body = response.json()
    assert body[0]["line"] == "hello"
    assert body[0]["container"] == "forgeops-api"
