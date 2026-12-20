"""Self-service developer portal.

Provides a caller-scoped summary (projects, environments, release routing,
pipeline status, documentation) and a recorded deployment-request workflow.
Approving a request does not execute a deployment: execution stays with the
guarded release actions.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..adapters.jenkins import JenkinsAdapter
from ..config import Settings
from ..db import Connection
from ..deps import UserPrincipal, get_db, get_settings, require_role
from ..models import (
    DeploymentRequestCreate,
    DeploymentRequestDecision,
    DeploymentRequestOut,
)
from ..repositories import (
    AuditRepository,
    DeploymentRequestRepository,
    ProjectRepository,
)
from ..services.projects import project_health
from .releases import parse_nginx_upstreams, parse_release_events

router = APIRouter(prefix="/api/v1/self-service", tags=["self-service"])

DOCUMENTATION = [
    {"title": "Platform overview", "path": "README.md"},
    {"title": "Portal UI plan", "path": "docs/ui-plan.md"},
    {"title": "Platform API", "path": "docs/platform-api.md"},
    {"title": "Security", "path": "docs/security.md"},
    {"title": "Backup and restore", "path": "docs/backup-restore.md"},
    {"title": "Git workflow", "path": "docs/git-workflow.md"},
]

REQUEST_ROLES = {"developer", "admin"}


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


async def _pipeline_jobs(settings: Settings) -> tuple[list[dict], bool]:
    adapter = JenkinsAdapter(
        settings.jenkins_url,
        user=settings.jenkins_user,
        token=settings.jenkins_token,
        timeout=settings.request_timeout_seconds,
    )
    try:
        return await adapter.list_jobs(), True
    except Exception:
        return [], False


def _request_out(row: object) -> DeploymentRequestOut:
    return DeploymentRequestOut(**dict(row))


@router.get("")
async def self_service_summary(
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    projects = ProjectRepository(connection).list_all()
    release_events = parse_release_events(_read_text(settings.release_log_path))[:5]
    current = parse_nginx_upstreams(_read_text(settings.nginx_config_path))
    jobs, jenkins_available = await _pipeline_jobs(settings)
    requests = DeploymentRequestRepository(connection).list_for(
        user.username, is_admin=user.role == "admin"
    )

    return {
        "user": {"username": user.username, "role": user.role},
        "capabilities": {
            "can_request_deployment": user.role in REQUEST_ROLES,
            "can_decide_deployment": user.role == "admin",
        },
        "projects": [
            {
                "id": project["id"],
                "name": project["name"],
                "slug": project["slug"],
                "environment": project["environment"],
                "owner": project["owner"],
                "health": project_health(project),
            }
            for project in projects
        ],
        "environments": sorted({project["environment"] for project in projects}),
        "release": {"current": current, "recent": release_events},
        "pipelines": {"available": jenkins_available, "jobs": jobs},
        "deployment_requests": [_request_out(row) for row in requests],
        "documentation": DOCUMENTATION,
    }


@router.get(
    "/deployment-requests", response_model=list[DeploymentRequestOut]
)
def list_deployment_requests(
    limit: int = Query(default=20, ge=1, le=100),
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("viewer")),
) -> list[DeploymentRequestOut]:
    rows = DeploymentRequestRepository(connection).list_for(
        user.username, is_admin=user.role == "admin", limit=limit
    )
    return [_request_out(row) for row in rows]


@router.post(
    "/deployment-requests",
    response_model=DeploymentRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def create_deployment_request(
    payload: DeploymentRequestCreate,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
) -> DeploymentRequestOut:
    project = ProjectRepository(connection).find_by_id(payload.project_id)
    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    if project["is_archived"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Project is archived",
        )

    repository = DeploymentRequestRepository(connection)
    request_id = repository.create(
        project_id=project["id"],
        requested_by=user.username,
        version=payload.version,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="deployment.request",
        outcome="success",
        target=project["slug"],
        detail=f"version={payload.version or 'current'}",
    )
    return _request_out(repository.find_by_id(request_id))


@router.patch(
    "/deployment-requests/{request_id}", response_model=DeploymentRequestOut
)
def decide_deployment_request(
    request_id: int,
    payload: DeploymentRequestDecision,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("admin")),
) -> DeploymentRequestOut:
    repository = DeploymentRequestRepository(connection)
    row = repository.find_by_id(request_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Deployment request not found",
        )
    if row["status"] != "pending":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Deployment request has already been decided",
        )

    repository.decide(
        request_id,
        status=payload.status,
        decided_by=user.username,
        note=payload.note,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action=f"deployment.{payload.status}",
        outcome="success",
        target=row["project_slug"],
        detail=f"request={request_id}",
    )
    return _request_out(repository.find_by_id(request_id))
