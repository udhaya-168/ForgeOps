from __future__ import annotations

import json

from app.routers.security import _gitleaks_config

VIEWER_PASSWORD = "test-viewer-password"

GITLEAKS_CONFIG = """
[extend]
useDefault = true

[[rules]]
id = "forgeops-canary-secret"
description = "internal-config-marker"
regex = '''TEST_SECRET_[0-9]{6}'''

[[allowlists]]
description = "internal-allowlist-marker"
paths = ['''^docs/example\\.md$''']
regexTarget = "match"
regexes = ['''example''']
condition = "AND"
"""


def _configure(settings, tmp_path, *, config=GITLEAKS_CONFIG, gitleaks=None, trivy=None):
    security_dir = tmp_path / "security"
    reports_dir = security_dir / "reports"
    reports_dir.mkdir(parents=True)
    if config is not None:
        (security_dir / "gitleaks.toml").write_text(config, encoding="utf-8")
    if gitleaks is not None:
        (reports_dir / "gitleaks-report.json").write_text(gitleaks, encoding="utf-8")
    if trivy is not None:
        (reports_dir / "trivy-report.json").write_text(trivy, encoding="utf-8")
    settings.security_dir = security_dir
    return security_dir


def test_security_status_requires_auth(client):
    assert client.get("/api/v1/security/status").status_code == 401


def test_security_status_returns_clean_gate_for_viewer(
    client, make_user, login, auth_headers, settings, tmp_path
):
    make_user("viewer")
    token = login("viewer", VIEWER_PASSWORD).json()["access_token"]
    _configure(
        settings,
        tmp_path,
        gitleaks="[]",
        trivy=json.dumps(
            {
                "ArtifactName": "api-image.tar",
                "Results": [
                    {
                        "Target": "secret-marker.tar",
                        "Vulnerabilities": [],
                    }
                ],
            }
        ),
    )

    response = client.get("/api/v1/security/status", headers=auth_headers(token))

    assert response.status_code == 200
    body = response.json()
    assert body["gitleaks"] == {
        "config_present": True,
        "extends_default_rules": True,
        "custom_rules": 1,
        "allowlists": 1,
        "canary_rule": True,
    }
    assert body["reports"]["gitleaks"]["present"] is True
    assert body["reports"]["gitleaks"]["status"] == "clean"
    assert body["reports"]["gitleaks"]["findings"] == 0
    assert body["reports"]["gitleaks"]["size_bytes"] == 2
    assert body["reports"]["gitleaks"]["updated_at"] is not None
    assert body["reports"]["trivy"]["present"] is True
    assert body["reports"]["trivy"]["status"] == "clean"
    assert body["reports"]["trivy"]["vulnerabilities"] == 0
    assert body["reports"]["trivy"]["artifact"] == "api-image.tar"
    assert body["reports"]["trivy"]["updated_at"] is not None
    assert body["gate_status"] == "clean"
    text = response.text
    assert "internal-config-marker" not in text
    assert "internal-allowlist-marker" not in text
    assert "secret-marker.tar" not in text


def test_security_status_missing_files_return_incomplete_without_error(
    client, admin_token, auth_headers, settings, tmp_path
):
    settings.security_dir = tmp_path / "missing"

    response = client.get("/api/v1/security/status", headers=auth_headers(admin_token))

    assert response.status_code == 200
    assert response.json() == {
        "gitleaks": {
            "config_present": False,
            "extends_default_rules": False,
            "custom_rules": 0,
            "allowlists": 0,
            "canary_rule": False,
        },
        "reports": {
            "gitleaks": {
                "present": False,
                "status": "missing",
                "updated_at": None,
                "size_bytes": 0,
                "findings": None,
            },
            "trivy": {
                "present": False,
                "status": "missing",
                "updated_at": None,
                "size_bytes": 0,
                "vulnerabilities": None,
                "artifact": None,
            },
        },
        "gate_status": "incomplete",
    }


def test_security_status_reports_findings_counts_only(
    client, admin_token, auth_headers, settings, tmp_path
):
    _configure(
        settings,
        tmp_path,
        gitleaks=json.dumps(
            [{"Description": "hidden-finding-marker", "File": "hidden-file"}]
        ),
        trivy=json.dumps(
            {
                "ArtifactName": "api-image.tar",
                "Results": [
                    {
                        "Vulnerabilities": [
                            {"VulnerabilityID": "CVE-0000-0001"},
                            {"VulnerabilityID": "CVE-0000-0002"},
                        ]
                    },
                    {"Vulnerabilities": [{"VulnerabilityID": "CVE-0000-0003"}]},
                ],
            }
        ),
    )

    response = client.get(
        "/api/v1/security/status", headers=auth_headers(admin_token)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reports"]["gitleaks"]["status"] == "findings"
    assert body["reports"]["gitleaks"]["findings"] == 1
    assert body["reports"]["trivy"]["status"] == "findings"
    assert body["reports"]["trivy"]["vulnerabilities"] == 3
    assert body["gate_status"] == "findings"
    assert "hidden-finding-marker" not in response.text
    assert "CVE-0000-0001" not in response.text


def test_security_status_marks_malformed_reports_invalid(
    client, admin_token, auth_headers, settings, tmp_path
):
    _configure(
        settings,
        tmp_path,
        gitleaks="not json",
        trivy=json.dumps({"ArtifactName": "api-image.tar", "Results": "bad"}),
    )

    response = client.get(
        "/api/v1/security/status", headers=auth_headers(admin_token)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["reports"]["gitleaks"]["status"] == "invalid"
    assert body["reports"]["gitleaks"]["findings"] is None
    assert body["reports"]["trivy"]["status"] == "invalid"
    assert body["reports"]["trivy"]["vulnerabilities"] is None
    assert body["reports"]["trivy"]["artifact"] is None
    assert body["gate_status"] == "incomplete"


def test_security_status_unreadable_config_returns_503(
    client, admin_token, auth_headers, settings, tmp_path
):
    security_dir = tmp_path / "security"
    (security_dir / "gitleaks.toml").mkdir(parents=True)
    settings.security_dir = security_dir

    response = client.get(
        "/api/v1/security/status", headers=auth_headers(admin_token)
    )

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Security data unavailable: IsADirectoryError"
    }


def test_gitleaks_config_parsing_handles_missing_entries():
    assert _gitleaks_config(None) == {
        "config_present": False,
        "extends_default_rules": False,
        "custom_rules": 0,
        "allowlists": 0,
        "canary_rule": False,
    }
    assert _gitleaks_config("[extend]\nuseDefault = false\n") == {
        "config_present": True,
        "extends_default_rules": False,
        "custom_rules": 0,
        "allowlists": 0,
        "canary_rule": False,
    }
