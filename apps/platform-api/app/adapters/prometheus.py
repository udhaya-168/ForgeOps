"""Prometheus adapter: metrics store health and build information."""

from __future__ import annotations

import httpx

from .base import ProbeResult, ServiceAdapter


class PrometheusAdapter(ServiceAdapter):
    name = "prometheus"

    def __init__(
        self,
        url: str,
        *,
        timeout: float = 3.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(url, timeout=timeout, transport=transport)

    async def _probe(self, client: httpx.AsyncClient) -> ProbeResult:
        response = await client.get("/api/v1/status/buildinfo")
        response.raise_for_status()
        payload = response.json()
        data = payload.get("data") or {}
        return ProbeResult(
            version=data.get("version"),
            detail="query API reachable",
        )
