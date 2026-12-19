"""Aggregated health for every upstream service the portal depends on."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status

from ..adapters import ServiceAdapter, build_adapters
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role
from ..models import HealthResponse, ServiceHealth

router = APIRouter(prefix="/api/v1", tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def platform_health(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    adapters = build_adapters(settings)
    services = list(await asyncio.gather(*(adapter.check() for adapter in adapters)))

    states = {service.status for service in services}
    overall = "down" if "down" in states else "degraded" if "degraded" in states else "up"

    return HealthResponse(
        status=overall,
        checked_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        services=services,
    )


@router.get("/health/{service_name}", response_model=ServiceHealth)
async def service_health(
    service_name: str,
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> ServiceHealth:
    adapters = build_adapters(settings)
    adapter: ServiceAdapter | None = next(
        (item for item in adapters if item.name == service_name), None
    )
    if adapter is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unknown service: {service_name}",
        )
    return await adapter.check()
