from __future__ import annotations

from app.models import ServiceHealth
from app.routers import health as health_router


class FakeAdapter:
    def __init__(self, name: str, status: str = "up", version: str = "test-version"):
        self.name = name
        self._status = status
        self._version = version

    async def check(self) -> ServiceHealth:
        return ServiceHealth(
            name=self.name,
            status=self._status,
            latency_ms=1,
            version=self._version,
            detail="fake adapter",
        )


def test_liveness_is_public(client):
    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_reports_database(client):
    response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "sqlite"}


def test_readiness_returns_503_when_database_is_unavailable(app, client, monkeypatch):
    def fail_ping():
        raise RuntimeError("database unavailable")

    monkeypatch.setattr(app.state.database, "ping", fail_ping)

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json() == {"status": "not_ready", "database": "sqlite"}


def test_health_requires_authentication(client):
    assert client.get("/api/v1/health").status_code == 401


def test_aggregate_health_reports_up(client, admin_token, auth_headers, monkeypatch):
    monkeypatch.setattr(
        health_router,
        "build_adapters",
        lambda settings: [FakeAdapter("gitea"), FakeAdapter("podman")],
    )

    response = client.get("/api/v1/health", headers=auth_headers(admin_token))

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "up"
    assert [service["name"] for service in body["services"]] == ["gitea", "podman"]
    assert body["checked_at"]


def test_aggregate_health_reports_down_when_any_service_is_down(
    client, admin_token, auth_headers, monkeypatch
):
    monkeypatch.setattr(
        health_router,
        "build_adapters",
        lambda settings: [FakeAdapter("gitea"), FakeAdapter("loki", status="down")],
    )

    body = client.get("/api/v1/health", headers=auth_headers(admin_token)).json()

    assert body["status"] == "down"


def test_aggregate_health_reports_degraded_when_no_service_is_down(
    client, admin_token, auth_headers, monkeypatch
):
    monkeypatch.setattr(
        health_router,
        "build_adapters",
        lambda settings: [FakeAdapter("gitea"), FakeAdapter("jenkins", status="degraded")],
    )

    body = client.get("/api/v1/health", headers=auth_headers(admin_token)).json()

    assert body["status"] == "degraded"


def test_single_service_health_and_unknown_service(
    client, admin_token, auth_headers, monkeypatch
):
    monkeypatch.setattr(
        health_router,
        "build_adapters",
        lambda settings: [FakeAdapter("prometheus", version="2.55.0")],
    )

    found = client.get("/api/v1/health/prometheus", headers=auth_headers(admin_token))
    missing = client.get("/api/v1/health/nope", headers=auth_headers(admin_token))

    assert found.status_code == 200
    assert found.json()["version"] == "2.55.0"
    assert missing.status_code == 404
