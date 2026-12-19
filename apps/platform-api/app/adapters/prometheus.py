"""Prometheus adapter: metrics store health and build information."""

from __future__ import annotations

import asyncio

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

    async def _summarize(
        self, client: httpx.AsyncClient
    ) -> tuple[dict[str, int], str | None]:
        async def scalar(query: str) -> int:
            response = await client.get("/api/v1/query", params={"query": query})
            response.raise_for_status()
            result = ((response.json().get("data") or {}).get("result") or [])
            if not result:
                return 0
            try:
                return int(float(result[0]["value"][1]))
            except (KeyError, IndexError, TypeError, ValueError):
                return 0

        targets_up, targets_total, firing_alerts = await asyncio.gather(
            scalar("sum(up)"),
            scalar("count(up)"),
            scalar('sum(ALERTS{alertstate="firing"})'),
        )
        return (
            {
                "targets_up": targets_up,
                "targets_total": targets_total,
                "firing_alerts": firing_alerts,
            },
            "instant PromQL queries",
        )

    async def list_targets(self) -> list[dict]:
        async with self._client() as client:
            response = await client.get("/api/v1/targets")
            response.raise_for_status()
            data = response.json().get("data", {})
            active = data.get("activeTargets", [])
            out = []
            for t in active:
                labels = t.get("labels", {}) or {}
                out.append({
                    "job": labels.get("job"),
                    "instance": labels.get("instance"),
                    "health": t.get("health"),
                    "lastError": t.get("lastError") or "",
                    "lastScrape": t.get("lastScrape"),
                    "scrapeUrl": t.get("scrapeUrl"),
                })
            return out
