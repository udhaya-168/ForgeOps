"""Host/infrastructure metrics (read-only, via Prometheus/node-exporter)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from ..adapters.prometheus import PrometheusAdapter
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/infrastructure", tags=["infrastructure"])


@router.get("/metrics")
async def get_metrics(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    adapter = PrometheusAdapter(settings.prometheus_url, timeout=settings.request_timeout_seconds)
    try:
        return await adapter.infrastructure_metrics()
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Prometheus unavailable: {exc.__class__.__name__}",
        ) from exc
