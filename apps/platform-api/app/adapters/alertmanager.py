"""Alertmanager adapter: alert routing health."""

from __future__ import annotations

import httpx

from .base import ProbeResult, ServiceAdapter


class AlertmanagerAdapter(ServiceAdapter):
    name = "alertmanager"

    def __init__(
        self,
        url: str,
        *,
        timeout: float = 3.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(url, timeout=timeout, transport=transport)

    async def _probe(self, client: httpx.AsyncClient) -> ProbeResult:
        response = await client.get("/api/v2/status")
        response.raise_for_status()
        payload = response.json()
        version_info = payload.get("versionInfo") or {}
        return ProbeResult(
            version=version_info.get("version"),
            detail="alert API reachable",
        )

    async def _summarize(
        self, client: httpx.AsyncClient
    ) -> tuple[dict[str, int], str | None]:
        response = await client.get(
            "/api/v2/alerts",
            params={"active": "true", "silenced": "false", "inhibited": "false"},
        )
        response.raise_for_status()
        alerts = response.json()
        return (
            {"active_alerts": len(alerts)},
            "active, unsilenced alerts",
        )

    async def list_alerts(self) -> list[dict]:
        """Return active Alertmanager alerts as plain dicts."""
        async with self._client() as client:
            response = await client.get(
                "/api/v2/alerts",
                params={"active": "true", "silenced": "false", "inhibited": "false"},
            )
            response.raise_for_status()
            data = response.json()
            return data if isinstance(data, list) else []
