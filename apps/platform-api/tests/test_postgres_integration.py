from __future__ import annotations

import os
from urllib.parse import urlparse

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import Database
from app.main import create_app
from app.repositories import UserRepository

POSTGRES_URL = os.environ.get("FORGEOPS_TEST_DATABASE_URL", "")
DATABASE_NAME = urlparse(POSTGRES_URL).path.lstrip("/") if POSTGRES_URL else ""
pytestmark = pytest.mark.skipif(
    not POSTGRES_URL or "test" not in DATABASE_NAME,
    reason=(
        "set FORGEOPS_TEST_DATABASE_URL to a disposable PostgreSQL database "
        "whose name contains 'test'"
    ),
)

ADMIN_PASSWORD = "test-admin-password"


@pytest.fixture
def pg_settings():
    return Settings(
        _env_file=None,
        environment="test",
        database_url=POSTGRES_URL,
        jwt_secret="test-secret-" + "a" * 48,
        admin_username="admin",
        admin_password=ADMIN_PASSWORD,
        password_iterations=100_000,
        login_max_failures=5,
        login_window_seconds=60,
        request_timeout_seconds=1.0,
    )


def test_postgres_migrations_and_api_flow(pg_settings):
    database = Database(pg_settings)
    first_run = database.migrate()
    assert first_run == ["001_initial_schema"] or first_run == []

    # Reset only the explicitly designated disposable test database.
    connection = database.connect()
    try:
        connection.execute("TRUNCATE audit_events, users RESTART IDENTITY CASCADE")
        connection.commit()
    finally:
        connection.close()

    app = create_app(pg_settings)
    with TestClient(app) as client:
        ready = client.get("/readyz")
        assert ready.status_code == 200
        assert ready.json() == {"status": "ready", "database": "postgres"}

        login = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": ADMIN_PASSWORD},
        )
        assert login.status_code == 200, login.text
        token = login.json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        users = client.get("/api/v1/users", headers=headers)
        assert users.status_code == 200
        assert [user["username"] for user in users.json()] == ["admin"]

        audit = client.get("/api/v1/audit", headers=headers)
        assert audit.status_code == 200
        assert audit.json()[0]["action"] == "auth.login"
        assert audit.json()[0]["outcome"] == "success"

        connection = app.state.database.connect()
        try:
            UserRepository(connection).create(
                "viewer",
                "viewer-password-123",
                "viewer",
                iterations=100_000,
            )
        finally:
            connection.close()

        viewer_login = client.post(
            "/api/v1/auth/login",
            json={"username": "viewer", "password": "viewer-password-123"},
        )
        assert viewer_login.status_code == 200, viewer_login.text
        assert viewer_login.json()["user"]["role"] == "viewer"

    assert database.migrate() == []
