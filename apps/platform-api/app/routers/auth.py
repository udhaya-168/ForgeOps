"""Authentication endpoints: password login, JWT issuing, current user."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPAuthorizationCredentials
from starlette.concurrency import run_in_threadpool

from ..config import Settings
from ..db import Connection
from ..deps import UserPrincipal, get_current_user, get_db, get_settings, get_throttle
from ..deps import bearer_scheme
from ..models import LoginRequest, TokenResponse, UserOut
from ..repositories import AuditRepository, RevokedTokenRepository, UserRepository
from ..security import (
    LoginThrottle,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
logger = logging.getLogger(__name__)

# Verifying against a dummy hash for unknown usernames keeps the response time
# close to a real failed login, so attackers cannot enumerate accounts by timing.
DUMMY_PASSWORD_HASH = hash_password("forgeops-placeholder-password", 600_000)


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    settings: Settings = Depends(get_settings),
    connection: Connection = Depends(get_db),
    throttle: LoginThrottle = Depends(get_throttle),
) -> TokenResponse:
    client_ip = _client_ip(request)
    key = (payload.username.casefold(), client_ip)

    if throttle.is_blocked(key):
        retry_after = throttle.retry_after(key)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many failed login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )

    users_repository = UserRepository(connection)
    audit_repository = AuditRepository(connection)
    row = users_repository.find_for_authentication(payload.username)

    encoded = row["password_hash"] if row is not None else DUMMY_PASSWORD_HASH
    password_ok = await run_in_threadpool(verify_password, payload.password, encoded)

    if row is None or not row["is_active"] or not password_ok:
        throttle.record_failure(key)
        audit_repository.record(
            actor=payload.username,
            action="auth.login",
            outcome="failure",
            detail="invalid credentials",
            client_ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password",
        )

    throttle.clear(key)
    users_repository.update_last_login(row["id"])

    token, expires_in = create_access_token(settings, row["username"], row["role"])
    audit_repository.record(
        actor=row["username"],
        action="auth.login",
        outcome="success",
        target=row["username"],
        detail="password login",
        client_ip=client_ip,
    )
    logger.info("Login succeeded for %s", row["username"])

    return TokenResponse(
        access_token=token,
        expires_in=expires_in,
        user=UserOut(username=row["username"], role=row["role"]),
    )


@router.get("/me", response_model=UserOut)
def me(user: UserPrincipal = Depends(get_current_user)) -> UserOut:
    return UserOut(username=user.username, role=user.role)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    user: UserPrincipal = Depends(get_current_user),
    connection: Connection = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Revoke the presented token until its natural expiry."""

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated"
        )
    payload = decode_access_token(settings, credentials.credentials)
    jti = payload.get("jti")
    expires_at = payload.get("exp")
    if isinstance(jti, str) and isinstance(expires_at, int):
        RevokedTokenRepository(connection).revoke(
            jti=jti, expires_at=expires_at, revoked_by=user.username
        )
    AuditRepository(connection).record(
        actor=user.username, action="auth.logout", outcome="success"
    )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
