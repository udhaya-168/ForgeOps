"""Gitea source control data (read-only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from ..adapters.gitea import GiteaAdapter
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/source-control", tags=["source-control"])


@router.get("/repos")
async def list_repos(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    adapter = GiteaAdapter(settings.gitea_url, token=settings.gitea_token, timeout=settings.request_timeout_seconds)
    try:
        return await adapter.list_repositories()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Gitea unavailable: {exc.__class__.__name__}",
        ) from exc
