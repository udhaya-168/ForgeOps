"""SQLite persistence for local users and the audit trail."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import Settings
from .security import hash_password

ROLES = ("admin", "developer", "viewer")

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'developer', 'viewer')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    last_login_at TEXT
);

CREATE TABLE IF NOT EXISTS audit_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    actor TEXT NOT NULL,
    action TEXT NOT NULL,
    target TEXT,
    outcome TEXT NOT NULL CHECK (outcome IN ('success', 'failure')),
    detail TEXT,
    client_ip TEXT
);

CREATE INDEX IF NOT EXISTS idx_audit_created_at ON audit_events (created_at DESC);
CREATE INDEX IF NOT EXISTS idx_audit_action ON audit_events (action);
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path: Path) -> sqlite3.Connection:
    """Open a request-scoped connection.

    ``check_same_thread=False`` is safe here because a connection is never
    shared between concurrent requests; FastAPI may simply move a sync
    dependency and an endpoint between worker threads.
    """

    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, check_same_thread=False)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA journal_mode=WAL")
    connection.execute("PRAGMA foreign_keys=ON")
    return connection


def init_db(connection: sqlite3.Connection) -> None:
    connection.executescript(SCHEMA)
    connection.commit()


def create_user(
    connection: sqlite3.Connection,
    username: str,
    password: str,
    role: str = "viewer",
    *,
    iterations: int = 600_000,
) -> int:
    if role not in ROLES:
        raise ValueError(f"role must be one of {ROLES}")

    cursor = connection.execute(
        "INSERT INTO users (username, password_hash, role, is_active, created_at) VALUES (?, ?, ?, 1, ?)",
        (username, hash_password(password, iterations), role, utc_now()),
    )
    connection.commit()
    return int(cursor.lastrowid)


def seed_admin(connection: sqlite3.Connection, settings: Settings) -> bool:
    """Create the initial administrator when a password is configured."""

    if not settings.admin_password:
        return False

    existing = connection.execute(
        "SELECT id FROM users WHERE username = ?", (settings.admin_username,)
    ).fetchone()
    if existing is not None:
        return False

    create_user(
        connection,
        settings.admin_username,
        settings.admin_password,
        "admin",
        iterations=settings.password_iterations,
    )
    return True


def count_users(connection: sqlite3.Connection) -> int:
    row = connection.execute("SELECT COUNT(*) AS total FROM users").fetchone()
    return int(row["total"])


def record_audit(
    connection: sqlite3.Connection,
    *,
    actor: str,
    action: str,
    outcome: str,
    target: str | None = None,
    detail: str | None = None,
    client_ip: str | None = None,
) -> None:
    connection.execute(
        """
        INSERT INTO audit_events (created_at, actor, action, target, outcome, detail, client_ip)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (utc_now(), actor, action, target, outcome, detail, client_ip),
    )
    connection.commit()
