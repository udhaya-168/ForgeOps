"""Podman adapter: container runtime health through the rootless socket."""

from __future__ import annotations

from pathlib import Path

import httpx

from .base import AdapterUnavailable, ProbeResult, ServiceAdapter


class PodmanAdapter(ServiceAdapter):
    name = "podman"

    def __init__(
        self,
        socket_path: Path | str,
        *,
        timeout: float = 3.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._socket_path = Path(socket_path)
        if transport is None:
            transport = httpx.AsyncHTTPTransport(uds=str(self._socket_path))
        super().__init__("http://podman", timeout=timeout, transport=transport)

    def _validate(self) -> None:
        if not self._socket_path.exists():
            raise AdapterUnavailable(f"Podman socket not found: {self._socket_path}")

    async def _probe(self, client: httpx.AsyncClient) -> ProbeResult:
        response = await client.get("/v4.0.0/libpod/version")
        response.raise_for_status()
        payload = response.json()
        components = payload.get("Components") or []
        engine = next(
            (item for item in components if item.get("Name") == "Podman Engine"),
            components[0] if components else {},
        )
        return ProbeResult(
            version=engine.get("Version"),
            detail="rootless socket reachable",
        )

    async def _summarize(
        self, client: httpx.AsyncClient
    ) -> tuple[dict[str, int], str | None]:
        response = await client.get(
            "/v4.0.0/libpod/containers/json", params={"all": "true"}
        )
        response.raise_for_status()
        containers = response.json()
        running = sum(1 for item in containers if item.get("State") == "running")
        return (
            {"containers_total": len(containers), "containers_running": running},
            "containers known to the rootless engine",
        )

    async def list_containers(self) -> list[dict]:
        async with self._client() as client:
            response = await client.get("/v4.0.0/libpod/containers/json", params={"all": "true"})
            response.raise_for_status()
            containers = response.json()
            out = []
            for c in containers:
                names = c.get("Names") or []
                name = names[0] if names else c.get("Id", "")[:12]
                ports = c.get("Ports") or []
                port_strs = []
                for p in ports:
                    host = p.get("host_port")
                    cont = p.get("container_port")
                    if host and cont:
                        port_strs.append(f"{host}->{cont}")
                    elif cont:
                        port_strs.append(str(cont))
                out.append({
                    "id": (c.get("Id") or "")[:12],
                    "name": name,
                    "image": c.get("Image"),
                    "state": c.get("State"),
                    "status": c.get("Status"),
                    "created": c.get("Created"),
                    "started_at": c.get("StartedAt"),
                    "ports": port_strs,
                })
            # running first, then name
            out.sort(key=lambda x: (0 if x["state"] == "running" else 1, x["name"]))
            return out
