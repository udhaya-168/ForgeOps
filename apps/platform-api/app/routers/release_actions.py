"""Guarded release actions: deploy and rollback with confirmation and audit."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..actions import ActionDisabledError, ActionExecution, ActionService
from ..db import Connection
from ..deps import UserPrincipal, get_current_user, require_role
from ..models import (
    DeployActionRequest,
    ReleaseActionResponse,
    ReleaseActionStatus,
    RollbackActionRequest,
)
from ..repositories import AuditRepository

router = APIRouter(prefix="/api/v1/releases", tags=["releases"])
logger = logging.getLogger(__name__)


def _service(request: Request) -> ActionService:
    return request.app.state.action_service


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


def _record_audit(
    request: Request,
    *,
    actor: str,
    action: str,
    outcome: str,
    target: str | None,
    detail: str,
) -> None:
    try:
        connection: Connection = request.app.state.database.connect()
    except Exception:
        logger.exception("Could not connect to record %s audit event", action)
        return
    try:
        AuditRepository(connection).record(
            actor=actor,
            action=action,
            outcome=outcome,
            target=target,
            detail=detail,
            client_ip=_client_ip(request),
        )
    except Exception:
        logger.exception("Could not record %s audit event", action)
    finally:
        connection.close()


def _to_response(execution: ActionExecution) -> ReleaseActionResponse:
    return ReleaseActionResponse(
        action=execution.action,
        outcome=execution.result.outcome,
        exit_code=execution.result.exit_code,
        duration_ms=execution.duration_ms,
        target=execution.target,
        detail=execution.result.detail,
    )


def _run_action(
    request: Request,
    *,
    actor: UserPrincipal,
    action: str,
    audit_action: str,
    version: str | None = None,
) -> ReleaseActionResponse:
    service = _service(request)
    if not service.enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Guarded release actions are disabled",
        )
    try:
        execution = service.execute(
            "deploy" if action == "deploy" else "rollback", version=version
        )
    except ActionDisabledError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Guarded release actions are disabled",
        ) from None
    if execution is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Another release action is already in progress",
        )

    _record_audit(
        request,
        actor=actor.username,
        action=audit_action,
        outcome=execution.result.outcome,
        target=execution.target,
        detail=execution.result.detail,
    )
    return _to_response(execution)


@router.get("/actions", response_model=ReleaseActionStatus)
def get_action_status(
    request: Request,
    user: UserPrincipal = Depends(get_current_user),
) -> ReleaseActionStatus:
    return ReleaseActionStatus(**_service(request).status(user.role))


@router.post("/deploy", response_model=ReleaseActionResponse)
def deploy(
    payload: DeployActionRequest,
    request: Request,
    actor: UserPrincipal = Depends(require_role("developer")),
) -> ReleaseActionResponse:
    return _run_action(
        request,
        actor=actor,
        action="deploy",
        audit_action="release.deploy",
        version=payload.version,
    )


@router.post("/rollback", response_model=ReleaseActionResponse)
def rollback(
    payload: RollbackActionRequest,
    request: Request,
    actor: UserPrincipal = Depends(require_role("developer")),
) -> ReleaseActionResponse:
    return _run_action(
        request,
        actor=actor,
        action="rollback",
        audit_action="release.rollback",
    )
