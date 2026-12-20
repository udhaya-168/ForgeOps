"""Database access, dialect handling and versioned schema migrations.

The platform API uses PostgreSQL when ``FORGEOPS_DATABASE_URL`` is set and
falls back to a local SQLite file (``FORGEOPS_DATABASE_PATH``) for development
and tests. Application code talks to a small ``Connection`` wrapper that maps
``?`` placeholders to the active driver, so repositories stay dialect-neutral.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence

from .config import BASE_DIR, Settings

logger = logging.getLogger("forgeops.platform_api.db")

SUPPORTED_POSTGRES_SCHEMES = ("postgresql://", "postgres://")
DEFAULT_MIGRATIONS_DIR = BASE_DIR / "migrations"

MIGRATIONS_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL
)
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class Connection:
    """Thin compatibility layer over sqlite3 and psycopg connections."""

    def __init__(self, raw: Any, dialect: str) -> None:
        self._raw = raw
        self.dialect = dialect

    def execute(self, sql: str, params: Sequence[Any] = ()) -> Any:
        if self.dialect == "postgres":
            cursor = self._raw.cursor()
            translated = sql.replace("?", "%s")
            if params:
                cursor.execute(translated, params)
            else:
                cursor.execute(translated)
            return cursor
        return self._raw.execute(sql, params)

    def apply_script(self, script: str) -> None:
        if self.dialect == "postgres":
            with self._raw.cursor() as cursor:
                cursor.execute(script)
        else:
            self._raw.executescript(script)

    def commit(self) -> None:
        self._raw.commit()

    def rollback(self) -> None:
        self._raw.rollback()

    def close(self) -> None:
        self._raw.close()

    def __enter__(self) -> "Connection":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()


class Database:
    """Resolve the configured database target and open connections."""

    def __init__(self, settings: Settings, *, migrations_dir: Path | None = None) -> None:
        self._settings = settings
        self.migrations_dir = migrations_dir or DEFAULT_MIGRATIONS_DIR
        url = settings.database_url.strip()
        if url:
            if not url.startswith(SUPPORTED_POSTGRES_SCHEMES):
                raise RuntimeError(
                    "FORGEOPS_DATABASE_URL must start with postgresql:// or postgres://"
                )
            self.dialect = "postgres"
            self._dsn = url
            self._path: Path | None = None
        else:
            self.dialect = "sqlite"
            self._dsn = str(settings.database_path)
            self._path = settings.database_path

    @property
    def target(self) -> str:
        """Safe description of the target for logs and readiness responses."""

        if self.dialect == "postgres":
            return "postgres"
        return str(self._path)

    def connect(self) -> Connection:
        if self.dialect == "postgres":
            import psycopg
            from psycopg.rows import dict_row

            raw = psycopg.connect(
                self._dsn,
                row_factory=dict_row,
                connect_timeout=self._settings.database_connect_timeout_seconds,
                application_name="forgeops-platform-api",
            )
            return Connection(raw, self.dialect)

        assert self._path is not None
        self._path.parent.mkdir(parents=True, exist_ok=True)
        raw = sqlite3.connect(self._path, check_same_thread=False)
        raw.row_factory = sqlite3.Row
        raw.execute("PRAGMA journal_mode=WAL")
        raw.execute("PRAGMA foreign_keys=ON")
        return Connection(raw, self.dialect)

    def migrate(self) -> list[str]:
        """Apply pending SQL migrations for the active dialect."""

        return apply_migrations(self)

    def ping(self) -> bool:
        connection = self.connect()
        try:
            connection.execute("SELECT 1").fetchone()
            return True
        finally:
            connection.close()


def migration_files(migrations_dir: Path, dialect: str) -> list[Path]:
    directory = migrations_dir / dialect
    if not directory.is_dir():
        raise RuntimeError(f"Missing migration directory: {directory}")
    return sorted(directory.glob("*.sql"))


def apply_migrations(database: Database) -> list[str]:
    """Apply pending migration files in sorted order and record them."""

    files = migration_files(database.migrations_dir, database.dialect)
    connection = database.connect()
    applied_now: list[str] = []
    try:
        connection.execute(MIGRATIONS_TABLE_SQL)
        connection.commit()
        applied = {
            row["version"]
            for row in connection.execute(
                "SELECT version FROM schema_migrations"
            ).fetchall()
        }
        for path in files:
            version = path.stem
            if version in applied:
                continue
            script = path.read_text(encoding="utf-8")
            connection.apply_script(script)
            connection.execute(
                "INSERT INTO schema_migrations (version, applied_at) VALUES (?, ?)",
                (version, utc_now()),
            )
            connection.commit()
            applied_now.append(version)
            logger.info("Applied database migration %s (%s)", version, database.dialect)
        return applied_now
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
