"""Read-only audit trail (administrators only)."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends, Query

from ..deps import UserPrincipal, get_db, require_role
from ..models import AuditEventOut

router = APIRouter(prefix="/api/v1/audit", tags=["audit"])


@router.get("", response_model=list[AuditEventOut])
def list_events(
    limit: int = Query(default=50, ge=1, le=200),
    action: str | None = Query(default=None, max_length=64),
    _user: UserPrincipal = Depends(require_role("admin")),
    connection: sqlite3.Connection = Depends(get_db),
) -> list[AuditEventOut]:
    if action:
        rows = connection.execute(
            "SELECT * FROM audit_events WHERE action = ? ORDER BY id DESC LIMIT ?",
            (action, limit),
        ).fetchall()
    else:
        rows = connection.execute(
            "SELECT * FROM audit_events ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()

    return [AuditEventOut(**dict(row)) for row in rows]
