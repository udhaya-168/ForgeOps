"""Local Podman image inventory and OCI registry operations.

Registry reads are open to viewers; manifest promotion is developer+ and
audited. Deletion is intentionally absent: cleanup is proposal-only.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field, field_validator

from ..adapters.podman import PodmanAdapter
from ..adapters.registry import (
    RegistryAdapter,
    RegistryConflict,
    RegistryError,
    RegistryNotFound,
    RegistryUnavailable,
)
from ..config import Settings
from ..db import Connection
from ..deps import UserPrincipal, get_db, get_settings, require_role
from ..repositories import AuditRepository

router = APIRouter(prefix="/api/v1/registry", tags=["registry"])

REPOSITORY_PATTERN = r"^[a-z0-9]+([._-][a-z0-9]+)*(/[a-z0-9]+([._-][a-z0-9]+)*)*$"
TAG_PATTERN = r"^[A-Za-z0-9_][A-Za-z0-9._-]{0,127}$"


def _adapter(request: Request, settings: Settings) -> RegistryAdapter:
    return RegistryAdapter(
        settings.registry_url,
        timeout=settings.request_timeout_seconds,
        transport=request.app.state.registry_transport,
    )


def _http_error(exc: RegistryError) -> HTTPException:
    if isinstance(exc, RegistryNotFound):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, RegistryConflict):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, RegistryUnavailable):
        return HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Registry unavailable: {exc}",
        )
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY, detail=f"Registry error: {exc}"
    )


class PromotionRequest(BaseModel):
    source_repository: str = Field(min_length=1, max_length=255, pattern=REPOSITORY_PATTERN)
    source_tag: str = Field(min_length=1, max_length=128, pattern=TAG_PATTERN)
    target_repository: str = Field(min_length=1, max_length=255, pattern=REPOSITORY_PATTERN)
    target_tag: str = Field(min_length=1, max_length=128, pattern=TAG_PATTERN)
    overwrite: bool = False

    @field_validator(
        "source_repository",
        "source_tag",
        "target_repository",
        "target_tag",
        mode="before",
    )
    @classmethod
    def strip_fields(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


@router.get("/images")
async def list_images(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    adapter = PodmanAdapter(
        settings.podman_socket, timeout=settings.request_timeout_seconds
    )
    try:
        return await adapter.list_images()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Podman unavailable: {exc.__class__.__name__}",
        ) from exc


@router.get("/repositories")
async def list_repositories(
    request: Request,
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> list[str]:
    try:
        return await _adapter(request, settings).repositories()
    except RegistryError as exc:
        raise _http_error(exc) from exc


@router.get("/repositories/{repository:path}/tags")
async def list_repository_tags(
    repository: str,
    request: Request,
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    try:
        tags = await _adapter(request, settings).tags(repository)
    except RegistryError as exc:
        raise _http_error(exc) from exc
    return {"repository": repository, "tags": tags}


@router.get("/repositories/{repository:path}/tags/{tag}")
async def repository_tag_manifest(
    repository: str,
    tag: str,
    request: Request,
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    try:
        return await _adapter(request, settings).manifest(repository, tag)
    except RegistryError as exc:
        raise _http_error(exc) from exc


@router.post("/promotions")
async def promote_image(
    payload: PromotionRequest,
    request: Request,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    try:
        result = await _adapter(request, settings).promote(
            source_repository=payload.source_repository,
            source_tag=payload.source_tag,
            target_repository=payload.target_repository,
            target_tag=payload.target_tag,
            overwrite=payload.overwrite,
        )
    except RegistryError as exc:
        AuditRepository(connection).record(
            actor=user.username,
            action="registry.promote",
            outcome="failure",
            target=f"{payload.target_repository}:{payload.target_tag}",
            detail=str(exc),
        )
        raise _http_error(exc) from exc

    AuditRepository(connection).record(
        actor=user.username,
        action="registry.promote",
        outcome="success",
        target=f"{payload.target_repository}:{payload.target_tag}",
        detail=f"from {payload.source_repository}:{payload.source_tag}",
    )
    return result


@router.get("/cleanup-proposals")
async def cleanup_proposals(
    request: Request,
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    adapter = _adapter(request, settings)
    try:
        repositories = await adapter.repositories()
    except RegistryError as exc:
        raise _http_error(exc) from exc

    local_tags: set[str] = set()
    images_available = True
    try:
        images = await PodmanAdapter(
            settings.podman_socket, timeout=settings.request_timeout_seconds
        ).list_images()
        local_tags = {tag for image in images for tag in image["tags"]}
    except Exception:
        images_available = False

    proposals: list[dict] = []
    for repository in repositories[:20]:
        try:
            tags = await adapter.tags(repository)
        except RegistryError:
            continue
        entries = []
        for tag in tags[:10]:
            try:
                entries.append(await adapter.manifest(repository, tag))
            except RegistryError:
                continue
        if len(entries) < 2:
            continue
        entries.sort(key=lambda entry: entry.get("created") or "", reverse=True)
        for entry in entries[1:]:
            references = (
                f"localhost:5000/{repository}:{entry['tag']}",
                f"{repository}:{entry['tag']}",
            )
            if any(reference in local_tags for reference in references):
                continue
            proposals.append(
                {
                    "repository": repository,
                    "tag": entry["tag"],
                    "digest": entry["digest"],
                    "size_bytes": entry["size_bytes"],
                    "created": entry["created"],
                    "newer_tag": entries[0]["tag"],
                    "reason": "superseded by a newer tag and not referenced by a local image",
                }
            )

    return {
        "proposed": proposals[:50],
        "scanned_repositories": len(repositories),
        "images_available": images_available,
        "note": "Proposals only. Nothing is deleted automatically.",
    }
