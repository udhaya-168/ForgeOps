"""Shared FastAPI dependencies: settings, database, authentication, RBAC."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from typing import Iterator

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from .config import Settings
from .db import connect
from .security import LoginThrottle, decode_access_token

ROLE_RANK = {"viewer": 1, "developer": 2, "admin": 3}

bearer_scheme = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class UserPrincipal:
    id: int
    username: str
    role: str


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_throttle(request: Request) -> LoginThrottle:
    return request.app.state.login_throttle


def get_db(request: Request) -> Iterator[sqlite3.Connection]:
    connection = connect(request.app.state.settings.database_path)
    try:
        yield connection
    finally:
        connection.close()


def _unauthorized(detail: str = "Not authenticated") -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    settings: Settings = Depends(get_settings),
    connection: sqlite3.Connection = Depends(get_db),
) -> UserPrincipal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()

    try:
        payload = decode_access_token(settings, credentials.credentials)
    except jwt.PyJWTError:
        raise _unauthorized("Invalid or expired token") from None

    username = payload.get("sub")
    if not isinstance(username, str) or not username:
        raise _unauthorized("Invalid token subject")

    row = connection.execute(
        "SELECT id, username, role, is_active FROM users WHERE username = ?",
        (username,),
    ).fetchone()
    if row is None or not row["is_active"]:
        raise _unauthorized("User is not active")

    return UserPrincipal(id=row["id"], username=row["username"], role=row["role"])


def require_role(minimum: str) -> UserPrincipal:
    """Dependency factory enforcing a minimum role in the hierarchy."""

    if minimum not in ROLE_RANK:
        raise ValueError(f"unknown role: {minimum}")

    def dependency(user: UserPrincipal = Depends(get_current_user)) -> UserPrincipal:
        if ROLE_RANK.get(user.role, 0) < ROLE_RANK[minimum]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient permissions",
            )
        return user

    return dependency
