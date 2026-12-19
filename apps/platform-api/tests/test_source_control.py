from __future__ import annotations

from app.routers import source_control as sc_router


def test_repos_requires_auth(client):
    assert client.get("/api/v1/source-control/repos").status_code == 401


def test_repos_returns_list(client, admin_token, auth_headers, monkeypatch):
    class FakeGitea:
        def __init__(self, *a, **k):
            pass

        async def list_repositories(self):
            return [
                {
                    "id": 1,
                    "name": "ForgeOps",
                    "full_name": "forgeopsadmin/ForgeOps",
                    "owner": "forgeopsadmin",
                    "description": "Self-Hosted Enterprise DevOps Automation Platform",
                    "default_branch": "main",
                    "private": False,
                    "empty": False,
                    "html_url": "http://127.0.0.1:3001/forgeopsadmin/ForgeOps",
                    "clone_url": "http://127.0.0.1:3001/forgeopsadmin/ForgeOps.git",
                    "updated_at": "2026-12-19T18:07:11Z",
                    "language": "",
                }
            ]

    monkeypatch.setattr(sc_router, "GiteaAdapter", FakeGitea)
    response = client.get("/api/v1/source-control/repos", headers=auth_headers(admin_token))
    assert response.status_code == 200
    body = response.json()
    assert body[0]["full_name"] == "forgeopsadmin/ForgeOps"
    assert body[0]["default_branch"] == "main"
