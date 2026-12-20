"""Release, deployment, and rollback history from local files (read-only)."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status

from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/releases", tags=["releases"])

LINE_PATTERN = re.compile(
    r"^(?P<timestamp>\S+)\s+(?P<kind>DEPLOY|ROLLBACK)\s+"
    r"(?P<outcome>OK|FAILED)\s+(?P<detail>.+?)\s*$"
)
PORT_PATTERN = re.compile(
    r"\b(?P<key>serving_port|previous_port|candidate_port|retired_port|verify_port)="
    r"(?P<port>\d+)\b"
)
UPSTREAM_PATTERN = re.compile(
    r"upstream\s+(?P<name>api_green|api_blue)\s*\{(?P<body>[^}]*)\}", re.DOTALL
)
ADDRESS_PATTERN = re.compile(r"127\.0\.0\.1:(?P<port>\d+)")
PORT_KEYS = (
    "serving_port",
    "previous_port",
    "candidate_port",
    "retired_port",
    "verify_port",
)


def parse_release_events(text: str) -> list[dict]:
    """Parse release log lines, skipping malformed entries, newest first."""

    events: list[dict] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        match = LINE_PATTERN.match(line)
        if not match:
            continue

        timestamp = match.group("timestamp")
        try:
            datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
        except ValueError:
            continue

        kind = match.group("kind").lower()
        outcome = "success" if match.group("outcome") == "OK" else "failed"
        detail_text = (match.group("detail") or "").strip()

        ports: dict[str, int | None] = {key: None for key in PORT_KEYS}
        for port_match in PORT_PATTERN.finditer(detail_text):
            ports[port_match.group("key")] = int(port_match.group("port"))

        remaining = PORT_PATTERN.sub("", detail_text)
        tokens = remaining.split()
        image = None
        if kind == "deploy" and tokens and "=" not in tokens[0]:
            image = tokens.pop(0)
        detail = " ".join(tokens).strip() or None

        events.append(
            {
                "timestamp": timestamp,
                "kind": kind,
                "outcome": outcome,
                "image": image,
                **ports,
                "detail": detail,
            }
        )
    events.reverse()
    return events


def parse_nginx_upstreams(text: str) -> dict:
    """Read the blue-green upstream ports from the Nginx configuration."""

    ports: dict[str, int | None] = {"api_green": None, "api_blue": None}
    for match in UPSTREAM_PATTERN.finditer(text):
        port_match = ADDRESS_PATTERN.search(match.group("body"))
        if port_match:
            ports[match.group("name")] = int(port_match.group("port"))

    green = ports["api_green"]
    blue = ports["api_blue"]
    if green is None or blue is None:
        return {
            "available": False,
            "serving_upstream": None,
            "serving_port": None,
            "standby_upstream": None,
            "standby_port": None,
        }
    return {
        "available": True,
        "serving_upstream": "api_green",
        "serving_port": green,
        "standby_upstream": "api_blue",
        "standby_port": blue,
    }


def _read_optional_text(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Release data unavailable: {exc.__class__.__name__}",
        ) from exc


@router.get("")
async def release_history(
    limit: int = Query(default=100, ge=1, le=500),
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    log_text = _read_optional_text(settings.release_log_path)
    nginx_text = _read_optional_text(settings.nginx_config_path)

    all_events = parse_release_events(log_text) if log_text is not None else []
    if nginx_text is not None:
        current = parse_nginx_upstreams(nginx_text)
    else:
        current = {
            "available": False,
            "serving_upstream": None,
            "serving_port": None,
            "standby_upstream": None,
            "standby_port": None,
        }

    return {
        "current": current,
        "log_available": log_text is not None,
        "total": len(all_events),
        "events": all_events[:limit],
    }
