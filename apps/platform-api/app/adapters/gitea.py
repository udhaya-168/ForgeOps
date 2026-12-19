"""Gitea adapter: source control and repository metadata."""

from __future__ import annotations

import httpx

from .base import ProbeResult, ServiceAdapter


class GiteaAdapter(ServiceAdapter):
    name = "gitea"

    def __init__(
        self,
        url: str,
        *,
        token: str = "",
        timeout: float = 3.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        headers = {"Authorization": f"token {token}"} if token else {}
        super().__init__(url, timeout=timeout, transport=transport, headers=headers)

    async def _probe(self, client: httpx.AsyncClient) -> ProbeResult:
        response = await client.get("/api/v1/version")
        response.raise_for_status()
        payload = response.json()
        return ProbeResult(
            version=payload.get("version"),
            detail="API reachable",
        )

    async def _summarize(
        self, client: httpx.AsyncClient
    ) -> tuple[dict[str, int], str | None]:
        response = await client.get("/api/v1/repos/search", params={"limit": 50})
        response.raise_for_status()
        repositories = response.json().get("data") or []
        return (
            {"repositories": len(repositories)},
            "repositories visible to the API account (max 50)",
        )

    async def list_repositories(self) -> list[dict]:
        async with self._client() as client:
            response = await client.get("/api/v1/repos/search", params={"limit": 50})
            response.raise_for_status()
            repos = response.json().get("data") or []
            out = []
            for r in repos:
                owner = (r.get("owner") or {}).get("login")
                out.append({
                    "id": r.get("id"),
                    "name": r.get("name"),
                    "full_name": r.get("full_name"),
                    "owner": owner,
                    "description": r.get("description") or "",
                    "default_branch": r.get("default_branch"),
                    "private": r.get("private"),
                    "empty": r.get("empty"),
                    "html_url": r.get("html_url"),
                    "clone_url": r.get("clone_url"),
                    "updated_at": r.get("updated_at"),
                    "language": r.get("language") or "",
                })
            return out
