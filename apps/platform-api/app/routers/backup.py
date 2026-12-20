"""Read-only backup run inventory from local backup directories."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/backup", tags=["backup"])

RUN_ID_PATTERN = re.compile(r"^\d{8}T\d{6}$")


def _unavailable(exc: OSError) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail=f"Backup data unavailable: {exc.__class__.__name__}",
    )


def _parse_manifest(path: Path) -> dict[str, str]:
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return {}
    except OSError as exc:
        raise _unavailable(exc) from exc

    values: dict[str, str] = {}
    in_contents = False
    for raw_line in text.splitlines():
        if raw_line.strip() == "contents:":
            in_contents = True
            continue
        if in_contents:
            continue
        if ":" in raw_line:
            key, _, value = raw_line.partition(":")
            values[key.strip()] = value.strip()
    return values


def _regular_file(path: Path) -> bool:
    try:
        return path.is_file() and not path.is_symlink()
    except OSError as exc:
        raise _unavailable(exc) from exc


def _inspect_run(run_id: str, directory: Path) -> dict:
    manifest_path = directory / "manifest.txt"
    manifest_present = _regular_file(manifest_path)
    manifest = _parse_manifest(manifest_path) if manifest_present else {}
    checksums_present = _regular_file(directory / "SHA256SUMS")

    try:
        entries = sorted(directory.iterdir(), key=lambda item: item.name)
    except OSError as exc:
        raise _unavailable(exc) from exc

    files: list[str] = []
    size_bytes = 0
    for entry in entries:
        try:
            if entry.is_file() and not entry.is_symlink():
                files.append(entry.name)
                size_bytes += entry.stat().st_size
        except OSError as exc:
            raise _unavailable(exc) from exc

    quiesce_raw = manifest.get("quiesce")
    quiesce = (
        True
        if quiesce_raw == "true"
        else False
        if quiesce_raw == "false"
        else None
    )
    git_head = manifest.get("git_head")
    created = datetime.strptime(run_id, "%Y%m%dT%H%M%S").isoformat(timespec="seconds")

    return {
        "id": run_id,
        "created_at": created,
        "status": "complete" if manifest_present and checksums_present else "partial",
        "manifest_present": manifest_present,
        "checksums_present": checksums_present,
        "quiesce": quiesce,
        "git_branch": manifest.get("git_branch") or None,
        "git_commit": git_head[:12] if git_head else None,
        "file_count": len(files),
        "size_bytes": size_bytes,
        "files": files,
    }


@router.get("/runs")
async def list_backup_runs(
    limit: int = Query(default=50, ge=1, le=200),
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    root = settings.backup_root
    try:
        if not root.exists():
            return {"available": False, "total": 0, "runs": []}
        if not root.is_dir():
            raise _unavailable(NotADirectoryError(str(root)))
        entries = list(root.iterdir())
    except HTTPException:
        raise
    except OSError as exc:
        raise _unavailable(exc) from exc

    candidates: list[tuple[str, Path]] = []
    for entry in entries:
        if entry.is_symlink() or not entry.is_dir():
            continue
        if not RUN_ID_PATTERN.match(entry.name):
            continue
        try:
            datetime.strptime(entry.name, "%Y%m%dT%H%M%S")
        except ValueError:
            continue
        candidates.append((entry.name, entry))

    candidates.sort(key=lambda item: item[0], reverse=True)
    total = len(candidates)
    runs = [_inspect_run(run_id, directory) for run_id, directory in candidates[:limit]]
    return {"available": True, "total": total, "runs": runs}
