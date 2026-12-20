from __future__ import annotations

PASSPORT = {
    "version": "v0.3.0",
    "commit_sha": "abc123def456",
    "image": "localhost/forgeops-task-api:0.3.0",
    "notes": "Release candidate",
}


def create_passport(client, headers, **overrides):
    return client.post(
        "/api/v1/releases/passports", json={**PASSPORT, **overrides}, headers=headers
    )


def test_passports_require_authentication(client):
    assert client.get("/api/v1/releases/passports").status_code == 401
    assert client.post("/api/v1/releases/passports", json=PASSPORT).status_code == 401


def test_passport_rbac(client, make_user, login, auth_headers):
    make_user("viewer-user", role="viewer")
    make_user("dev-user", role="developer")
    viewer = auth_headers(
        login("viewer-user", "test-viewer-password").json()["access_token"]
    )
    developer = auth_headers(
        login("dev-user", "test-viewer-password").json()["access_token"]
    )

    created = create_passport(client, developer)
    assert created.status_code == 201, created.text

    assert client.get("/api/v1/releases/passports", headers=viewer).status_code == 200
    assert (
        client.get(
            f"/api/v1/releases/passports/{created.json()['id']}", headers=viewer
        ).status_code
        == 200
    )
    assert create_passport(client, viewer).status_code == 403
    assert (
        client.put(
            f"/api/v1/releases/passports/{created.json()['id']}/evidence/commit",
            json={"status": "present"},
            headers=viewer,
        ).status_code
        == 403
    )


def test_passport_starts_with_all_evidence_missing(client, admin_token, auth_headers):
    response = create_passport(client, auth_headers(admin_token))

    assert response.status_code == 201
    body = response.json()
    assert body["present"] == 0
    assert body["required"] == 10
    assert len(body["missing"]) == 10
    assert body["evidence"] == []
    assert body["created_by"] == "admin"


def test_duplicate_version_is_rejected(client, admin_token, auth_headers):
    headers = auth_headers(admin_token)
    assert create_passport(client, headers).status_code == 201

    duplicate = create_passport(client, headers, image="other:1")

    assert duplicate.status_code == 409


def test_evidence_is_recorded_updated_and_audited(client, admin_token, auth_headers):
    headers = auth_headers(admin_token)
    passport_id = create_passport(client, headers).json()["id"]

    recorded = client.put(
        f"/api/v1/releases/passports/{passport_id}/evidence/build",
        json={"status": "present", "reference": "jenkins-42", "detail": "5 stages"},
        headers=headers,
    )

    assert recorded.status_code == 200, recorded.text
    body = recorded.json()
    assert body["present"] == 1
    assert "build" not in body["missing"]
    assert body["evidence"][0] == {
        "kind": "build",
        "status": "present",
        "reference": "jenkins-42",
        "detail": "5 stages",
        "recorded_by": "admin",
        "recorded_at": body["evidence"][0]["recorded_at"],
    }

    updated = client.put(
        f"/api/v1/releases/passports/{passport_id}/evidence/build",
        json={"status": "failed", "reference": "jenkins-43"},
        headers=headers,
    )
    assert updated.json()["present"] == 0
    assert "build" in updated.json()["missing"]
    assert updated.json()["evidence"][0]["status"] == "failed"

    audit = client.get("/api/v1/audit?action=release.passport.evidence", headers=headers)
    assert audit.status_code == 200
    assert len(audit.json()) == 2


def test_unknown_evidence_kind_and_passport_are_rejected(
    client, admin_token, auth_headers
):
    headers = auth_headers(admin_token)
    passport_id = create_passport(client, headers).json()["id"]

    assert (
        client.put(
            f"/api/v1/releases/passports/{passport_id}/evidence/unknown",
            json={"status": "present"},
            headers=headers,
        ).status_code
        == 422
    )
    assert (
        client.put(
            "/api/v1/releases/passports/9999/evidence/commit",
            json={"status": "present"},
            headers=headers,
        ).status_code
        == 404
    )
    assert (
        client.get("/api/v1/releases/passports/9999", headers=headers).status_code
        == 404
    )


def test_trace_finds_passport_and_deployment_by_image(
    client, admin_token, auth_headers, settings, tmp_path
):
    headers = auth_headers(admin_token)
    create_passport(client, headers)
    settings.release_log_path = tmp_path / "releases.log"
    settings.release_log_path.write_text(
        "2026-12-20T10:00:00+05:30 DEPLOY OK localhost/forgeops-task-api:0.3.0 "
        "serving_port=3010 previous_port=3000 rollout\n"
        "2026-12-20T10:05:00+05:30 DEPLOY OK other:1 serving_port=3020\n"
    )

    response = client.get(
        "/api/v1/releases/passports/trace?image=localhost/forgeops-task-api:0.3.0",
        headers=headers,
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert [passport["version"] for passport in body["passports"]] == ["v0.3.0"]
    assert len(body["deployments"]) == 1
    assert body["deployments"][0]["serving_port"] == 3010

    by_commit = client.get(
        "/api/v1/releases/passports/trace?commit_sha=abc123def456", headers=headers
    )
    assert [passport["version"] for passport in by_commit.json()["passports"]] == [
        "v0.3.0"
    ]
    assert by_commit.json()["deployments"] == []
