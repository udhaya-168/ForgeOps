"""Project domain helpers: identity slugs and honest configuration health."""

from __future__ import annotations

import re
from typing import Any

_SLUG_SEPARATOR = re.compile(r"[^a-z0-9]+")


def slugify(name: str, *, max_length: int = 64) -> str:
    """Return a stable URL-safe identity from a project name."""

    slug = _SLUG_SEPARATOR.sub("-", name.strip().lower()).strip("-")
    return slug[:max_length].strip("-") or "project"


def project_health(row: Any) -> str:
    """Describe configuration health, not unmeasured runtime health.

    ``configured`` means the project has a repository association. Runtime
    health probes per project are a later capability and are never implied.
    """

    if row["is_archived"]:
        return "archived"
    if row["repository_url"]:
        return "configured"
    return "unconfigured"
