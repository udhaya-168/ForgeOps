from __future__ import annotations

from app.routers import monitoring as monitoring_router


def test_targets_requires_auth(client):
    assert client.get("/api/v1/monitoring/targets").status_code == 401


def test_targets_returns_list(client, admin_token, auth_headers, monkeypatch):
    class FakeProm:
        def __init__(self, *a, **k):
            pass

        async def list_targets(self):
            return [
                {
                    "job": "prometheus",
                    "instance": "localhost:9090",
                    "health": "up",
                    "lastError": "",
                    "lastScrape": "2026-12-19T17:00:00Z",
                    "scrapeUrl": "http://localhost:9090/metrics",
                }
            ]

    monkeypatch.setattr(monitoring_router, "PrometheusAdapter", FakeProm)
    response = client.get("/api/v1/monitoring/targets", headers=auth_headers(admin_token))
    assert response.status_code == 200
    body = response.json()
    assert body[0]["job"] == "prometheus"
    assert body[0]["health"] == "up"
