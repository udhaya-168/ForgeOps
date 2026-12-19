from __future__ import annotations

from app.routers import pipelines as pipelines_router


def test_jobs_requires_auth(client):
    assert client.get("/api/v1/pipelines/jobs").status_code == 401


def test_jobs_returns_list(client, admin_token, auth_headers, monkeypatch):
    class FakeJenkins:
        def __init__(self, *a, **k):
            pass

        async def list_jobs(self):
            return [
                {
                    "name": "forgeops-pipeline",
                    "color": "red",
                    "url": "http://127.0.0.1:8082/job/forgeops-pipeline/",
                    "last_build": {
                        "number": 25,
                        "result": "FAILURE",
                        "timestamp": 1797703863643,
                        "duration_ms": 10661,
                        "building": False,
                        "url": "http://127.0.0.1:8082/job/forgeops-pipeline/25/",
                    },
                }
            ]

    monkeypatch.setattr(pipelines_router, "JenkinsAdapter", FakeJenkins)
    response = client.get("/api/v1/pipelines/jobs", headers=auth_headers(admin_token))
    assert response.status_code == 200
    body = response.json()
    assert body[0]["name"] == "forgeops-pipeline"
    assert body[0]["last_build"]["result"] == "FAILURE"
