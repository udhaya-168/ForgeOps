from __future__ import annotations

import json

import pytest

from app.repositories import UserRepository
from app.security import verify_password


def _admin_id(client, headers) -> int:
    users = client.get("/api/v1/users", headers=headers).json()
    return next(user["id"] for user in users if user["username"] == "admin")


def test_admin_can_create_user_and_audit_without_password(
    client, admin_token, auth_headers
):
    headers = auth_headers(admin_token)
    password = "alice-strong-password"
    response = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "Alice",
            "password": password,
            "role": "developer",
            "is_active": True,
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "Alice"
    assert body["role"] == "developer"
    assert body["is_active"] is True
    assert "password" not in body
    assert "password_hash" not in body

    login = client.post(
        "/api/v1/auth/login",
        json={"username": "alice", "password": password},
    )
    assert login.status_code == 200
    assert login.json()["user"] == {
        "username": "Alice",
        "role": "developer",
        "is_active": True,
    }

    events = client.get(
        "/api/v1/audit?action=user.create", headers=headers
    ).json()
    assert len(events) == 1
    assert events[0]["actor"] == "admin"
    assert events[0]["target"] == "Alice"
    assert events[0]["outcome"] == "success"
    assert "role=developer" in events[0]["detail"]
    assert password not in json.dumps(events)


def test_create_user_rejects_case_insensitive_duplicates_and_audits(
    client, admin_token, auth_headers
):
    headers = auth_headers(admin_token)
    first = client.post(
        "/api/v1/users",
        headers=headers,
        json={"username": "Alice", "password": "first-strong-password"},
    )
    assert first.status_code == 201

    duplicate_password = "second-strong-password"
    second = client.post(
        "/api/v1/users",
        headers=headers,
        json={"username": "alice", "password": duplicate_password},
    )

    assert second.status_code == 409
    assert second.json()["detail"] == "Username already exists"
    events = client.get(
        "/api/v1/audit?action=user.create", headers=headers
    ).json()
    assert [event["outcome"] for event in events] == ["failure", "success"]
    assert events[0]["detail"] == "duplicate username"
    assert duplicate_password not in json.dumps(events)


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "ab", "password": "long-enough-password"},
        {"username": "bad name", "password": "long-enough-password"},
        {"username": "valid-user", "password": "too-short"},
        {"username": "valid-user", "password": "long-enough-password", "role": "owner"},
    ],
)
def test_create_user_validates_payload(client, admin_token, auth_headers, payload):
    response = client.post(
        "/api/v1/users",
        headers=auth_headers(admin_token),
        json=payload,
    )

    assert response.status_code == 422


def test_admin_can_change_role_deactivate_and_reactivate_user(
    client, make_user, login, admin_token, auth_headers
):
    headers = auth_headers(admin_token)
    user_id = make_user("bob")

    update = client.patch(
        f"/api/v1/users/{user_id}",
        headers=headers,
        json={"role": "developer", "is_active": False},
    )
    assert update.status_code == 200
    assert update.json()["role"] == "developer"
    assert update.json()["is_active"] is False

    assert login(username="bob", password="test-viewer-password").status_code == 401

    reactivate = client.patch(
        f"/api/v1/users/{user_id}",
        headers=headers,
        json={"is_active": True},
    )
    assert reactivate.status_code == 200
    assert reactivate.json()["is_active"] is True

    logged_in = login(username="bob", password="test-viewer-password")
    assert logged_in.status_code == 200
    assert logged_in.json()["user"]["role"] == "developer"

    events = client.get(
        "/api/v1/audit?action=user.update", headers=headers
    ).json()
    assert [event["outcome"] for event in events] == ["success", "success"]
    assert "role=developer" in events[1]["detail"]
    assert "active=false" in events[1]["detail"]
    assert "active=true" in events[0]["detail"]


