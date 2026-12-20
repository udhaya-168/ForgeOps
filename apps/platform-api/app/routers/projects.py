"""Software project registry.

Projects are the identity anchor for future workloads (ForgeOps itself,
OpsMind AI, CyberSentinel AI). Registration is open to developers; every
mutation is audited. ``health`` reports configuration state only - runtime
health probes per project are a later capability.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..db import Connection
from ..deps import UserPrincipal, get_db, require_role
from ..models import (
    AuditEventOut,
    ProjectCreateRequest,
    ProjectOut,
    ProjectUpdateRequest,
)
from ..repositories import AuditRepository, ProjectRepository
from ..services.projects import project_health, slugify

router = APIRouter(prefix="/api/v1/projects", tags=["projects"])


def _out(row: object) -> ProjectOut:
    return ProjectOut(
        id=row["id"],
        name=row["name"],
        slug=row["slug"],
        description=row["description"],
        repository_url=row["repository_url"],
        default_branch=row["default_branch"],
        environment=row["environment"],
        owner=row["owner"],
        build_config=row["build_config"],
        deploy_config=row["deploy_config"],
        is_archived=bool(row["is_archived"]),
        health=project_health(row),
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _get_or_404(repository: ProjectRepository, project_id: int) -> object:
    row = repository.find_by_id(project_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )
    return row


@router.get("", response_model=list[ProjectOut])
def list_projects(
    include_archived: bool = Query(default=False),
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("viewer")),
) -> list[ProjectOut]:
    rows = ProjectRepository(connection).list_all(include_archived=include_archived)
    return [_out(row) for row in rows]


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreateRequest,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
) -> ProjectOut:
    repository = ProjectRepository(connection)
    slug = payload.slug or slugify(payload.name)
    if repository.find_by_slug(slug) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A project with this slug already exists",
        )

    project_id = repository.create(
        name=payload.name,
        slug=slug,
        description=payload.description,
        repository_url=payload.repository_url,
        default_branch=payload.default_branch,
        environment=payload.environment,
        owner=payload.owner,
        build_config=payload.build_config,
        deploy_config=payload.deploy_config,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="project.create",
        outcome="success",
        target=slug,
        detail=f"environment={payload.environment}",
    )
    return _out(_get_or_404(repository, project_id))


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(
    project_id: int,
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("viewer")),
) -> ProjectOut:
    return _out(_get_or_404(ProjectRepository(connection), project_id))


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: int,
    payload: ProjectUpdateRequest,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
) -> ProjectOut:
    repository = ProjectRepository(connection)
    row = _get_or_404(repository, project_id)

    changes = payload.model_dump(exclude_none=True)
    repository.update(project_id, **changes)

    if "is_archived" in changes:
        action = "project.archive" if changes["is_archived"] else "project.restore"
    else:
        action = "project.update"
    AuditRepository(connection).record(
        actor=user.username,
        action=action,
        outcome="success",
        target=row["slug"],
        detail=", ".join(sorted(changes)) or None,
    )
    return _out(_get_or_404(repository, project_id))


@router.get("/{project_id}/history", response_model=list[AuditEventOut])
def project_history(
    project_id: int,
    limit: int = Query(default=20, ge=1, le=100),
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("viewer")),
) -> list[AuditEventOut]:
    row = _get_or_404(ProjectRepository(connection), project_id)
    events = AuditRepository(connection).list_for_target(row["slug"], limit=limit)
    return [AuditEventOut(**dict(event)) for event in events]
