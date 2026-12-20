from __future__ import annotations


def test_logout_revokes_the_token(client, admin_token, auth_headers, app):
    headers = auth_headers(admin_token)
    assert client.get("/api/v1/users", headers=headers).status_code == 200

    logout = client.post("/api/v1/auth/logout", headers=headers)

    assert logout.status_code == 204
    assert client.get("/api/v1/users", headers=headers).status_code == 401

    connection = app.state.database.connect()
    try:
        audit = connection.execute(
            "SELECT actor FROM audit_events WHERE action = 'auth.logout' ORDER BY id DESC LIMIT 1"
        ).fetchone()
        revoked = connection.execute("SELECT COUNT(*) AS total FROM revoked_tokens").fetchone()
    finally:
        connection.close()
    assert audit["actor"] == "admin"
    assert int(revoked["total"]) == 1


def test_logout_requires_authentication(client):
    assert client.post("/api/v1/auth/logout").status_code == 401


def test_other_tokens_stay_valid_after_logout(
    client, admin_token, auth_headers, make_user, login
):
    make_user("viewer-user", role="viewer")
    viewer_token = login("viewer-user", "test-viewer-password").json()["access_token"]

    assert client.post(
        "/api/v1/auth/logout", headers=auth_headers(admin_token)
    ).status_code == 204
    assert client.get(
        "/api/v1/projects", headers=auth_headers(viewer_token)
    ).status_code == 200
