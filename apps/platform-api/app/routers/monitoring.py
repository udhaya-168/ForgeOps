"""Prometheus monitoring data (read-only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from ..adapters.prometheus import PrometheusAdapter
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/monitoring", tags=["monitoring"])


@router.get("/targets")
async def list_targets(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    adapter = PrometheusAdapter(settings.prometheus_url, timeout=settings.request_timeout_seconds)
    try:
        return await adapter.list_targets()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Prometheus unavailable: {exc.__class__.__name__}",
        ) from exc
