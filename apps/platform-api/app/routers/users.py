"""Local user management endpoints (administrators only)."""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..config import Settings
from ..db import Connection
from ..deps import UserPrincipal, get_db, get_settings, require_role
from ..models import UserCreateRequest, UserSummary, UserUpdateRequest
from ..repositories import AuditRepository, UserRepository

router = APIRouter(prefix="/api/v1/users", tags=["users"])
logger = logging.getLogger(__name__)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _summary(row: Any) -> UserSummary:
    return UserSummary(
        id=row["id"],
        username=row["username"],
        role=row["role"],
        is_active=bool(row["is_active"]),
        created_at=row["created_at"],
        last_login_at=row["last_login_at"],
    )


def _is_duplicate_username(exc: Exception) -> bool:
    if isinstance(exc, sqlite3.IntegrityError) and "unique" in str(exc).lower():
        return True
    return getattr(exc, "sqlstate", None) == "23505"


@router.get("", response_model=list[UserSummary])
def list_users(
    _user: UserPrincipal = Depends(require_role("admin")),
    connection: Connection = Depends(get_db),
) -> list[UserSummary]:
    rows = UserRepository(connection).list_all()
    return [_summary(row) for row in rows]


@router.post("", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: UserCreateRequest,
    request: Request,
    actor: UserPrincipal = Depends(require_role("admin")),
    connection: Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserSummary:
    users_repository = UserRepository(connection)
    audit_repository = AuditRepository(connection)
    client_ip = _client_ip(request)

    if users_repository.find_by_username(payload.username) is not None:
        audit_repository.record(
            actor=actor.username,
            action="user.create",
            outcome="failure",
            target=payload.username,
            detail="duplicate username",
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists",
        )

    try:
        user_id = users_repository.create(
            payload.username,
            payload.password,
            payload.role,
            iterations=settings.password_iterations,
            is_active=payload.is_active,
        )
    except Exception as exc:
        if _is_duplicate_username(exc):
            connection.rollback()
            audit_repository.record(
                actor=actor.username,
                action="user.create",
                outcome="failure",
                target=payload.username,
                detail="duplicate username",
                client_ip=client_ip,
            )
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Username already exists",
            ) from None
        raise

    row = users_repository.find_by_id(user_id)
    assert row is not None
    audit_repository.record(
        actor=actor.username,
        action="user.create",
        outcome="success",
        target=payload.username,
        detail=(
            f"role={payload.role}, "
            f"active={'true' if payload.is_active else 'false'}"
        ),
        client_ip=client_ip,
    )
    logger.info("Created user %r with role %s", payload.username, payload.role)
    return _summary(row)


@router.patch("/{user_id}", response_model=UserSummary)
def update_user(
    user_id: int,
    payload: UserUpdateRequest,
    request: Request,
    actor: UserPrincipal = Depends(require_role("admin")),
    connection: Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> UserSummary:
    users_repository = UserRepository(connection)
    audit_repository = AuditRepository(connection)
    client_ip = _client_ip(request)

    target = users_repository.find_by_id(user_id)
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    current_role = target["role"]
    current_active = bool(target["is_active"])
    new_role = payload.role if payload.role is not None else current_role
    new_active = (
        payload.is_active if payload.is_active is not None else current_active
    )

    removing_active_admin = (
        current_role == "admin"
        and current_active
        and (new_role != "admin" or not new_active)
    )
    if (
        removing_active_admin
        and users_repository.count_active_admins(exclude_user_id=user_id) == 0
    ):
        audit_repository.record(
            actor=actor.username,
            action="user.update",
            outcome="failure",
            target=target["username"],
            detail="last active administrator",
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one active administrator is required",
        )

    if user_id == actor.id and (
        new_role != current_role or new_active != current_active
    ):
        audit_repository.record(
            actor=actor.username,
            action="user.update",
            outcome="failure",
            target=target["username"],
            detail="self role or status change blocked",
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Administrators cannot change their own role or deactivate "
                "their own account"
            ),
        )

    update_role = payload.role if new_role != current_role else None
    update_active = (
        payload.is_active if new_active != current_active else None
    )
    update_password = payload.password

    changes: list[str] = []
    if update_role is not None:
        changes.append(f"role={new_role}")
    if update_active is not None:
        changes.append(f"active={'true' if new_active else 'false'}")
    if update_password is not None:
        changes.append("password reset")

    if changes:
        users_repository.update(
            user_id,
            role=update_role,
            is_active=update_active,
            password=update_password,
            iterations=settings.password_iterations,
        )
        audit_repository.record(
            actor=actor.username,
            action="user.update",
            outcome="success",
            target=target["username"],
            detail=", ".join(changes),
            client_ip=client_ip,
        )
        logger.info("Updated user %r: %s", target["username"], ", ".join(changes))

    updated = users_repository.find_by_id(user_id)
    assert updated is not None
    return _summary(updated)
