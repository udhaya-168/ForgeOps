from __future__ import annotations

from app.adapters.base import AdapterUnavailable
from app.routers import registry as registry_router

VIEWER_PASSWORD = "test-viewer-password"


def test_registry_images_requires_auth(client):
    assert client.get("/api/v1/registry/images").status_code == 401


def test_registry_images_returns_inventory_for_viewer(
    client, make_user, login, auth_headers, monkeypatch
):
    make_user("viewer")
    token = login("viewer", VIEWER_PASSWORD).json()["access_token"]

    class FakePodman:
        def __init__(self, *a, **k):
            pass

        async def list_images(self):
            return [
                {
                    "id": "abc123def456",
                    "tags": ["localhost/forgeops-task-api:0.1.0"],
                    "created": 1766140000,
                    "size_bytes": 157286400,
                    "containers": 1,
                    "in_use": True,
                }
            ]

    monkeypatch.setattr(registry_router, "PodmanAdapter", FakePodman)
    response = client.get("/api/v1/registry/images", headers=auth_headers(token))

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": "abc123def456",
            "tags": ["localhost/forgeops-task-api:0.1.0"],
            "created": 1766140000,
            "size_bytes": 157286400,
            "containers": 1,
            "in_use": True,
        }
    ]


def test_registry_images_maps_podman_failure_to_502(
    client, admin_token, auth_headers, monkeypatch
):
    class FailingPodman:
        def __init__(self, *a, **k):
            pass

        async def list_images(self):
            raise AdapterUnavailable("socket not found")

    monkeypatch.setattr(registry_router, "PodmanAdapter", FailingPodman)
    response = client.get(
        "/api/v1/registry/images", headers=auth_headers(admin_token)
    )

    assert response.status_code == 502
    assert response.json() == {"detail": "Podman unavailable: AdapterUnavailable"}
