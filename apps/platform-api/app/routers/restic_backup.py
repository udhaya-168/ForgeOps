"""Restic backup, integrity check and restore operations.

Restores are administrator-only, require strict confirmation, and must target
a path inside the configured restore root. Every attempt is recorded.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..config import Settings
from ..db import Connection
from ..deps import UserPrincipal, get_db, get_settings, require_role
from ..models import ResticRestorePlanRequest, ResticRestoreRequest, ResticRunOut
from ..repositories import AuditRepository, ResticRunRepository
from ..services import restic
from ..services.supply_chain import ToolFailed, ToolUnavailable, tool_available

router = APIRouter(prefix="/api/v1/backup/restic", tags=["backup"])


def _require_tool(settings: Settings) -> None:
    if not tool_available(settings.restic_path):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="restic is not installed",
        )


def _require_repository(settings: Settings) -> None:
    if not settings.restic_repository:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Restic repository is not configured",
        )


def _password_file(settings: Settings) -> Path:
    path = settings.restic_password_file
    if path is None or not path.is_file():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Restic password file is not configured",
        )
    return path


def _tool_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ToolUnavailable):
        return HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        )
    return HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc))


def _record(
    connection: Connection,
    *,
    kind: str,
    snapshot_id: str | None,
    target: str | None,
    outcome: str,
    detail: str,
    actor: str,
) -> None:
    ResticRunRepository(connection).create(
        kind=kind,
        snapshot_id=snapshot_id,
        target=target,
        outcome=outcome,
        detail=detail,
        actor=actor,
    )


def _safe_target(settings: Settings, raw: str) -> Path:
    root = settings.restic_restore_root.resolve()
    target = Path(raw).expanduser()
    if not target.is_absolute():
        target = root / target
    resolved = target.resolve()
    if resolved != root and root not in resolved.parents:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Restore target must be inside the configured restore root",
        )
    return resolved


def _timeout(settings: Settings) -> float:
    return float(settings.tool_timeout_seconds)


@router.get("/status")
def restic_status(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    available = tool_available(settings.restic_path)
    configured = bool(settings.restic_repository)
    password = settings.restic_password_file
    password_configured = bool(password and password.is_file())
    snapshots: list[dict] = []
    error: str | None = None

    if not available:
        error = "restic is not installed"
    elif not configured:
        error = "Restic repository is not configured"
    elif not password_configured:
        error = "Restic password file is not configured"
    else:
        try:
            snapshots = restic.list_snapshots(
                restic_path=settings.restic_path,
                repository=settings.restic_repository,
                password_file=password,
                timeout=_timeout(settings),
            )
        except (ToolUnavailable, ToolFailed) as exc:
            error = str(exc)

    return {
        "available": available,
        "repository_configured": configured,
        "password_file_configured": password_configured,
        "snapshots": snapshots,
        "error": error,
    }


@router.get("/snapshots")
def list_restic_snapshots(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    _require_tool(settings)
    _require_repository(settings)
    password = _password_file(settings)
    try:
        return restic.list_snapshots(
            restic_path=settings.restic_path,
            repository=settings.restic_repository,
            password_file=password,
            timeout=_timeout(settings),
        )
    except (ToolUnavailable, ToolFailed) as exc:
        raise _tool_error(exc) from exc


@router.post("/backup")
def run_restic_backup(
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    _require_tool(settings)
    _require_repository(settings)
    password = _password_file(settings)
    paths = settings.restic_backup_path_list
    if not paths:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="No backup paths are configured",
        )

    try:
        detail = restic.backup(
            restic_path=settings.restic_path,
            repository=settings.restic_repository,
            password_file=password,
            paths=paths,
            timeout=_timeout(settings),
        )
    except (ToolUnavailable, ToolFailed) as exc:
        _record(
            connection,
            kind="backup",
            snapshot_id=None,
            target=",".join(paths)[:200],
            outcome="failure",
            detail=str(exc),
            actor=user.username,
        )
        raise _tool_error(exc) from exc

    _record(
        connection,
        kind="backup",
        snapshot_id=None,
        target=",".join(paths)[:200],
        outcome="success",
        detail=detail,
        actor=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="backup.restic.backup",
        outcome="success",
        target="restic",
        detail=detail,
    )
    return {"ok": True, "detail": detail}


@router.post("/check")
def check_restic_repository(
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    _require_tool(settings)
    _require_repository(settings)
    password = _password_file(settings)

    try:
        detail = restic.check(
            restic_path=settings.restic_path,
            repository=settings.restic_repository,
            password_file=password,
            timeout=_timeout(settings),
        )
    except (ToolUnavailable, ToolFailed) as exc:
        _record(
            connection,
            kind="check",
            snapshot_id=None,
            target=None,
            outcome="failure",
            detail=str(exc),
            actor=user.username,
        )
        raise _tool_error(exc) from exc

    _record(
        connection,
        kind="check",
        snapshot_id=None,
        target=None,
        outcome="success",
        detail=detail,
        actor=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="backup.restic.check",
        outcome="success",
        target="restic",
        detail=detail,
    )
    return {"ok": True, "detail": detail}


@router.post("/restore-plan")
def plan_restore(
    payload: ResticRestorePlanRequest,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    _require_tool(settings)
    _require_repository(settings)
    password = _password_file(settings)
    target = _safe_target(settings, payload.target)

    try:
        detail = restic.restore(
            restic_path=settings.restic_path,
            repository=settings.restic_repository,
            password_file=password,
            snapshot_id=payload.snapshot_id,
            target=target,
            dry_run=True,
            timeout=_timeout(settings),
        )
    except (ToolUnavailable, ToolFailed) as exc:
        _record(
            connection,
            kind="restore_plan",
            snapshot_id=payload.snapshot_id,
            target=str(target),
            outcome="failure",
            detail=str(exc),
            actor=user.username,
        )
        raise _tool_error(exc) from exc

    _record(
        connection,
        kind="restore_plan",
        snapshot_id=payload.snapshot_id,
        target=str(target),
        outcome="success",
        detail=detail,
        actor=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="backup.restic.plan",
        outcome="success",
        target=payload.snapshot_id,
        detail=f"target={target}",
    )
    return {"ok": True, "dry_run": True, "target": str(target), "detail": detail}


@router.post("/restore")
def execute_restore(
    payload: ResticRestoreRequest,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("admin")),
    settings: Settings = Depends(get_settings),
) -> dict:
    _require_tool(settings)
    _require_repository(settings)
    password = _password_file(settings)
    target = _safe_target(settings, payload.target)

    try:
        detail = restic.restore(
            restic_path=settings.restic_path,
            repository=settings.restic_repository,
            password_file=password,
            snapshot_id=payload.snapshot_id,
            target=target,
            dry_run=False,
            timeout=_timeout(settings),
        )
    except (ToolUnavailable, ToolFailed) as exc:
        _record(
            connection,
            kind="restore",
            snapshot_id=payload.snapshot_id,
            target=str(target),
            outcome="failure",
            detail=str(exc),
            actor=user.username,
        )
        raise _tool_error(exc) from exc

    _record(
        connection,
        kind="restore",
        snapshot_id=payload.snapshot_id,
        target=str(target),
        outcome="success",
        detail=detail,
        actor=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="backup.restic.restore",
        outcome="success",
        target=payload.snapshot_id,
        detail=f"target={target}",
    )
    return {"ok": True, "target": str(target), "detail": detail}


@router.get("/runs", response_model=list[ResticRunOut])
def restic_runs(
    limit: int = Query(default=20, ge=1, le=100),
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("viewer")),
) -> list[ResticRunOut]:
    rows = ResticRunRepository(connection).list_all(limit=limit)
    return [ResticRunOut(**dict(row)) for row in rows]
