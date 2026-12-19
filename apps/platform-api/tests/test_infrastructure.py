from __future__ import annotations

from app.routers import infrastructure as infra_router


def test_infra_requires_auth(client):
    assert client.get("/api/v1/infrastructure/metrics").status_code == 401


def test_infra_returns_metrics(client, admin_token, auth_headers, monkeypatch):
    class FakeProm:
        def __init__(self, *a, **k):
            pass

        async def infrastructure_metrics(self):
            return {"hostname": "udhai-devlab", "os": "Linux 6.8.0", "machine": "x86_64", "cpu_cores": 4, "memory_used_percent": 50.0}

    monkeypatch.setattr(infra_router, "PrometheusAdapter", FakeProm)
    response = client.get("/api/v1/infrastructure/metrics", headers=auth_headers(admin_token))
    assert response.status_code == 200
    assert response.json()["hostname"] == "udhai-devlab"
