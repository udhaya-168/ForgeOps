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

    async def _scalar(self, client: httpx.AsyncClient, query: str) -> float | None:
        response = await client.get("/api/v1/query", params={"query": query})
        response.raise_for_status()
        result = ((response.json().get("data") or {}).get("result") or [])
        if not result:
            return None
        try:
            return float(result[0]["value"][1])
        except (KeyError, IndexError, TypeError, ValueError):
            return None

    async def infrastructure_metrics(self) -> dict:
        async with self._client() as client:
            # host info
            info_resp = await client.get("/api/v1/query", params={"query": "node_uname_info"})
            info_resp.raise_for_status()
            info_res = ((info_resp.json().get("data") or {}).get("result") or [])
            info = (info_res[0].get("metric") or {}) if info_res else {}

            mem_total = await self._scalar(client, "node_memory_MemTotal_bytes")
            mem_avail = await self._scalar(client, "node_memory_MemAvailable_bytes")
            disk_size = await self._scalar(client, 'node_filesystem_size_bytes{mountpoint="/",fstype!="rootfs"}')
            disk_avail = await self._scalar(client, 'node_filesystem_avail_bytes{mountpoint="/",fstype!="rootfs"}')
            load1 = await self._scalar(client, "node_load1")
            load5 = await self._scalar(client, "node_load5")
            load15 = await self._scalar(client, "node_load15")
            cpu_count = await self._scalar(client, 'count(count by (cpu) (node_cpu_seconds_total{mode="idle"}))')
            uptime = await self._scalar(client, "node_time_seconds - node_boot_time_seconds")

            def pct(used: float | None, total: float | None) -> float | None:
                if used is None or total is None or total == 0:
                    return None
                return round((used / total) * 100, 1)

            mem_used = (mem_total - mem_avail) if (mem_total is not None and mem_avail is not None) else None
            disk_used = (disk_size - disk_avail) if (disk_size is not None and disk_avail is not None) else None

            return {
                "hostname": info.get("nodename"),
                "os": f'{info.get("sysname", "")} {info.get("release", "")}'.strip() or None,
                "machine": info.get("machine"),
                "cpu_cores": int(cpu_count) if cpu_count is not None else None,
                "load_1": load1,
                "load_5": load5,
                "load_15": load15,
                "memory_total_bytes": int(mem_total) if mem_total is not None else None,
                "memory_used_bytes": int(mem_used) if mem_used is not None else None,
                "memory_used_percent": pct(mem_used, mem_total),
                "disk_total_bytes": int(disk_size) if disk_size is not None else None,
                "disk_used_bytes": int(disk_used) if disk_used is not None else None,
                "disk_used_percent": pct(disk_used, disk_size),
                "uptime_seconds": int(uptime) if uptime is not None else None,
            }
