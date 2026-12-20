"""Local Podman image inventory (read-only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from ..adapters.podman import PodmanAdapter
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/registry", tags=["registry"])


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
