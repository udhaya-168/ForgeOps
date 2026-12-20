"""Release Evidence Passports.

A passport is the traceable record of a release: source commit, build, tests,
security scan, SBOM, image, signature, approval, deployment and health
verification. Evidence that was not recorded is reported as missing, never
inferred.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..config import Settings
from ..db import Connection
from ..deps import UserPrincipal, get_db, get_settings, require_role
from ..models import (
    EVIDENCE_KINDS,
    EvidenceKind,
    ReleaseEvidenceOut,
    ReleaseEvidenceUpsert,
    ReleasePassportCreate,
    ReleasePassportOut,
)
from ..repositories import (
    AuditRepository,
    ProjectRepository,
    ReleasePassportRepository,
)
from .releases import _read_optional_text, parse_release_events

router = APIRouter(prefix="/api/v1/releases/passports", tags=["releases"])


def _out(repository: ReleasePassportRepository, row: object) -> ReleasePassportOut:
    evidence_rows = repository.evidence_for(row["id"])
    by_kind = {evidence["kind"]: evidence for evidence in evidence_rows}
    missing = [
        kind
        for kind in EVIDENCE_KINDS
        if kind not in by_kind or by_kind[kind]["status"] != "present"
    ]
    return ReleasePassportOut(
        id=row["id"],
        version=row["version"],
        project_id=row["project_id"],
        project_name=row["project_name"],
        commit_sha=row["commit_sha"],
        image=row["image"],
        notes=row["notes"],
        created_by=row["created_by"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        evidence=[
            ReleaseEvidenceOut(**dict(evidence)) for evidence in evidence_rows
        ],
        present=sum(1 for evidence in evidence_rows if evidence["status"] == "present"),
        missing=missing,
    )


@router.get("", response_model=list[ReleasePassportOut])
def list_passports(
    limit: int = Query(default=50, ge=1, le=100),
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("viewer")),
) -> list[ReleasePassportOut]:
    repository = ReleasePassportRepository(connection)
    return [_out(repository, row) for row in repository.list_all(limit=limit)]


@router.post("", response_model=ReleasePassportOut, status_code=status.HTTP_201_CREATED)
def create_passport(
    payload: ReleasePassportCreate,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
) -> ReleasePassportOut:
    repository = ReleasePassportRepository(connection)
    if repository.find_by_version(payload.version) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A passport with this version already exists",
        )
    if (
        payload.project_id is not None
        and ProjectRepository(connection).find_by_id(payload.project_id) is None
    ):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Project not found"
        )

    passport_id = repository.create(
        version=payload.version,
        project_id=payload.project_id,
        commit_sha=payload.commit_sha,
        image=payload.image,
        notes=payload.notes,
        created_by=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="release.passport.create",
        outcome="success",
        target=payload.version,
        detail=f"image={payload.image or 'none'}",
    )
    return _out(repository, repository.find_by_id(passport_id))


@router.get("/trace")
def trace_release(
    image: str = Query(default="", max_length=255),
    commit_sha: str = Query(default="", max_length=64),
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    """Find passports and deployment events for an image or commit."""

    repository = ReleasePassportRepository(connection)
    passports = [
        _out(repository, row)
        for row in repository.search(image=image, commit_sha=commit_sha)
    ]
    deployments = []
    if image:
        text = _read_optional_text(settings.release_log_path) or ""
        deployments = [
            event for event in parse_release_events(text) if event["image"] == image
        ]
    return {
        "query": {"image": image or None, "commit_sha": commit_sha or None},
        "passports": passports,
        "deployments": deployments,
    }


@router.get("/{passport_id}", response_model=ReleasePassportOut)
def get_passport(
    passport_id: int,
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("viewer")),
) -> ReleasePassportOut:
    repository = ReleasePassportRepository(connection)
    row = repository.find_by_id(passport_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Release passport not found"
        )
    return _out(repository, row)


@router.put("/{passport_id}/evidence/{kind}", response_model=ReleasePassportOut)
def record_evidence(
    passport_id: int,
    kind: EvidenceKind,
    payload: ReleaseEvidenceUpsert,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
) -> ReleasePassportOut:
    repository = ReleasePassportRepository(connection)
    row = repository.find_by_id(passport_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Release passport not found"
        )

    repository.upsert_evidence(
        passport_id,
        kind=kind,
        status=payload.status,
        reference=payload.reference,
        detail=payload.detail,
        recorded_by=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="release.passport.evidence",
        outcome="success",
        target=row["version"],
        detail=f"{kind}:{payload.status}",
    )
    return _out(repository, repository.find_by_id(passport_id))
