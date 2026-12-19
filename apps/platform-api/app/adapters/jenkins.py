"""Jenkins adapter: CI/CD controller health."""

from __future__ import annotations

import httpx

from .base import ProbeResult, ServiceAdapter


class JenkinsAdapter(ServiceAdapter):
    name = "jenkins"

    def __init__(
        self,
        url: str,
        *,
        user: str = "",
        token: str = "",
        timeout: float = 3.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        auth = (user, token) if user and token else None
        super().__init__(url, timeout=timeout, transport=transport, auth=auth)
        self._authenticated = auth is not None

    async def _probe(self, client: httpx.AsyncClient) -> ProbeResult:
        response = await client.get("/login")
        response.raise_for_status()
        return ProbeResult(
            version=response.headers.get("X-Jenkins"),
            detail="authenticated" if self._authenticated else "anonymous access",
        )

    async def _summarize(
        self, client: httpx.AsyncClient
    ) -> tuple[dict[str, int], str | None]:
        response = await client.get("/api/json", params={"tree": "jobs[name,color]"})
        response.raise_for_status()
        jobs = response.json().get("jobs") or []

        failing = sum(
            1 for job in jobs if str(job.get("color") or "").startswith("red")
        )
        unstable = sum(
            1 for job in jobs if str(job.get("color") or "").startswith("yellow")
        )
        return (
            {"jobs": len(jobs), "failing": failing, "unstable": unstable},
            "job totals and last-result colours",
        )

    async def list_jobs(self) -> list[dict]:
        tree = "jobs[name,color,url,lastBuild[number,result,timestamp,duration,building,url]]"
        async with self._client() as client:
            response = await client.get("/api/json", params={"tree": tree})
            response.raise_for_status()
            jobs = response.json().get("jobs") or []
            out = []
            for j in jobs:
                lb = j.get("lastBuild") or {}
                out.append({
                    "name": j.get("name"),
                    "color": j.get("color"),
                    "url": j.get("url"),
                    "last_build": {
                        "number": lb.get("number"),
                        "result": lb.get("result"),
                        "timestamp": lb.get("timestamp"),
                        "duration_ms": lb.get("duration"),
                        "building": lb.get("building"),
                        "url": lb.get("url"),
                    } if lb else None,
                })
            return out
