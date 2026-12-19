"""Jenkins pipelines/jobs (read-only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from ..adapters.jenkins import JenkinsAdapter
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/pipelines", tags=["pipelines"])


@router.get("/jobs")
async def list_jobs(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    adapter = JenkinsAdapter(
        settings.jenkins_url,
        user=settings.jenkins_user,
        token=settings.jenkins_token,
        timeout=settings.request_timeout_seconds,
    )
    try:
        return await adapter.list_jobs()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Jenkins unavailable: {exc.__class__.__name__}",
        ) from exc
