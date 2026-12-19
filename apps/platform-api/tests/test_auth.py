from __future__ import annotations


def test_login_returns_token_and_user(login):
    response = login()

    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == 480 * 60
    assert body["access_token"].count(".") == 2
    assert body["user"] == {"username": "admin", "role": "admin", "is_active": True}


def test_wrong_password_is_rejected_with_generic_message(login):
    response = login(password="not-the-password")

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password"


def test_unknown_user_gets_the_same_generic_message(login):
    response = login(username="nobody", password="whatever")

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid username or password"


def test_me_requires_a_token(client):
    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_me_returns_the_authenticated_user(client, admin_token, auth_headers):
    response = client.get("/api/v1/auth/me", headers=auth_headers(admin_token))

    assert response.status_code == 200
    assert response.json() == {"username": "admin", "role": "admin", "is_active": True}


def test_tampered_token_is_rejected(client, admin_token, auth_headers):
    response = client.get("/api/v1/auth/me", headers=auth_headers(admin_token + "x"))

    assert response.status_code == 401


def test_inactive_user_cannot_log_in(client, make_user):
    make_user("disabled", password="disabled-password", active=False)

    response = client.post(
        "/api/v1/auth/login",
        json={"username": "disabled", "password": "disabled-password"},
    )

    assert response.status_code == 401


def test_viewer_can_read_health_but_not_admin_endpoints(client, make_user, auth_headers):
    make_user("viewer")
    token = client.post(
        "/api/v1/auth/login",
        json={"username": "viewer", "password": "test-viewer-password"},
    ).json()["access_token"]
    headers = auth_headers(token)

    assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == "viewer"
    assert client.get("/api/v1/audit", headers=headers).status_code == 403
    assert client.get("/api/v1/users", headers=headers).status_code == 403


def test_repeated_failures_are_throttled(login):
    for _ in range(5):
        assert login(password="wrong").status_code == 401

    blocked = login(password="wrong")
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) >= 1

    # Even the correct password is refused while the address is blocked.
    assert login().status_code == 429
