from __future__ import annotations

from app.routers import containers as containers_router


def test_containers_requires_auth(client):
    assert client.get("/api/v1/containers").status_code == 401


def test_containers_returns_list(client, admin_token, auth_headers, monkeypatch):
    class FakePodman:
        def __init__(self, *a, **k):
            pass

        async def list_containers(self):
            return [{"id": "abc123", "name": "forgeops-api", "image": "localhost/forgeops-task-api:0.1.0", "state": "running", "status": "Up 2 hours", "ports": ["127.0.0.1:3000->3000"]}]

    monkeypatch.setattr(containers_router, "PodmanAdapter", FakePodman)
    response = client.get("/api/v1/containers", headers=auth_headers(admin_token))
    assert response.status_code == 200
    body = response.json()
    assert body[0]["name"] == "forgeops-api"
    assert body[0]["state"] == "running"
