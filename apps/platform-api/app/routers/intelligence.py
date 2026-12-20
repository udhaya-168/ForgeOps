"""Engineering intelligence read endpoints.

Each endpoint is deterministic evidence first; AI explanations are optional
and never required for the result.
"""

from __future__ import annotations

import os
import shutil

from fastapi import APIRouter, Depends

from ..deps import UserPrincipal, require_role
from ..services.resources import assess

router = APIRouter(prefix="/api/v1/intelligence", tags=["intelligence"])


def memory_percent() -> float:
    """Memory in use from /proc/meminfo (0.0 when unavailable)."""

    try:
        values: dict[str, int] = {}
        with open("/proc/meminfo", encoding="ascii") as meminfo:
            for line in meminfo:
                key, _, rest = line.partition(":")
                values[key.strip()] = int(rest.strip().split()[0])
    except (OSError, ValueError, IndexError):
        return 0.0
    total = values.get("MemTotal", 0)
    available = values.get("MemAvailable", values.get("MemFree", 0))
    if total <= 0:
        return 0.0
    return (total - available) / total * 100


@router.get("/resources")
def resource_readiness(
    _user: UserPrincipal = Depends(require_role("viewer")),
) -> dict:
    disk = shutil.disk_usage("/")
    load_1 = os.getloadavg()[0] if hasattr(os, "getloadavg") else 0.0
    return assess(
        cpu_count=os.cpu_count() or 1,
        load_1=load_1,
        memory_percent=memory_percent(),
        disk_percent=(disk.used / disk.total * 100) if disk.total else 0.0,
    )
