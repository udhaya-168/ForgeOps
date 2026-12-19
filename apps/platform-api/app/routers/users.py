"""Local user listing for the User Management module (administrators only)."""

from __future__ import annotations

import sqlite3

from fastapi import APIRouter, Depends

from ..deps import UserPrincipal, get_db, require_role
from ..models import UserSummary

router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.get("", response_model=list[UserSummary])
def list_users(
    _user: UserPrincipal = Depends(require_role("admin")),
    connection: sqlite3.Connection = Depends(get_db),
) -> list[UserSummary]:
    rows = connection.execute(
        """
        SELECT id, username, role, is_active, created_at, last_login_at
        FROM users
        ORDER BY username COLLATE NOCASE
        """
    ).fetchall()

    return [
        UserSummary(
            id=row["id"],
            username=row["username"],
            role=row["role"],
            is_active=bool(row["is_active"]),
            created_at=row["created_at"],
            last_login_at=row["last_login_at"],
        )
        for row in rows
    ]
