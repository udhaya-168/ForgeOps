from __future__ import annotations

import pytest

from app.routers import self_service

PROJECT = {"name": "ForgeOps Platform", "repository_url": "http://127.0.0.1:3001/x.git"}

RELEASE_LOG = (
    "2026-12-20T10:00:00+05:30 DEPLOY OK forgeops-task-api:ci-1 "
    "serving_port=3010 previous_port=3000 detail\n"
)


def create_project(client, headers):
    response = client.post("/api/v1/projects", json=PROJECT, headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


@pytest.fixture(autouse=True)
def no_jenkins(monkeypatch):
    async def fake_jobs(settings):
        return [], False

    monkeypatch.setattr(self_service, "_pipeline_jobs", fake_jobs)


def test_self_service_requires_authentication(client):
    assert client.get("/api/v1/self-service").status_code == 401
    assert client.get("/api/v1/self-service/deployment-requests").status_code == 401
    assert (
        client.post(
            "/api/v1/self-service/deployment-requests", json={"project_id": 1}
        ).status_code
        == 401
    )


def test_summary_is_caller_scoped_and_capability_aware(
    client, admin_token, auth_headers, make_user, login, settings, tmp_path
):
    headers = auth_headers(admin_token)
    create_project(client, headers)
    settings.release_log_path = tmp_path / "releases.log"
    settings.release_log_path.write_text(RELEASE_LOG)
    settings.nginx_config_path = tmp_path / "nginx.conf"
    settings.nginx_config_path.write_text(
        "upstream api_green { server 127.0.0.1:3000; }\n"
        "upstream api_blue { server 127.0.0.1:3010; }\n"
    )

    make_user("viewer-user", role="viewer")
    viewer_token = login("viewer-user", "test-viewer-password").json()["access_token"]

    response = client.get(
        "/api/v1/self-service", headers=auth_headers(viewer_token)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user"] == {"username": "viewer-user", "role": "viewer"}
    assert body["capabilities"] == {
        "can_request_deployment": False,
        "can_decide_deployment": False,
    }
    assert [project["slug"] for project in body["projects"]] == ["forgeops-platform"]
    assert body["environments"] == ["local"]
    assert body["release"]["current"]["serving_port"] == 3000
    assert body["release"]["recent"][0]["image"] == "forgeops-task-api:ci-1"
    assert body["pipelines"] == {"available": False, "jobs": []}
    assert body["deployment_requests"] == []
    assert {entry["path"] for entry in body["documentation"]} >= {"README.md"}


def test_request_workflow_from_developer_to_admin(
    client, admin_token, auth_headers, make_user, login, settings, tmp_path
):
    settings.release_log_path = tmp_path / "releases.log"
    settings.nginx_config_path = tmp_path / "nginx.conf"
    admin = auth_headers(admin_token)
    project = create_project(client, admin)

    make_user("dev-user", role="developer")
    developer = auth_headers(
        login("dev-user", "test-viewer-password").json()["access_token"]
    )

    created = client.post(
        "/api/v1/self-service/deployment-requests",
        json={"project_id": project["id"], "version": "ci-9"},
        headers=developer,
    )

    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "pending"
    assert body["requested_by"] == "dev-user"
    assert body["project_slug"] == "forgeops-platform"
    assert body["version"] == "ci-9"

    listed = client.get("/api/v1/self-service/deployment-requests", headers=developer)
    assert [item["id"] for item in listed.json()] == [body["id"]]

    approved = client.patch(
        f"/api/v1/self-service/deployment-requests/{body['id']}",
        json={"status": "approved", "note": "window agreed"},
        headers=admin,
    )

    assert approved.status_code == 200, approved.text
    assert approved.json()["status"] == "approved"
    assert approved.json()["decided_by"] == "admin"
    assert approved.json()["decision_note"] == "window agreed"

    history = client.get("/api/v1/audit?action=deployment.approved", headers=admin)
    assert history.status_code == 200
    assert history.json()[0]["actor"] == "admin"


def test_viewer_cannot_request_and_developer_cannot_decide(
    client, admin_token, auth_headers, make_user, login
):
    project = create_project(client, auth_headers(admin_token))
    make_user("viewer-user", role="viewer")
    make_user("dev-user", role="developer")
    viewer = auth_headers(login("viewer-user", "test-viewer-password").json()["access_token"])
    developer = auth_headers(
        login("dev-user", "test-viewer-password").json()["access_token"]
    )

    assert (
        client.post(
            "/api/v1/self-service/deployment-requests",
            json={"project_id": project["id"]},
            headers=viewer,
        ).status_code
        == 403
    )

    request_id = client.post(
        "/api/v1/self-service/deployment-requests",
        json={"project_id": project["id"]},
        headers=developer,
    ).json()["id"]
    assert (
        client.patch(
            f"/api/v1/self-service/deployment-requests/{request_id}",
            json={"status": "approved"},
            headers=developer,
        ).status_code
        == 403
    )


def test_request_validation_and_single_decision(
    client, admin_token, auth_headers
):
    admin = auth_headers(admin_token)
    project = create_project(client, admin)

    assert (
        client.post(
            "/api/v1/self-service/deployment-requests",
            json={"project_id": 9999},
            headers=admin,
        ).status_code
        == 404
    )

    request_id = client.post(
        "/api/v1/self-service/deployment-requests",
        json={"project_id": project["id"]},
        headers=admin,
    ).json()["id"]
    first = client.patch(
        f"/api/v1/self-service/deployment-requests/{request_id}",
        json={"status": "rejected"},
        headers=admin,
    )
    assert first.status_code == 200
    again = client.patch(
        f"/api/v1/self-service/deployment-requests/{request_id}",
        json={"status": "approved"},
        headers=admin,
    )
    assert again.status_code == 409


def test_archived_project_cannot_be_requested(
    client, admin_token, auth_headers
):
    admin = auth_headers(admin_token)
    project = create_project(client, admin)
    client.patch(
        f"/api/v1/projects/{project['id']}",
        json={"is_archived": True},
        headers=admin,
    )

    response = client.post(
        "/api/v1/self-service/deployment-requests",
        json={"project_id": project["id"]},
        headers=admin,
    )

    assert response.status_code == 409
    assert response.json()["detail"] == "Project is archived"
