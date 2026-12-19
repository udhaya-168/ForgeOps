"""Alertmanager alerts (read-only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from ..adapters.alertmanager import AlertmanagerAdapter
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/alerts", tags=["alerts"])


@router.get("")
async def list_alerts(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    adapter = AlertmanagerAdapter(settings.alertmanager_url, timeout=settings.request_timeout_seconds)
    try:
        return await adapter.list_alerts()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Alertmanager unavailable: {exc.__class__.__name__}",
        ) from exc
