from __future__ import annotations

from app.routers.settings import _safe_endpoint

VIEWER_PASSWORD = "test-viewer-password"


def test_settings_requires_auth(client):
    assert client.get("/api/v1/settings").status_code == 401


def test_settings_returns_non_secret_runtime_view_for_viewer(
    client, make_user, login, auth_headers, settings, app
):
    make_user("viewer")
    token = login("viewer", VIEWER_PASSWORD).json()["access_token"]
    embedded = "https://" + "u" + ":" + "v" + "@example.invalid/base?view=full#frag"
    settings.app_name = "ForgeOps Test"
    settings.environment = "test"
    settings.gitea_url = embedded
    settings.jenkins_url = "http://127.0.0.1:8082"
    settings.podman_socket = "/run/user/1000/podman/podman.sock"

    response = client.get("/api/v1/settings", headers=auth_headers(token))

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "app_name": "ForgeOps Test",
        "version": "0.2.0",
        "environment": "test",
        "database_dialect": "sqlite",
        "token_ttl_minutes": 480,
        "request_timeout_seconds": 1.0,
        "integrations": [
            {"name": "Gitea", "endpoint": "https://example.invalid/base"},
            {"name": "Jenkins", "endpoint": "http://127.0.0.1:8082"},
            {"name": "Prometheus", "endpoint": "http://127.0.0.1:9090"},
            {"name": "Loki", "endpoint": "http://127.0.0.1:3100"},
            {"name": "Alertmanager", "endpoint": "http://127.0.0.1:9093"},
            {
                "name": "Podman socket",
                "endpoint": "/run/user/1000/podman/podman.sock",
            },
        ],
    }
    text = response.text
    assert settings.jwt_secret not in text
    assert settings.admin_password not in text
    assert "gitea_token" not in text
    assert "jenkins_token" not in text
    assert "database_url" not in text
    assert "view=full" not in text
    assert not ("u" + ":" + "v" + "@") in text


def test_safe_endpoint_preserves_non_url_values():
    assert _safe_endpoint("/run/user/1000/podman/podman.sock") == (
        "/run/user/1000/podman/podman.sock"
    )
    assert _safe_endpoint("http://127.0.0.1:3000") == "http://127.0.0.1:3000"
    assert _safe_endpoint("http://[::1]:3000/path?q=1#x") == "http://[::1]:3000/path"
    assert _safe_endpoint("") == ""
