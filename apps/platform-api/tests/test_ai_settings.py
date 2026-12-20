from __future__ import annotations

import logging

import httpx
import pytest

from app.secrets import SecretCipher

API_KEY = "sk-test-" + "x" * 40

CONFIG = {
    "provider": "openai-compatible",
    "endpoint": "http://127.0.0.1:9999/v1",
    "model": "test-model",
    "api_key": API_KEY,
    "enabled": False,
    "timeout_seconds": 30,
}


def save(client, headers, **overrides):
    return client.put(
        "/api/v1/settings/ai", json={**CONFIG, **overrides}, headers=headers
    )


def chat_handler(request: httpx.Request) -> httpx.Response:
    assert request.url.path == "/v1/chat/completions"
    assert request.headers["authorization"] == f"Bearer {API_KEY}"
    return httpx.Response(
        200,
        json={
            "model": "test-model",
            "choices": [{"message": {"content": "pong"}}],
            "usage": {"prompt_tokens": 9, "completion_tokens": 1},
        },
    )


def test_ai_settings_requires_authentication(client):
    assert client.get("/api/v1/settings/ai").status_code == 401
    assert client.get("/api/v1/settings/ai/history").status_code == 401
    assert client.put("/api/v1/settings/ai", json=CONFIG).status_code == 401
    assert client.post("/api/v1/settings/ai/test").status_code == 401


def test_ai_settings_are_admin_only(client, make_user, login, auth_headers):
    for username, role in (("dev-user", "developer"), ("view-user", "viewer")):
        make_user(username, role=role)
        token = login(username, "test-viewer-password").json()["access_token"]
        headers = auth_headers(token)
        assert client.get("/api/v1/settings/ai", headers=headers).status_code == 403
        assert (
            client.get("/api/v1/settings/ai/history", headers=headers).status_code
            == 403
        )
        assert save(client, headers).status_code == 403
        assert (
            client.post("/api/v1/settings/ai/test", headers=headers).status_code
            == 403
        )


def test_ai_config_defaults_when_unconfigured(client, admin_token, auth_headers):
    response = client.get("/api/v1/settings/ai", headers=auth_headers(admin_token))

    assert response.status_code == 200
    assert response.json() == {
        "provider": "openai-compatible",
        "endpoint": "",
        "model": "",
        "enabled": False,
        "timeout_seconds": 30,
        "api_key_set": False,
        "api_key_masked": None,
        "updated_at": None,
        "updated_by": None,
    }


