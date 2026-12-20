from __future__ import annotations

from app.routers import backup as backup_router

VIEWER_PASSWORD = "test-viewer-password"

MANIFEST = """backup: 20261219T215424
host: hidden-host-marker
user: hidden-user-marker
git_head: 8dcbde9271cd4621a12e8fef26ccaed5337ea210
git_branch: main
quiesce: true
contents:
  postgres-forgeops.sql.gz  - logical pg_dump
  gitea-data.tar.gz         - gitea data
"""


def _write_run(root, run_id, *, manifest=MANIFEST, checksums=True, files=None):
    run_dir = root / run_id
    run_dir.mkdir(parents=True)
    if manifest is not None:
        (run_dir / "manifest.txt").write_text(manifest, encoding="utf-8")
    if checksums:
        (run_dir / "SHA256SUMS").write_text("checksums", encoding="utf-8")
    for name, content in (files or {}).items():
        (run_dir / name).write_text(content, encoding="utf-8")
    return run_dir


def test_backup_runs_requires_auth(client):
    assert client.get("/api/v1/backup/runs").status_code == 401


def test_backup_runs_missing_root_returns_unavailable(
    client, admin_token, auth_headers, settings, tmp_path
):
    settings.backup_root = tmp_path / "missing"

    response = client.get("/api/v1/backup/runs", headers=auth_headers(admin_token))

    assert response.status_code == 200
    assert response.json() == {"available": False, "total": 0, "runs": []}


def test_backup_runs_lists_metadata_newest_first(
    client, make_user, login, auth_headers, settings, tmp_path
):
    make_user("viewer")
    token = login("viewer", VIEWER_PASSWORD).json()["access_token"]
    root = tmp_path / "backups"
    root.mkdir()
    settings.backup_root = root

    newest = _write_run(
        root,
        "20261219T215424",
        files={
            "postgres-forgeops.sql.gz": "12345",
            "gitea-data.tar.gz": "abc",
        },
    )
    _write_run(
        root,
        "20261218T100000",
        manifest=MANIFEST.replace("quiesce: true", "quiesce: false"),
        checksums=False,
        files={"postgres-forgeops.sql.gz": "dump"},
    )
    (root / ".gitkeep").write_text("", encoding="utf-8")
    (root / "backup.log").write_text("not a run", encoding="utf-8")
    (root / "notes").mkdir()
    (root / "20269999T999999").mkdir()
    (root / "not-a-timestamp").mkdir()
    (root / "20261217T010101").symlink_to(newest, target_is_directory=True)

    response = client.get("/api/v1/backup/runs", headers=auth_headers(token))

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is True
    assert body["total"] == 2
    runs = body["runs"]
    assert [run["id"] for run in runs] == ["20261219T215424", "20261218T100000"]

    first = runs[0]
    assert first["created_at"] == "2026-12-19T21:54:24"
    assert first["status"] == "complete"
    assert first["manifest_present"] is True
    assert first["checksums_present"] is True
    assert first["quiesce"] is True
    assert first["git_branch"] == "main"
    assert first["git_commit"] == "8dcbde9271cd"
    assert first["files"] == [
        "SHA256SUMS",
        "gitea-data.tar.gz",
        "manifest.txt",
        "postgres-forgeops.sql.gz",
    ]
    assert first["file_count"] == 4
    assert first["size_bytes"] == sum(
        (newest / name).stat().st_size for name in first["files"]
    )

    second = runs[1]
    assert second["status"] == "partial"
    assert second["checksums_present"] is False
    assert second["quiesce"] is False
    assert second["file_count"] == 2
    assert "hidden-host-marker" not in response.text
    assert "hidden-user-marker" not in response.text


def test_backup_runs_limit_and_validation(
    client, admin_token, auth_headers, settings, tmp_path
):
    root = tmp_path / "backups"
    root.mkdir()
    settings.backup_root = root
    _write_run(root, "20261219T215424")
    _write_run(root, "20261218T100000")
    headers = auth_headers(admin_token)

    limited = client.get("/api/v1/backup/runs?limit=1", headers=headers).json()
    assert limited["total"] == 2
    assert [run["id"] for run in limited["runs"]] == ["20261219T215424"]

    assert client.get("/api/v1/backup/runs?limit=0", headers=headers).status_code == 422
    assert client.get("/api/v1/backup/runs?limit=201", headers=headers).status_code == 422


def test_backup_run_without_manifest_is_partial(
    client, admin_token, auth_headers, settings, tmp_path
):
    root = tmp_path / "backups"
    root.mkdir()
    settings.backup_root = root
    _write_run(root, "20261219T215424", manifest=None, checksums=True)

    response = client.get("/api/v1/backup/runs", headers=auth_headers(admin_token))

    assert response.status_code == 200
    run = response.json()["runs"][0]
    assert run["status"] == "partial"
    assert run["manifest_present"] is False
    assert run["checksums_present"] is True
    assert run["quiesce"] is None
    assert run["git_branch"] is None
    assert run["git_commit"] is None


def test_backup_run_ignores_symlinked_manifest_and_files(
    client, admin_token, auth_headers, settings, tmp_path
):
    root = tmp_path / "backups"
    root.mkdir()
    settings.backup_root = root
    run_dir = _write_run(root, "20261219T215424", manifest=None, checksums=False)
    target = tmp_path / "outside.txt"
    target.write_text("outside", encoding="utf-8")
    (run_dir / "manifest.txt").symlink_to(target)
    (run_dir / "linked.bin").symlink_to(target)

    response = client.get("/api/v1/backup/runs", headers=auth_headers(admin_token))

    assert response.status_code == 200
    run = response.json()["runs"][0]
    assert run["manifest_present"] is False
    assert run["status"] == "partial"
    assert "linked.bin" not in run["files"]


def test_backup_root_not_a_directory_returns_503(
    client, admin_token, auth_headers, settings, tmp_path
):
    root = tmp_path / "backups"
    root.write_text("not a directory", encoding="utf-8")
    settings.backup_root = root

    response = client.get("/api/v1/backup/runs", headers=auth_headers(admin_token))

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Backup data unavailable: NotADirectoryError"
    }


def test_backup_manifest_parser_ignores_contents_and_missing_file(tmp_path):
    path = tmp_path / "manifest.txt"
    path.write_text(MANIFEST, encoding="utf-8")

    parsed = backup_router._parse_manifest(path)

    assert parsed["git_branch"] == "main"
    assert parsed["quiesce"] == "true"
    assert "contents" not in parsed
    assert backup_router._parse_manifest(tmp_path / "missing.txt") == {}
