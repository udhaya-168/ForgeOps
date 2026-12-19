from __future__ import annotations


def test_successful_login_is_audited(client, login, admin_token, auth_headers):
    response = client.get("/api/v1/audit", headers=auth_headers(admin_token))

    assert response.status_code == 200
    events = response.json()
    assert len(events) == 1
    assert events[0]["actor"] == "admin"
    assert events[0]["action"] == "auth.login"
    assert events[0]["outcome"] == "success"


def test_failed_login_is_audited(client, login, admin_token, auth_headers):
    login(password="wrong")
    login()

    events = client.get("/api/v1/audit", headers=auth_headers(admin_token)).json()

    # The admin_token fixture logged in first, so the newest event is this
    # test's successful login and the failure sits in the middle.
    assert [event["outcome"] for event in events] == ["success", "failure", "success"]
    assert all(event["action"] == "auth.login" for event in events)
    assert all(event["actor"] == "admin" for event in events)


def test_audit_can_filter_by_action(client, login, admin_token, auth_headers):
    login()
    login(username="nobody", password="wrong")

    filtered = client.get(
        "/api/v1/audit?action=auth.login&limit=10", headers=auth_headers(admin_token)
    ).json()
    empty = client.get(
        "/api/v1/audit?action=auth.logout", headers=auth_headers(admin_token)
    ).json()

    assert len(filtered) == 3
    assert {event["outcome"] for event in filtered} == {"success", "failure"}
    assert empty == []


def test_audit_limit_is_validated(client, admin_token, auth_headers):
    headers = auth_headers(admin_token)

    assert client.get("/api/v1/audit?limit=0", headers=headers).status_code == 422
    assert client.get("/api/v1/audit?limit=201", headers=headers).status_code == 422


def test_admin_can_list_users(client, make_user, admin_token, auth_headers):
    make_user("viewer")

    response = client.get("/api/v1/users", headers=auth_headers(admin_token))

    assert response.status_code == 200
    users = {user["username"]: user for user in response.json()}
    assert users["admin"]["role"] == "admin"
    assert users["viewer"]["role"] == "viewer"
    assert users["viewer"]["is_active"] is True
