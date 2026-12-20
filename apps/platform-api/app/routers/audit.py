"""Read-only audit trail (administrators only)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query

from ..db import Connection
from ..deps import UserPrincipal, get_db, require_role
from ..models import AuditEventOut
from ..repositories import AuditRepository

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get("", response_model=list[AuditEventOut])
def list_events(
    limit: int = Query(default=50, ge=1, le=200),
    action: str | None = Query(default=None, max_length=64),
    _user: UserPrincipal = Depends(require_role("admin")),
    connection: Connection = Depends(get_db),
) -> list[AuditEventOut]:
    rows = AuditRepository(connection).list_events(limit=limit, action=action)
    return [AuditEventOut(**dict(row)) for row in rows]
