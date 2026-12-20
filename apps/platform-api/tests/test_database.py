from __future__ import annotations

import sqlite3

import pytest

from app.config import Settings
from app.db import DEFAULT_MIGRATIONS_DIR, Database, migration_files
from app.repositories import AuditRepository, UserRepository
from app.security import verify_password

VALID_SECRET = "s" * 48
VALID_PASSWORD = "strong-test-password"


def make_settings(tmp_path, **overrides) -> Settings:
    values = {
        "environment": "test",
        "database_path": tmp_path / "platform.db",
        "database_url": "",
        "jwt_secret": VALID_SECRET,
        "admin_password": VALID_PASSWORD,
        "password_iterations": 100_000,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_migrations_are_versioned_and_idempotent(tmp_path):
    database = Database(make_settings(tmp_path))
    expected = [
        path.stem for path in migration_files(DEFAULT_MIGRATIONS_DIR, "sqlite")
    ]

    assert database.migrate() == expected
    assert database.migrate() == []

    connection = database.connect()
    try:
        versions = [
            row["version"]
            for row in connection.execute(
                "SELECT version FROM schema_migrations ORDER BY version"
            ).fetchall()
        ]
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
    finally:
        connection.close()

    assert versions == expected
    assert {
        "users",
        "audit_events",
        "ai_provider_config",
        "ai_request_log",
        "projects",
        "schema_migrations",
    } <= tables


def test_migration_sets_match_across_sqlite_and_postgres():
    sqlite_versions = [
        path.stem for path in migration_files(DEFAULT_MIGRATIONS_DIR, "sqlite")
    ]
    postgres_versions = [
        path.stem for path in migration_files(DEFAULT_MIGRATIONS_DIR, "postgres")
    ]

    assert sqlite_versions
    assert sqlite_versions == postgres_versions


def test_migration_upgrades_legacy_sqlite_schema_without_data_loss(tmp_path):
    path = tmp_path / "platform.db"
    legacy = sqlite3.connect(path)
    legacy.executescript(
        """
        CREATE TABLE users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK (role IN ('admin', 'developer', 'viewer')),
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            last_login_at TEXT
        );
        CREATE TABLE audit_events (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL,
            actor TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT,
            outcome TEXT NOT NULL CHECK (outcome IN ('success', 'failure')),
            detail TEXT,
            client_ip TEXT
        );
        INSERT INTO users (username, password_hash, role, created_at)
        VALUES ('legacy-admin', 'hash', 'admin', '2026-01-01T00:00:00+00:00');
        """
    )
    legacy.close()

    database = Database(make_settings(tmp_path))
    expected = [
        path.stem for path in migration_files(DEFAULT_MIGRATIONS_DIR, "sqlite")
    ]
    assert database.migrate() == expected

    connection = database.connect()
    try:
        users = UserRepository(connection).list_all()
        schema_versions = connection.execute(
            "SELECT version FROM schema_migrations"
        ).fetchall()
    finally:
        connection.close()

    assert [user["username"] for user in users] == ["legacy-admin"]
    assert [row["version"] for row in schema_versions] == expected


def test_user_and_audit_repositories(tmp_path):
    database = Database(make_settings(tmp_path))
    database.migrate()
    connection = database.connect()
    try:
        users = UserRepository(connection)
        user_id = users.create(
            "Alice",
            "alice-password-123",
            "developer",
            iterations=100_000,
        )

        # Lookups are case-insensitive, matching the previous SQLite collation.
        assert users.find_by_username("alice")["id"] == user_id
        assert users.find_for_authentication("ALICE")["role"] == "developer"

        with pytest.raises(sqlite3.IntegrityError):
            users.create(
                "alice",
                "another-password-123",
                "viewer",
                iterations=100_000,
            )
        connection.rollback()

        users.update_last_login(user_id)
        users.set_active(user_id, False)
        updated = users.find_by_username("alice")
        assert updated["is_active"] == 0

        assert users.count() == 1
        assert [row["username"] for row in users.list_all()] == ["Alice"]

        audits = AuditRepository(connection)
        audits.record(
            actor="alice",
            action="auth.login",
            outcome="failure",
            detail="invalid credentials",
            client_ip="127.0.0.1",
        )
        audits.record(
            actor="alice",
            action="auth.login",
            outcome="success",
            target="alice",
        )
        events = audits.list_events(limit=10)
        assert [event["outcome"] for event in events] == ["success", "failure"]
        assert len(audits.list_events(action="auth.login")) == 2
        assert audits.list_events(action="auth.logout") == []
    finally:
        connection.close()


def test_user_repository_updates_and_active_admin_count(tmp_path):
    database = Database(make_settings(tmp_path))
    database.migrate()
    connection = database.connect()
    try:
        users = UserRepository(connection)
        first_admin = users.create(
            "admin-one", "admin-one-password", "admin", iterations=100_000
        )
        second_admin = users.create(
            "admin-two", "admin-two-password", "admin", iterations=100_000
        )

        first_row = users.find_by_id(first_admin)
        assert first_row["username"] == "admin-one"
        assert first_row["created_at"]
        assert first_row["last_login_at"] is None
        assert users.find_by_id(999999) is None
        assert users.count_active_admins() == 2
        assert users.count_active_admins(exclude_user_id=second_admin) == 1

        users.update(
            second_admin,
            role="viewer",
            is_active=False,
            password="changed-admin-password",
            iterations=100_000,
        )
        updated = users.find_by_id(second_admin)
        assert updated["role"] == "viewer"
        assert updated["is_active"] == 0
        stored = users.find_for_authentication("admin-two")
        assert verify_password("changed-admin-password", stored["password_hash"])
        assert not verify_password("admin-two-password", stored["password_hash"])
        assert users.count_active_admins() == 1
    finally:
        connection.close()


def test_unsupported_database_url_is_rejected(tmp_path):
    with pytest.raises(RuntimeError, match="FORGEOPS_DATABASE_URL"):
        Database(
            make_settings(tmp_path, database_url="mysql://localhost/forgeops")
        )
