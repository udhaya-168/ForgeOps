from __future__ import annotations

PROJECT = {
    "name": "ForgeOps Platform",
    "description": "Self-hosted engineering platform",
    "repository_url": "https://github.com/udhaya-168/ForgeOps.git",
    "default_branch": "main",
    "environment": "local",
    "owner": "platform-team",
    "build_config": "npm run build",
    "deploy_config": "scripts/deploy.sh",
}


def create(client, headers, **overrides):
    return client.post(
        "/api/v1/projects", json={**PROJECT, **overrides}, headers=headers
    )


def test_projects_require_authentication(client):
    assert client.get("/api/v1/projects").status_code == 401
    assert client.post("/api/v1/projects", json=PROJECT).status_code == 401


def test_projects_enforce_rbac(client, make_user, login, auth_headers):
    make_user("viewer-user", role="viewer")
    make_user("dev-user", role="developer")
    viewer = auth_headers(login("viewer-user", "test-viewer-password").json()["access_token"])
    developer = auth_headers(login("dev-user", "test-viewer-password").json()["access_token"])

    assert client.get("/api/v1/projects", headers=viewer).status_code == 200
    assert create(client, viewer).status_code == 403

    created = create(client, developer)
    assert created.status_code == 201, created.text
    project_id = created.json()["id"]
    assert (
        client.patch(
            f"/api/v1/projects/{project_id}", json={"owner": "x"}, headers=viewer
        ).status_code
        == 403
    )


def test_create_list_and_get_project(client, admin_token, auth_headers):
    headers = auth_headers(admin_token)

    created = create(client, headers)

    assert created.status_code == 201, created.text
    body = created.json()
    assert body["slug"] == "forgeops-platform"
    assert body["health"] == "configured"
    assert body["is_archived"] is False
    assert body["created_at"] and body["updated_at"]

    listed = client.get("/api/v1/projects", headers=headers)
    assert listed.status_code == 200
    assert [project["slug"] for project in listed.json()] == ["forgeops-platform"]

    fetched = client.get(f"/api/v1/projects/{body['id']}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "ForgeOps Platform"


def test_duplicate_slug_is_rejected(client, admin_token, auth_headers):
    headers = auth_headers(admin_token)
    assert create(client, headers).status_code == 201

    duplicate = create(client, headers, name="Another Name", slug="forgeops-platform")

    assert duplicate.status_code == 409
    assert duplicate.json()["detail"] == "A project with this slug already exists"


def test_archive_restore_and_history(client, admin_token, auth_headers):
    headers = auth_headers(admin_token)
    project_id = create(client, headers).json()["id"]

    archived = client.patch(
        f"/api/v1/projects/{project_id}",
        json={"is_archived": True},
        headers=headers,
    )
    assert archived.status_code == 200
    assert archived.json()["is_archived"] is True
    assert archived.json()["health"] == "archived"

    assert client.get("/api/v1/projects", headers=headers).json() == []
    assert len(
        client.get(
            "/api/v1/projects?include_archived=true", headers=headers
        ).json()
    ) == 1

    restored = client.patch(
        f"/api/v1/projects/{project_id}",
        json={"is_archived": False, "owner": "new-owner"},
        headers=headers,
    )
    assert restored.json()["is_archived"] is False
    assert restored.json()["owner"] == "new-owner"

    history = client.get(
        f"/api/v1/projects/{project_id}/history", headers=headers
    )
    assert history.status_code == 200
    actions = [event["action"] for event in history.json()]
    assert actions == ["project.restore", "project.archive", "project.create"]


def test_unconfigured_project_health_is_honest(client, admin_token, auth_headers):
    created = create(client, auth_headers(admin_token), repository_url="")

    assert created.status_code == 201
    assert created.json()["health"] == "unconfigured"


def test_invalid_projects_are_rejected(client, admin_token, auth_headers):
    headers = auth_headers(admin_token)

    assert create(client, headers, name="x").status_code == 422
    assert create(client, headers, slug="Bad Slug").status_code == 422
    project_id = create(client, headers).json()["id"]
    assert (
        client.patch(
            f"/api/v1/projects/{project_id}", json={}, headers=headers
        ).status_code
        == 422
    )
    assert client.get("/api/v1/projects/9999", headers=headers).status_code == 404
