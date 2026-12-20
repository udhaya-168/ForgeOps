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

    async def _summarize(
        self, client: httpx.AsyncClient
    ) -> tuple[dict[str, int], str | None]:
        response = await client.get(
            "/loki/api/v1/query",
            params={"query": 'sum(count_over_time({job=~".+"}[1h]))'},
        )
        response.raise_for_status()
        result = ((response.json().get("data") or {}).get("result") or [])
        if not result:
            return {"log_lines_last_hour": 0}, "log lines across all jobs, last hour"
        try:
            total = int(float(result[0]["value"][1]))
        except (KeyError, IndexError, TypeError, ValueError):
            total = 0
        return {"log_lines_last_hour": total}, "log lines across all jobs, last hour"

    async def query_logs(
        self, query: str, limit: int = 100, since_minutes: int = 60
    ) -> list[dict]:
        limit = max(1, min(limit, 200))
        since_minutes = max(5, min(since_minutes, 1440))
        async with self._client() as client:
            response = await client.get(
                "/loki/api/v1/query_range",
                params={
                    "query": query,
                    "limit": str(limit),
                    "since": f"{since_minutes}m",
                    "direction": "backward",
                },
            )
            response.raise_for_status()
            streams = ((response.json().get("data") or {}).get("result") or [])
            entries: list[dict] = []
            for stream in streams:
                labels = stream.get("stream") or {}
                for ts, line in stream.get("values") or []:
                    entries.append({
                        "ts": ts,
                        "line": line,
                        "job": labels.get("job"),
                        "container": labels.get("container") or labels.get("service_name"),
                        "level": labels.get("detected_level"),
                    })
            # newest first, bounded
            entries.sort(key=lambda e: e["ts"], reverse=True)
            return entries[:limit]
