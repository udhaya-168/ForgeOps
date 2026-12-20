"""Supply-chain security: SBOM, signature verification, passport policy and
findings remediation.

External tools are never faked: when Syft or Cosign is unavailable the API
returns an explicit error instead of a simulated scan.
"""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..config import Settings
from ..db import Connection
from ..deps import UserPrincipal, get_db, get_settings, require_role
from ..models import (
    EVIDENCE_KINDS,
    SbomRequest,
    SecurityFindingOut,
    SecurityFindingUpdate,
    SignatureVerifyRequest,
    SupplyChainArtifactOut,
)
from ..repositories import (
    AuditRepository,
    ReleasePassportRepository,
    SecurityFindingRepository,
    SupplyChainArtifactRepository,
)
from ..services.release_policy import evaluate_passport
from ..services.supply_chain import (
    ToolFailed,
    ToolUnavailable,
    generate_sbom,
    tool_available,
    verify_signature,
)

router = APIRouter(prefix="/api/v1/security", tags=["security"])

MAX_SBOM_BYTES = 2_000_000


@router.get("/tools")
def supply_chain_tools(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> list[dict]:
    public_key = settings.cosign_public_key_path
    return [
        {
            "name": "Syft",
            "available": tool_available(settings.syft_path),
            "detail": settings.syft_path,
        },
        {
            "name": "Cosign",
            "available": tool_available(settings.cosign_path),
            "detail": settings.cosign_path,
        },
        {
            "name": "Cosign public key",
            "available": bool(public_key and public_key.is_file()),
            "detail": str(public_key) if public_key else "not configured",
        },
    ]


@router.get("/artifacts", response_model=list[SupplyChainArtifactOut])
def list_supply_chain_artifacts(
    limit: int = Query(default=20, ge=1, le=100),
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("viewer")),
) -> list[SupplyChainArtifactOut]:
    rows = SupplyChainArtifactRepository(connection).list_all(limit=limit)
    return [SupplyChainArtifactOut(**dict(row)) for row in rows]


@router.post(
    "/sbom",
    response_model=SupplyChainArtifactOut,
    status_code=status.HTTP_201_CREATED,
)
def create_sbom(
    payload: SbomRequest,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
    settings: Settings = Depends(get_settings),
) -> SupplyChainArtifactOut:
    try:
        document = generate_sbom(
            payload.image,
            syft_path=settings.syft_path,
            timeout=float(settings.tool_timeout_seconds),
        )
    except ToolUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except ToolFailed as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    content = json.dumps(document)
    if len(content.encode("utf-8")) > MAX_SBOM_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="SBOM exceeds the 2 MB storage limit",
        )
    packages = len(document.get("packages") or [])
    repository = SupplyChainArtifactRepository(connection)
    artifact_id = repository.create(
        kind="sbom",
        image=payload.image,
        content=content,
        detail=f"{packages} packages",
        created_by=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="security.sbom",
        outcome="success",
        target=payload.image,
        detail=f"packages={packages}",
    )
    row = repository.find_by_id(artifact_id)
    return SupplyChainArtifactOut(**dict(row))


@router.post("/verify-signature")
def verify_image_signature(
    payload: SignatureVerifyRequest,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    if settings.cosign_public_key_path is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cosign public key is not configured",
        )
    try:
        result = verify_signature(
            payload.image,
            cosign_path=settings.cosign_path,
            public_key=settings.cosign_public_key_path,
            timeout=float(settings.tool_timeout_seconds),
        )
    except ToolUnavailable as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    except ToolFailed as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)
        ) from exc

    SupplyChainArtifactRepository(connection).create(
        kind="signature",
        image=payload.image,
        content=json.dumps(result),
        detail="verified",
        created_by=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="security.verify_signature",
        outcome="success",
        target=payload.image,
    )
    return result


@router.post(
    "/passports/{passport_id}/evaluate",
    response_model=list[SecurityFindingOut],
)
def evaluate_release_passport(
    passport_id: int,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
) -> list[SecurityFindingOut]:
    passport_repository = ReleasePassportRepository(connection)
    passport = passport_repository.find_by_id(passport_id)
    if passport is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Release passport not found"
        )

    by_kind = {
        evidence["kind"]: evidence["status"]
        for evidence in passport_repository.evidence_for(passport_id)
    }
    missing = [kind for kind in EVIDENCE_KINDS if by_kind.get(kind) != "present"]

    repository = SecurityFindingRepository(connection)
    created = sum(
        1
        for finding in evaluate_passport(passport_id, missing)
        if repository.create_if_absent(
            passport_id=passport_id, source="passport_policy", **finding
        )
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="security.evaluate",
        outcome="success",
        target=passport["version"],
        detail=f"missing={len(missing)} new_findings={created}",
    )
    return [
        SecurityFindingOut(**dict(finding))
        for finding in repository.list_all(passport_id=passport_id, limit=100)
    ]


@router.get("/findings", response_model=list[SecurityFindingOut])
def list_findings(
    status_filter: str | None = Query(
        default=None,
        alias="status",
        pattern="^(open|remediated|accepted)$",
    ),
    limit: int = Query(default=50, ge=1, le=200),
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("viewer")),
) -> list[SecurityFindingOut]:
    rows = SecurityFindingRepository(connection).list_all(
        status=status_filter, limit=limit
    )
    return [SecurityFindingOut(**dict(row)) for row in rows]


@router.patch("/findings/{finding_id}", response_model=SecurityFindingOut)
def resolve_finding(
    finding_id: int,
    payload: SecurityFindingUpdate,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("developer")),
) -> SecurityFindingOut:
    repository = SecurityFindingRepository(connection)
    row = repository.find_by_id(finding_id)
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Finding not found"
        )
    if row["status"] != "open":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Finding has already been resolved",
        )

    repository.resolve(
        finding_id,
        status=payload.status,
        note=payload.note,
        resolved_by=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="security.finding.resolve",
        outcome="success",
        target=row["fingerprint"],
        detail=payload.status,
    )
    return SecurityFindingOut(**dict(repository.find_by_id(finding_id)))
