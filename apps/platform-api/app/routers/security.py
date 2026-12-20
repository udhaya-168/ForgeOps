"""Read-only security scan configuration and report metadata."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, status

from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/security", tags=["security"])


def _read_optional(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Security data unavailable: {exc.__class__.__name__}",
        ) from exc


def _gitleaks_config(text: str | None) -> dict:
    if text is None:
        return {
            "config_present": False,
            "extends_default_rules": False,
            "custom_rules": 0,
            "allowlists": 0,
            "canary_rule": False,
        }
    return {
        "config_present": True,
        "extends_default_rules": bool(
            re.search(r"(?m)^\s*useDefault\s*=\s*true\s*$", text)
        ),
        "custom_rules": len(re.findall(r"(?m)^\s*\[\[rules\]\]\s*$", text)),
        "allowlists": len(re.findall(r"(?m)^\s*\[\[allowlists\]\]\s*$", text)),
        "canary_rule": bool(
            re.search(r'(?m)^\s*id\s*=\s*"forgeops-canary-secret"\s*$', text)
        ),
    }


def _report_metadata(path: Path, report_type: str) -> dict:
    try:
        stat = path.stat()
        raw = path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        missing: dict = {
            "present": False,
            "status": "missing",
            "updated_at": None,
            "size_bytes": 0,
        }
        if report_type == "gitleaks":
            missing["findings"] = None
        else:
            missing["vulnerabilities"] = None
            missing["artifact"] = None
        return missing
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Security data unavailable: {exc.__class__.__name__}",
        ) from exc

    updated_at = datetime.fromtimestamp(
        stat.st_mtime, tz=timezone.utc
    ).isoformat(timespec="seconds")
    base = {
        "present": True,
        "updated_at": updated_at,
        "size_bytes": stat.st_size,
    }

    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = None
        parse_failed = True
    else:
        parse_failed = False

    if report_type == "gitleaks":
        if parse_failed or not isinstance(data, list):
            return {**base, "status": "invalid", "findings": None}
        findings = len(data)
        return {
            **base,
            "status": "clean" if findings == 0 else "findings",
            "findings": findings,
        }

    if parse_failed or not isinstance(data, dict):
        return {
            **base,
            "status": "invalid",
            "vulnerabilities": None,
            "artifact": None,
        }
    results = data.get("Results")
    if results is None:
        results = []
    elif not isinstance(results, list):
        return {
            **base,
            "status": "invalid",
            "vulnerabilities": None,
            "artifact": None,
        }
    vulnerabilities = 0
    for result in results:
        if not isinstance(result, dict):
            continue
        entries = result.get("Vulnerabilities")
        if isinstance(entries, list):
            vulnerabilities += len(entries)
    artifact = data.get("ArtifactName")
    return {
        **base,
        "status": "clean" if vulnerabilities == 0 else "findings",
        "vulnerabilities": vulnerabilities,
        "artifact": artifact if isinstance(artifact, str) else None,
    }


@router.get("/status")
async def security_status(
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    config = _gitleaks_config(_read_optional(settings.security_dir / "gitleaks.toml"))
    reports_dir = settings.security_dir / "reports"
    gitleaks_report = _report_metadata(
        reports_dir / "gitleaks-report.json", "gitleaks"
    )
    trivy_report = _report_metadata(reports_dir / "trivy-report.json", "trivy")

    statuses = {gitleaks_report["status"], trivy_report["status"]}
    if "findings" in statuses:
        gate_status = "findings"
    elif statuses == {"clean"}:
        gate_status = "clean"
    else:
        gate_status = "incomplete"

    return {
        "gitleaks": config,
        "reports": {
            "gitleaks": gitleaks_report,
            "trivy": trivy_report,
        },
        "gate_status": gate_status,
    }
