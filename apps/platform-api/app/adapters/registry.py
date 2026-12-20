"""OCI distribution registry adapter.

Talks to the Docker Registry HTTP API v2 of the local registry
(``127.0.0.1:5000``). Supports read-only catalog/tag/manifest inspection and
manifest promotion (server-side copy). Deletion is deliberately not
implemented: cleanup is proposal-only.
"""

from __future__ import annotations

import httpx

MANIFEST_ACCEPT = ", ".join(
    (
        "application/vnd.docker.distribution.manifest.v2+json",
        "application/vnd.docker.distribution.manifest.list.v2+json",
        "application/vnd.oci.image.manifest.v1+json",
        "application/vnd.oci.image.index.v1+json",
    )
)


class RegistryError(Exception):
    """Sanitized registry failure safe to show to the caller."""


class RegistryUnavailable(RegistryError):
    """The registry cannot be reached or returned a server error."""


class RegistryNotFound(RegistryError):
    """The requested repository, tag or manifest does not exist."""


class RegistryConflict(RegistryError):
    """The target tag already exists and overwrite was not requested."""


class RegistryAdapter:
    name = "registry"

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 3.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._transport = transport

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._base_url,
            timeout=self._timeout,
            transport=self._transport,
            follow_redirects=True,
        )

    async def _request(
        self,
        client: httpx.AsyncClient,
        method: str,
        path: str,
        **kwargs: object,
    ) -> httpx.Response:
        try:
            response = await client.request(method, path, **kwargs)
        except httpx.TimeoutException:
            raise RegistryUnavailable(
                f"registry timed out after {self._timeout:g}s"
            ) from None
        except httpx.HTTPError as exc:
            raise RegistryUnavailable(
                f"registry unreachable ({type(exc).__name__})"
            ) from None

        if response.status_code == 404:
            raise RegistryNotFound("registry object not found")
        if response.status_code in (401, 403):
            raise RegistryError("registry denied access")
        if response.status_code >= 500:
            raise RegistryUnavailable(f"registry error (HTTP {response.status_code})")
        if response.status_code >= 400:
            raise RegistryError(f"registry request failed (HTTP {response.status_code})")
        return response

    async def repositories(self) -> list[str]:
        async with self._client() as client:
            response = await self._request(client, "GET", "/v2/_catalog")
        repositories = response.json().get("repositories") or []
        return sorted(str(name) for name in repositories)

    async def tags(self, repository: str) -> list[str]:
        async with self._client() as client:
            response = await self._request(
                client, "GET", f"/v2/{repository}/tags/list"
            )
        tags = response.json().get("tags") or []
        return sorted(str(tag) for tag in tags)

    async def manifest(self, repository: str, tag: str) -> dict:
        async with self._client() as client:
            response = await self._request(
                client,
                "GET",
                f"/v2/{repository}/manifests/{tag}",
                headers={"Accept": MANIFEST_ACCEPT},
            )
            digest = response.headers.get("Docker-Content-Digest")
            content_type = response.headers.get("Content-Type", "unknown")
            size = len(response.content)
            layers: list[int] = []
            config_digest: str | None = None
            try:
                body = response.json()
                layers = [
                    int(layer["size"])
                    for layer in body.get("layers") or []
                    if isinstance(layer.get("size"), int)
                ]
                config_digest = (body.get("config") or {}).get("digest")
            except (ValueError, TypeError, AttributeError):
                body = {}

            created: str | None = None
            if config_digest:
                try:
                    config_response = await self._request(
                        client, "GET", f"/v2/{repository}/blobs/{config_digest}"
                    )
                    created = config_response.json().get("created")
                except (RegistryError, ValueError, AttributeError):
                    created = None

        return {
            "repository": repository,
            "tag": tag,
            "digest": digest,
            "media_type": content_type,
            "size_bytes": size,
            "layers": len(layers),
            "layer_bytes": sum(layers),
            "created": created,
        }

    async def promote(
        self,
        *,
        source_repository: str,
        source_tag: str,
        target_repository: str,
        target_tag: str,
        overwrite: bool = False,
    ) -> dict:
        source_path = f"/v2/{source_repository}/manifests/{source_tag}"
        target_path = f"/v2/{target_repository}/manifests/{target_tag}"

        async with self._client() as client:
            source = await self._request(
                client, "GET", source_path, headers={"Accept": MANIFEST_ACCEPT}
            )
            if not overwrite:
                existing = await client.head(
                    target_path, headers={"Accept": MANIFEST_ACCEPT}
                )
                if existing.status_code == 200:
                    raise RegistryConflict(
                        f"{target_repository}:{target_tag} already exists"
                    )

            try:
                body = source.json()
            except ValueError:
                raise RegistryError("registry returned a non-JSON manifest") from None
            if "manifests" in body and "layers" not in body:
                raise RegistryError(
                    "manifest lists cannot be promoted; promote a platform-specific image"
                )

            blobs = [layer.get("digest") for layer in body.get("layers") or []]
            config_digest = (body.get("config") or {}).get("digest")
            if config_digest:
                blobs.append(config_digest)
            for digest in blobs:
                if not isinstance(digest, str) or not digest:
                    continue
                # Link each blob to the target repository before the manifest
                # is accepted (cross-repository mount, no data copy).
                mounted = await self._request(
                    client,
                    "POST",
                    f"/v2/{target_repository}/blobs/uploads/"
                    f"?mount={digest}&from={source_repository}",
                )
                if mounted.status_code != 201:
                    raise RegistryError(
                        f"could not mount blob {digest[:19]} into {target_repository}"
                    )

            content_type = source.headers.get(
                "Content-Type",
                "application/vnd.docker.distribution.manifest.v2+json",
            )
            promoted = await self._request(
                client,
                "PUT",
                target_path,
                content=source.content,
                headers={"Content-Type": content_type},
            )

        return {
            "source": f"{source_repository}:{source_tag}",
            "target": f"{target_repository}:{target_tag}",
            "digest": promoted.headers.get("Docker-Content-Digest")
            or source.headers.get("Docker-Content-Digest"),
        }
