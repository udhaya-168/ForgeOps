"""One authenticated call returning health plus dashboard headline metrics."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone

from fastapi import APIRouter, Depends

from ..adapters import build_adapters
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role
from ..models import PlatformSummary

router = APIRouter(prefix="/api/v1", tags=["summary"])


@router.get("/summary", response_model=PlatformSummary)
async def platform_summary(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> PlatformSummary:
    adapters = build_adapters(settings)
    results = await asyncio.gather(
        *(adapter.check() for adapter in adapters),
        *(adapter.summary() for adapter in adapters),
    )

    total = len(adapters)
    services = list(results[:total])
    sections = list(results[total:])

    states = {service.status for service in services}
    overall = "down" if "down" in states else "degraded" if "degraded" in states else "up"

    return PlatformSummary(
        status=overall,
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        services=services,
        sections=sections,
    )