def test_admin_can_reset_password_without_leaking_it_in_audit(
    app, client, make_user, login, admin_token, auth_headers
):
    headers = auth_headers(admin_token)
    old_password = "old-carol-password"
    new_password = "new-carol-password"
    user_id = make_user("carol", password=old_password)

    response = client.patch(
        f"/api/v1/users/{user_id}",
        headers=headers,
        json={"password": new_password},
    )

    assert response.status_code == 200
    assert login(username="carol", password=old_password).status_code == 401
    assert login(username="carol", password=new_password).status_code == 200

    events = client.get(
        "/api/v1/audit?action=user.update", headers=headers
    ).json()
    assert len(events) == 1
    assert events[0]["detail"] == "password reset"
    serialized = json.dumps(events)
    assert old_password not in serialized
    assert new_password not in serialized

    connection = app.state.database.connect()
    try:
        stored = UserRepository(connection).find_for_authentication("carol")
    finally:
        connection.close()
    assert stored["password_hash"] != new_password
    assert verify_password(new_password, stored["password_hash"])
    assert not verify_password(old_password, stored["password_hash"])


def test_last_active_admin_and_self_lockout_are_blocked(
    client, make_user, login, admin_token, auth_headers
):
    headers = auth_headers(admin_token)
    admin_id = _admin_id(client, headers)

    for payload in ({"is_active": False}, {"role": "developer"}):
        response = client.patch(
            f"/api/v1/users/{admin_id}", headers=headers, json=payload
        )
        assert response.status_code == 400
        assert "At least one active administrator" in response.json()["detail"]

    unchanged = client.get("/api/v1/users", headers=headers).json()[0]
    assert unchanged["username"] == "admin"
    assert unchanged["role"] == "admin"
    assert unchanged["is_active"] is True

    second = client.post(
        "/api/v1/users",
        headers=headers,
        json={
            "username": "admin2",
            "password": "second-admin-password",
            "role": "admin",
        },
    )
    assert second.status_code == 201
    admin2 = second.json()
    second_login = login(username="admin2", password="second-admin-password")
    assert second_login.status_code == 200
    second_headers = auth_headers(second_login.json()["access_token"])

    # With another active admin present, the last-admin guard passes and the
    # self-lockout guard still prevents self-demotion.
    self_demote = client.patch(
        f"/api/v1/users/{admin2['id']}",
        headers=second_headers,
        json={"role": "developer"},
    )
    assert self_demote.status_code == 400
    assert "cannot change their own role" in self_demote.json()["detail"]

    deactivate_other = client.patch(
        f"/api/v1/users/{admin2['id']}",
        headers=headers,
        json={"is_active": False},
    )
    assert deactivate_other.status_code == 200
    assert deactivate_other.json()["is_active"] is False
    assert client.get("/api/v1/auth/me", headers=second_headers).status_code == 401

    events = client.get(
        "/api/v1/audit?action=user.update", headers=headers
    ).json()
    failures = [event for event in events if event["outcome"] == "failure"]
    assert len(failures) == 3
    assert any(event["detail"] == "last active administrator" for event in failures)
    assert any(
        event["detail"] == "self role or status change blocked"
        for event in failures
    )


@pytest.mark.parametrize("role", ["viewer", "developer"])
def test_non_admins_cannot_create_or_update_users(
    client, make_user, login, auth_headers, role
):
    target_id = make_user("target-user")
    make_user(f"actor-{role}", password="actor-strong-password", role=role)
    login_response = login(
        username=f"actor-{role}", password="actor-strong-password"
    )
    assert login_response.status_code == 200
    headers = auth_headers(login_response.json()["access_token"])

    create = client.post(
        "/api/v1/users",
        headers=headers,
        json={"username": "new-user", "password": "new-user-password"},
    )
    update = client.patch(
        f"/api/v1/users/{target_id}",
        headers=headers,
        json={"role": "admin"},
    )

    assert create.status_code == 403
    assert update.status_code == 403


def test_update_user_validates_target_and_payload(
    client, make_user, admin_token, auth_headers
):
    headers = auth_headers(admin_token)
    user_id = make_user("dana")

    missing = client.patch(
        "/api/v1/users/999999", headers=headers, json={"role": "viewer"}
    )
    empty = client.patch(f"/api/v1/users/{user_id}", headers=headers, json={})
    short_password = client.patch(
        f"/api/v1/users/{user_id}",
        headers=headers,
        json={"password": "short"},
    )

    assert missing.status_code == 404
    assert empty.status_code == 422
    assert short_password.status_code == 422
