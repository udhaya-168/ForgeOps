"""Loki adapter: centralized log store health."""

from __future__ import annotations

import httpx

from .base import ProbeResult, ServiceAdapter


class LokiAdapter(ServiceAdapter):
    name = "loki"

    def __init__(
        self,
        url: str,
        *,
        timeout: float = 3.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        super().__init__(url, timeout=timeout, transport=transport)

    async def _probe(self, client: httpx.AsyncClient) -> ProbeResult:
        response = await client.get("/loki/api/v1/status/buildinfo")
        response.raise_for_status()
        payload = response.json()
        return ProbeResult(
            version=payload.get("version"),
            detail="log API reachable",
        )
