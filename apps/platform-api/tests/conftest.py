from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import connect, create_user
from app.main import create_app

ADMIN_PASSWORD = "test-admin-password"
VIEWER_PASSWORD = "test-viewer-password"


@pytest.fixture
def settings(tmp_path):
    return Settings(
        environment="test",
        database_path=tmp_path / "platform.db",
        jwt_secret="test-secret-" + "a" * 48,
        admin_username="admin",
        admin_password=ADMIN_PASSWORD,
        password_iterations=100_000,
        login_max_failures=5,
        login_window_seconds=60,
        request_timeout_seconds=1.0,
    )


@pytest.fixture
def app(settings):
    return create_app(settings)


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_user(app):
    def _make(username: str, password: str = VIEWER_PASSWORD, role: str = "viewer", active: bool = True) -> int:
        connection = connect(app.state.settings.database_path)
        try:
            user_id = create_user(
                connection,
                username,
                password,
                role,
                iterations=app.state.settings.password_iterations,
            )
            if not active:
                connection.execute("UPDATE users SET is_active = 0 WHERE id = ?", (user_id,))
                connection.commit()
        finally:
            connection.close()
        return user_id

    return _make


@pytest.fixture
def login(client):
    def _login(username: str = "admin", password: str = ADMIN_PASSWORD):
        return client.post(
            "/api/v1/auth/login",
            json={"username": username, "password": password},
        )

    return _login


@pytest.fixture
def admin_token(login):
    response = login()
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


@pytest.fixture
def auth_headers():
    def _headers(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}"}

    return _headers