def test_saved_key_is_masked_and_encrypted_at_rest(
    client, admin_token, auth_headers, app, settings, caplog
):
    caplog.set_level(logging.DEBUG)
    headers = auth_headers(admin_token)

    response = save(client, headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["api_key_set"] is True
    assert body["api_key_masked"] == "••••" + API_KEY[-4:]
    assert body["updated_by"] == "admin"
    assert API_KEY not in response.text

    connection = app.state.database.connect()
    try:
        row = connection.execute(
            "SELECT api_key_ciphertext, api_key_hint FROM ai_provider_config WHERE id = 1"
        ).fetchone()
    finally:
        connection.close()

    assert row["api_key_ciphertext"] != API_KEY
    assert API_KEY not in row["api_key_ciphertext"]
    assert row["api_key_hint"] == API_KEY[-4:]
    assert (
        SecretCipher(settings.jwt_secret).decrypt(row["api_key_ciphertext"])
        == API_KEY
    )

    listed = client.get("/api/v1/settings/ai", headers=headers)
    assert API_KEY not in listed.text
    assert API_KEY not in caplog.text


def test_key_is_kept_when_omitted_and_cleared_when_empty(
    client, admin_token, auth_headers
):
    headers = auth_headers(admin_token)
    save(client, headers)

    body = {k: v for k, v in CONFIG.items() if k != "api_key"}
    kept = client.put("/api/v1/settings/ai", json=body, headers=headers)
    assert kept.status_code == 200
    assert kept.json()["api_key_set"] is True

    cleared = save(client, headers, api_key="")
    assert cleared.status_code == 200
    assert cleared.json()["api_key_set"] is False
    assert cleared.json()["api_key_masked"] is None


def test_enabling_requires_a_stored_key(client, admin_token, auth_headers):
    response = save(client, auth_headers(admin_token), api_key="", enabled=True)

    assert response.status_code == 422
    assert "API key is required" in response.json()["detail"]


def test_invalid_ai_configuration_is_rejected(client, admin_token, auth_headers):
    headers = auth_headers(admin_token)

    assert save(client, headers, endpoint="ftp://example.invalid").status_code == 422
    assert (
        save(client, headers, endpoint="http://user:pass@example.invalid").status_code
        == 422
    )
    assert save(client, headers, timeout_seconds=0).status_code == 422
    assert save(client, headers, provider="local-llm").status_code == 422


def test_connection_test_success_records_usage_and_audit(
    client, admin_token, auth_headers, app
):
    headers = auth_headers(admin_token)
    save(client, headers)
    app.state.ai_transport = httpx.MockTransport(chat_handler)

    response = client.post("/api/v1/settings/ai/test", headers=headers)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["ok"] is True
    assert body["reply"] == "pong"
    assert body["model"] == "test-model"
    assert body["prompt_tokens"] == 9
    assert body["completion_tokens"] == 1
    assert API_KEY not in response.text

    connection = app.state.database.connect()
    try:
        logged = connection.execute(
            "SELECT outcome, prompt_tokens FROM ai_request_log ORDER BY id DESC LIMIT 1"
        ).fetchone()
        audited = connection.execute(
            "SELECT outcome FROM audit_events WHERE action = 'ai.test' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    finally:
        connection.close()

    assert logged["outcome"] == "success"
    assert logged["prompt_tokens"] == 9
    assert audited["outcome"] == "success"


def test_connection_test_failure_is_sanitized(
    client, admin_token, auth_headers, app
):
    headers = auth_headers(admin_token)
    save(client, headers)
    app.state.ai_transport = httpx.MockTransport(
        lambda request: httpx.Response(401, text="invalid key")
    )

    response = client.post("/api/v1/settings/ai/test", headers=headers)

    assert response.status_code == 502
    assert "HTTP 401" in response.json()["detail"]
    assert API_KEY not in response.text
    assert "invalid key" not in response.text


def test_connection_test_timeout_is_reported(
    client, admin_token, auth_headers, app
):
    headers = auth_headers(admin_token)
    save(client, headers)

    def timeout_handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    app.state.ai_transport = httpx.MockTransport(timeout_handler)

    response = client.post("/api/v1/settings/ai/test", headers=headers)

    assert response.status_code == 502
    assert "timed out" in response.json()["detail"]


def test_connection_test_requires_configuration(client, admin_token, auth_headers):
    response = client.post(
        "/api/v1/settings/ai/test", headers=auth_headers(admin_token)
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "AI provider is not configured"


def test_platform_keeps_working_when_ai_is_unreachable(
    client, admin_token, auth_headers, app
):
    headers = auth_headers(admin_token)
    save(client, headers)
    app.state.ai_transport = httpx.MockTransport(
        lambda request: httpx.Response(503)
    )

    assert client.post("/api/v1/settings/ai/test", headers=headers).status_code == 502
    assert client.get("/api/v1/settings", headers=headers).status_code == 200
    assert client.get("/healthz").status_code == 200


@pytest.mark.parametrize(
    "provider", ["openai-compatible", "openai", "anthropic", "gemini"]
)
def test_all_supported_providers_are_accepted(
    client, admin_token, auth_headers, provider
):
    response = save(client, auth_headers(admin_token), provider=provider)

    assert response.status_code == 200, response.text
    assert response.json()["provider"] == provider


def test_request_history_lists_recent_attempts(
    client, admin_token, auth_headers, app
):
    headers = auth_headers(admin_token)
    save(client, headers)
    app.state.ai_transport = httpx.MockTransport(chat_handler)
    assert client.post("/api/v1/settings/ai/test", headers=headers).status_code == 200

    response = client.get("/api/v1/settings/ai/history?limit=5", headers=headers)

    assert response.status_code == 200
    entries = response.json()
    assert len(entries) == 1
    assert entries[0]["purpose"] == "connection-test"
    assert entries[0]["outcome"] == "success"
    assert entries[0]["prompt_tokens"] == 9
    assert API_KEY not in response.text
