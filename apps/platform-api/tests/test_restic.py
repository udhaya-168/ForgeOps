from __future__ import annotations

import json
from pathlib import Path

SNAPSHOTS = [
    {
        "id": "abc123",
        "short_id": "abc123",
        "time": "2026-12-20T00:00:00Z",
        "paths": ["/data"],
        "hostname": "host",
        "tags": [],
    }
]

GOOD_TOOL = (
    '[ -n "$RESTIC_REPOSITORY" ] || exit 9\n'
    'case "$1" in\n'
    f"  snapshots) echo '{json.dumps(SNAPSHOTS)}' ;;\n"
    "  backup) echo 'snapshot abc123 saved' ;;\n"
    "  check) echo 'no errors were found' ;;\n"
    "  restore)\n"
    "    case \"$*\" in\n"
    "      *--dry-run*) echo 'would restore 3 files' ;;\n"
    "      *) echo 'restored 3 files' ;;\n"
    "    esac ;;\n"
    "  *) exit 2 ;;\n"
    "esac\n"
)


def write_tool(path: Path, body: str) -> Path:
    path.write_text("#!/bin/sh\n" + body)
    path.chmod(0o755)
    return path


def configure(settings, tmp_path, script: str = GOOD_TOOL):
    settings.restic_path = str(write_tool(tmp_path / "restic", script))
    settings.restic_repository = str(tmp_path / "repo")
    password = tmp_path / "restic.pass"
    password.write_text("test-password")
    password.chmod(0o600)
    settings.restic_password_file = password
    settings.restic_backup_paths = str(tmp_path / "data")
    settings.restic_restore_root = tmp_path / "restore"
    return settings


def test_restic_requires_authentication(client):
    assert client.get("/api/v1/backup/restic/status").status_code == 401
    assert client.get("/api/v1/backup/restic/runs").status_code == 401
    assert client.post("/api/v1/backup/restic/backup").status_code == 401


def test_status_reports_missing_tool(client, admin_token, auth_headers, settings):
    settings.restic_path = "/nonexistent/restic"

    response = client.get(
        "/api/v1/backup/restic/status", headers=auth_headers(admin_token)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert body["snapshots"] == []
    assert body["error"] == "restic is not installed"


def test_status_and_snapshots_with_stub_tool(
    client, admin_token, auth_headers, settings, tmp_path
):
    configure(settings, tmp_path)
    headers = auth_headers(admin_token)

    status = client.get("/api/v1/backup/restic/status", headers=headers)
    assert status.status_code == 200
    body = status.json()
    assert body["available"] is True
    assert body["repository_configured"] is True
    assert body["password_file_configured"] is True
    assert body["error"] is None
    assert body["snapshots"][0]["short_id"] == "abc123"

    snapshots = client.get("/api/v1/backup/restic/snapshots", headers=headers)
    assert snapshots.status_code == 200
    assert snapshots.json() == SNAPSHOTS


def test_backup_requires_configuration(
    client, admin_token, auth_headers, settings, tmp_path
):
    configure(settings, tmp_path)
    headers = auth_headers(admin_token)
    settings.restic_repository = ""
    assert (
        client.post("/api/v1/backup/restic/backup", headers=headers).status_code
        == 409
    )

    settings.restic_repository = str(tmp_path / "repo")
    settings.restic_backup_paths = ""
    response = client.post("/api/v1/backup/restic/backup", headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"] == "No backup paths are configured"


def test_backup_and_check_record_runs_and_audit(
    client, admin_token, auth_headers, settings, tmp_path
):
    configure(settings, tmp_path)
    headers = auth_headers(admin_token)

    backup = client.post("/api/v1/backup/restic/backup", headers=headers)
    assert backup.status_code == 200, backup.text
    assert backup.json() == {"ok": True, "detail": "snapshot abc123 saved"}

    check = client.post("/api/v1/backup/restic/check", headers=headers)
    assert check.status_code == 200
    assert check.json()["detail"] == "no errors were found"

    runs = client.get("/api/v1/backup/restic/runs", headers=headers)
    assert [run["kind"] for run in runs.json()] == ["check", "backup"]
    assert all(run["outcome"] == "success" for run in runs.json())

    audit = client.get("/api/v1/audit?action=backup.restic.backup", headers=headers)
    assert len(audit.json()) == 1


def test_tool_failure_is_sanitized_and_recorded(
    client, admin_token, auth_headers, settings, tmp_path
):
    configure(settings, tmp_path, "echo hidden-detail >&2\nexit 1\n")
    headers = auth_headers(admin_token)

    response = client.post("/api/v1/backup/restic/backup", headers=headers)

    assert response.status_code == 502
    assert response.json()["detail"] == "restic exited with status 1"
    assert "hidden-detail" not in response.text
    runs = client.get("/api/v1/backup/restic/runs", headers=headers).json()
    assert runs[0]["outcome"] == "failure"


def test_restore_is_admin_only_confirmed_and_bounded(
    client, admin_token, auth_headers, make_user, login, settings, tmp_path
):
    configure(settings, tmp_path)
    make_user("dev-user", role="developer")
    developer = auth_headers(
        login("dev-user", "test-viewer-password").json()["access_token"]
    )
    admin = auth_headers(admin_token)
    payload = {"snapshot_id": "abc123", "target": "drill"}

    planned = client.post(
        "/api/v1/backup/restic/restore-plan", json=payload, headers=developer
    )
    assert planned.status_code == 200, planned.text
    assert planned.json()["target"].startswith(str(tmp_path / "restore"))
    assert planned.json()["detail"] == "would restore 3 files"

    outside = client.post(
        "/api/v1/backup/restic/restore-plan",
        json={**payload, "target": "/tmp/outside-forgeops"},
        headers=developer,
    )
    assert outside.status_code == 422

    assert (
        client.post("/api/v1/backup/restic/restore", json=payload, headers=developer).status_code
        == 403
    )
    unconfirmed = client.post(
        "/api/v1/backup/restic/restore", json=payload, headers=admin
    )
    assert unconfirmed.status_code == 422

    restored = client.post(
        "/api/v1/backup/restic/restore",
        json={**payload, "confirm": True},
        headers=admin,
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["detail"] == "restored 3 files"

    runs = client.get("/api/v1/backup/restic/runs", headers=admin).json()
    assert [run["kind"] for run in runs] == ["restore", "restore_plan"]
    audit = client.get("/api/v1/audit?action=backup.restic.restore", headers=admin)
    assert audit.json()[0]["actor"] == "admin"
