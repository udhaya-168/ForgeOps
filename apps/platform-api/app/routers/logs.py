"""Loki logs (read-only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..adapters.loki import LokiAdapter
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/logs", tags=["logs"])


@router.get("/query")
async def query_logs(
    query: str = Query(default='{job=~".+"}', min_length=1, max_length=500),
    limit: int = Query(default=100, ge=1, le=200),
    since_minutes: int = Query(default=60, ge=5, le=1440),
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    adapter = LokiAdapter(settings.loki_url, timeout=settings.request_timeout_seconds)
    try:
        return await adapter.query_logs(
            query=query, limit=limit, since_minutes=since_minutes
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Loki unavailable: {exc.__class__.__name__}",
        ) from exc
