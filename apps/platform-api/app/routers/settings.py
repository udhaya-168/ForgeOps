"""Non-secret runtime settings for the portal Settings page."""

from __future__ import annotations

from urllib.parse import urlsplit, urlunsplit

from fastapi import APIRouter, Depends, Request

from .. import __version__
from ..config import Settings
from ..deps import UserPrincipal, get_settings, require_role

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


def _safe_endpoint(value: str) -> str:
    """Strip userinfo, query and fragment so credentials never reach the browser."""

    try:
        parsed = urlsplit(value)
        if not parsed.scheme or not parsed.netloc:
            return value
        hostname = parsed.hostname
        if not hostname:
            return ""
        if ":" in hostname and not hostname.startswith("["):
            hostname = f"[{hostname}]"
        port = parsed.port
    except ValueError:
        return ""
    netloc = f"{hostname}:{port}" if port else hostname
    return urlunsplit((parsed.scheme, netloc, parsed.path, "", ""))


@router.get("")
async def runtime_settings(
    request: Request,
    _user: UserPrincipal = Depends(require_role("viewer")),
    settings: Settings = Depends(get_settings),
) -> dict:
    database = request.app.state.database
    return {
        "app_name": settings.app_name,
        "version": __version__,
        "environment": settings.environment,
        "database_dialect": database.dialect,
        "token_ttl_minutes": settings.token_ttl_minutes,
        "request_timeout_seconds": settings.request_timeout_seconds,
        "integrations": [
            {"name": "Gitea", "endpoint": _safe_endpoint(settings.gitea_url)},
            {"name": "Jenkins", "endpoint": _safe_endpoint(settings.jenkins_url)},
            {"name": "Prometheus", "endpoint": _safe_endpoint(settings.prometheus_url)},
            {"name": "Loki", "endpoint": _safe_endpoint(settings.loki_url)},
            {"name": "Alertmanager", "endpoint": _safe_endpoint(settings.alertmanager_url)},
            {"name": "Podman socket", "endpoint": str(settings.podman_socket)},
        ],
    }
