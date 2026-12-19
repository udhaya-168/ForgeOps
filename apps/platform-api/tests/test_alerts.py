from __future__ import annotations

from app.routers import alerts as alerts_router


def test_alerts_requires_auth(client):
    assert client.get("/api/v1/alerts").status_code == 401


def test_alerts_returns_list(client, admin_token, auth_headers, monkeypatch):
    class FakeAM:
        def __init__(self, *a, **k):
            pass

        async def list_alerts(self):
            return [
                {
                    "labels": {"alertname": "ServiceDown", "severity": "critical"},
                    "annotations": {"summary": "Gitea is down"},
                    "status": {"state": "active"},
                    "startsAt": "2026-12-19T17:00:00Z",
                    "endsAt": "0001-01-01T00:00:00Z",
                }
            ]

    monkeypatch.setattr(alerts_router, "AlertmanagerAdapter", FakeAM)
    response = client.get("/api/v1/alerts", headers=auth_headers(admin_token))
    assert response.status_code == 200
    body = response.json()
    assert isinstance(body, list)
    assert body[0]["labels"]["alertname"] == "ServiceDown"


def test_alerts_empty_list(client, admin_token, auth_headers, monkeypatch):
    class FakeAM:
        def __init__(self, *a, **k):
            pass

        async def list_alerts(self):
            return []

    monkeypatch.setattr(alerts_router, "AlertmanagerAdapter", FakeAM)
    response = client.get("/api/v1/alerts", headers=auth_headers(admin_token))
    assert response.status_code == 200
    assert response.json() == []
