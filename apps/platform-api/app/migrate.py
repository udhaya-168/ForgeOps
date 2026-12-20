"""Apply pending database migrations.

Usage from ``apps/platform-api``::

    .venv/bin/python -m app.migrate

The API also runs pending migrations automatically during startup.
"""

from __future__ import annotations

from .config import get_settings
from .db import Database


def main() -> None:
    settings = get_settings()
    database = Database(settings)
    applied = database.migrate()
    if applied:
        print(f"Applied {len(applied)} migration(s): {', '.join(applied)}")
    else:
        print(f"No pending migrations ({database.dialect}).")


if __name__ == "__main__":
    main()
