"""Restic backup, integrity check and restore operations.

Restic is an external binary. When it is absent or the repository is not
configured the API says so explicitly; no backup or restore is ever reported
as having run. Commands use argv lists with ``shell=False``, and the repository
password is passed by file path only.
"""

from __future__ import annotations

import json
from pathlib import Path

from .supply_chain import ToolFailed, ToolUnavailable, run_tool

def _env(repository: str, password_file: Path | None) -> dict[str, str]:
    env = {"RESTIC_REPOSITORY": repository}
    if password_file is not None:
        env["RESTIC_PASSWORD_FILE"] = str(password_file)
    return env


def _base_args(
    restic_path: str, repository: str, password_file: Path | None
) -> list[str]:
    return [restic_path]


def list_snapshots(
    *,
    restic_path: str,
    repository: str,
    password_file: Path | None,
    limit: int = 10,
    timeout: float = 60.0,
) -> list[dict]:
    result = run_tool(
        [
            *_base_args(restic_path, repository, password_file),
            "snapshots",
            "--json",
            "--latest",
            str(limit),
        ],
        timeout=timeout,
        env=_env(repository, password_file),
    )
    try:
        snapshots = json.loads(result.stdout or "[]")
    except ValueError:
        raise ToolFailed("restic returned invalid JSON") from None
    if not isinstance(snapshots, list):
        raise ToolFailed("restic returned an unexpected snapshot list")
    return [
        {
            "id": snapshot.get("id"),
            "short_id": snapshot.get("short_id"),
            "time": snapshot.get("time"),
            "paths": snapshot.get("paths") or [],
            "hostname": snapshot.get("hostname"),
            "tags": snapshot.get("tags") or [],
        }
        for snapshot in snapshots
        if isinstance(snapshot, dict)
    ]


def backup(
    *,
    restic_path: str,
    repository: str,
    password_file: Path | None,
    paths: list[str],
    timeout: float = 600.0,
) -> str:
    result = run_tool(
        [
            *_base_args(restic_path, repository, password_file),
            "backup",
            *paths,
        ],
        timeout=timeout,
        env=_env(repository, password_file),
    )
    return (result.stdout.strip().splitlines() or ["backup completed"])[-1][:200]


def check(
    *,
    restic_path: str,
    repository: str,
    password_file: Path | None,
    timeout: float = 600.0,
) -> str:
    result = run_tool(
        [*_base_args(restic_path, repository, password_file), "check"],
        timeout=timeout,
        env=_env(repository, password_file),
    )
    return (result.stdout.strip().splitlines() or ["repository check passed"])[-1][:200]


def restore(
    *,
    restic_path: str,
    repository: str,
    password_file: Path | None,
    snapshot_id: str,
    target: Path,
    dry_run: bool,
    timeout: float = 600.0,
) -> str:
    argv = [
        *_base_args(restic_path, repository, password_file),
        "restore",
        snapshot_id,
        "--target",
        str(target),
    ]
    if dry_run:
        argv.append("--dry-run")
    result = run_tool(argv, timeout=timeout, env=_env(repository, password_file))
    lines = result.stdout.strip().splitlines()
    return (lines[-1] if lines else ("restore planned" if dry_run else "restore completed"))[:200]
