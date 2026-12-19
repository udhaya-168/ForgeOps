from __future__ import annotations

from app.models import ServiceHealth, SummarySection
from app.routers import summary as summary_router


class FakeAdapter:
    def __init__(self, name: str, status: str = "up", metrics: dict[str, int] | None = None):
        self.name = name
        self._status = status
        self._metrics = metrics or {}

    async def check(self) -> ServiceHealth:
        return ServiceHealth(name=self.name, status=self._status, latency_ms=2, version="1.0")

    async def summary(self) -> SummarySection:
        return SummarySection(
            name=self.name,
            status=self._status,
            latency_ms=2,
            metrics=self._metrics,
            detail="fake summary",
        )


def test_summary_requires_authentication(client):
    assert client.get("/api/v1/summary").status_code == 401


def test_summary_combines_health_and_metrics(
    client, admin_token, auth_headers, monkeypatch
):
    monkeypatch.setattr(
        summary_router,
        "build_adapters",
        lambda settings: [
            FakeAdapter("gitea", metrics={"repositories": 1}),
            FakeAdapter("podman", metrics={"containers_running": 13}),
        ],
    )

    response = client.get("/api/v1/summary", headers=auth_headers(admin_token))

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "up"
    assert body["generated_at"]
    assert [service["name"] for service in body["services"]] == ["gitea", "podman"]
    assert body["sections"][0]["metrics"] == {"repositories": 1}
    assert body["sections"][1]["metrics"] == {"containers_running": 13}


def test_summary_overall_status_is_down_when_a_service_is_down(
    client, admin_token, auth_headers, monkeypatch
):
    monkeypatch.setattr(
        summary_router,
        "build_adapters",
        lambda settings: [FakeAdapter("gitea"), FakeAdapter("loki", status="down")],
    )

    body = client.get("/api/v1/summary", headers=auth_headers(admin_token)).json()

    assert body["status"] == "down"
    assert body["sections"][1]["status"] == "down"
