"""Release passport policy evaluation.

Deterministic rules map missing release evidence to findings. Severity is
fixed per evidence kind so the result is explainable and reproducible.
"""

from __future__ import annotations

SEVERITY_BY_KIND = {
    "commit": "high",
    "build": "high",
    "tests": "high",
    "security_scan": "critical",
    "sbom": "high",
    "image": "medium",
    "signature": "high",
    "approval": "medium",
    "deployment": "medium",
    "health_verification": "medium",
}

TITLE_BY_KIND = {
    "commit": "Source commit not recorded",
    "build": "Build evidence missing",
    "tests": "Test evidence missing",
    "security_scan": "Security scan evidence missing",
    "sbom": "SBOM missing",
    "image": "Image reference missing",
    "signature": "Image signature not verified",
    "approval": "Release approval missing",
    "deployment": "Deployment evidence missing",
    "health_verification": "Post-deployment health verification missing",
}


def evaluate_passport(passport_id: int, missing: list[str]) -> list[dict]:
    """Return deterministic findings for evidence that is not present."""

    findings = []
    for kind in missing:
        findings.append(
            {
                "fingerprint": f"passport:{passport_id}:{kind}",
                "kind": kind,
                "severity": SEVERITY_BY_KIND.get(kind, "medium"),
                "title": TITLE_BY_KIND.get(kind, f"Evidence missing: {kind}"),
                "detail": f"Release passport {passport_id} has no present '{kind}' evidence",
            }
        )
    return findings
