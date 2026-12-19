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
