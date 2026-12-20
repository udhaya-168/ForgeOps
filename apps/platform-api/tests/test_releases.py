from __future__ import annotations

from app.routers.releases import parse_nginx_upstreams, parse_release_events

VIEWER_PASSWORD = "test-viewer-password"

NGINX_CONFIG = """
upstream api_green {
  server 127.0.0.1:3000;
}

upstream api_blue {
  server 127.0.0.1:3010;
}
"""

RELEASE_LOG = "\n".join(
    [
        "2026-12-19T21:49:18+05:30 DEPLOY OK forgeops-task-api:ci-audit-test "
        "serving_port=3010 previous_port=3000",
        "2026-12-19T21:49:20+05:30 ROLLBACK OK serving_port=3000 retired_port=3010",
        "not a release event",
        "2026-99-99T99:99:99+05:30 DEPLOY OK bad-timestamp serving_port=1",
        "2026-12-19T21:50:00+05:30 DEPLOY FAILED forgeops-task-api:broken "
        "candidate_port=3010 (platform unchanged)",
        "2026-12-19T21:51:00+05:30 DEPLOY OK",
        "2026-12-19T21:52:00+05:30 RESTART OK something",
    ]
)


def _configure(settings, tmp_path, *, log=RELEASE_LOG, nginx=NGINX_CONFIG):
    log_path = tmp_path / "releases.log"
    nginx_path = tmp_path / "nginx.conf"
    if log is not None:
        log_path.write_text(log, encoding="utf-8")
    if nginx is not None:
        nginx_path.write_text(nginx, encoding="utf-8")
    settings.release_log_path = log_path
    settings.nginx_config_path = nginx_path


def test_releases_requires_auth(client):
    assert client.get("/api/v1/releases").status_code == 401


def test_releases_returns_current_routing_and_newest_first_history(
    client, make_user, login, auth_headers, settings, tmp_path
):
    make_user("viewer")
    token = login("viewer", VIEWER_PASSWORD).json()["access_token"]
    _configure(settings, tmp_path)

    response = client.get("/api/v1/releases", headers=auth_headers(token))

    assert response.status_code == 200
    body = response.json()
    assert body["current"] == {
        "available": True,
        "serving_upstream": "api_green",
        "serving_port": 3000,
        "standby_upstream": "api_blue",
        "standby_port": 3010,
    }
    assert body["log_available"] is True
    assert body["total"] == 3
    events = body["events"]
    assert [event["kind"] for event in events] == ["deploy", "rollback", "deploy"]
    assert events[0] == {
        "timestamp": "2026-12-19T21:50:00+05:30",
        "kind": "deploy",
        "outcome": "failed",
        "image": "forgeops-task-api:broken",
        "serving_port": None,
        "previous_port": None,
        "candidate_port": 3010,
        "retired_port": None,
        "verify_port": None,
        "detail": "(platform unchanged)",
    }
    assert events[1]["outcome"] == "success"
    assert events[1]["image"] is None
    assert events[1]["serving_port"] == 3000
    assert events[1]["retired_port"] == 3010
    assert events[2]["image"] == "forgeops-task-api:ci-audit-test"
    assert events[2]["serving_port"] == 3010
    assert events[2]["previous_port"] == 3000


def test_releases_limit_is_applied_and_validated(
    client, admin_token, auth_headers, settings, tmp_path
):
    _configure(settings, tmp_path)
    headers = auth_headers(admin_token)

    limited = client.get("/api/v1/releases?limit=1", headers=headers).json()
    assert limited["total"] == 3
    assert len(limited["events"]) == 1
    assert limited["events"][0]["outcome"] == "failed"

    assert client.get("/api/v1/releases?limit=0", headers=headers).status_code == 422
    assert client.get("/api/v1/releases?limit=501", headers=headers).status_code == 422


def test_releases_missing_files_return_empty_state(
    client, admin_token, auth_headers, settings, tmp_path
):
    settings.release_log_path = tmp_path / "missing.log"
    settings.nginx_config_path = tmp_path / "missing.conf"

    response = client.get("/api/v1/releases", headers=auth_headers(admin_token))

    assert response.status_code == 200
    assert response.json() == {
        "current": {
            "available": False,
            "serving_upstream": None,
            "serving_port": None,
            "standby_upstream": None,
            "standby_port": None,
        },
        "log_available": False,
        "total": 0,
        "events": [],
    }


def test_releases_unreadable_file_returns_503(
    client, admin_token, auth_headers, settings, tmp_path
):
    settings.release_log_path = tmp_path  # directory, not a file
    settings.nginx_config_path = tmp_path / "missing.conf"

    response = client.get("/api/v1/releases", headers=auth_headers(admin_token))

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Release data unavailable: IsADirectoryError"
    }


def test_parse_release_events_handles_failed_reasons_and_z_timestamps():
    text = "\n".join(
        [
            "2026-12-19T22:00:00Z DEPLOY FAILED forgeops-task-api:v2 "
            "nginx_config_invalid (platform unchanged)",
            "2026-12-19T22:01:00Z ROLLBACK FAILED verify_port=3010 (candidate kept)",
            "2026-12-19T22:02:00Z DEPLOY OK forgeops-task-api:v3 "
            "serving_port=not-a-port previous_port=3000",
        ]
    )

    events = parse_release_events(text)

    assert len(events) == 3
    assert events[0]["image"] == "forgeops-task-api:v3"
    assert events[0]["serving_port"] is None
    assert events[0]["previous_port"] == 3000
    assert events[1]["kind"] == "rollback"
    assert events[1]["outcome"] == "failed"
    assert events[1]["verify_port"] == 3010
    assert events[1]["detail"] == "(candidate kept)"
    assert events[2]["outcome"] == "failed"
    assert events[2]["detail"] == "nginx_config_invalid (platform unchanged)"


def test_parse_nginx_upstreams_requires_both_services():
    assert parse_nginx_upstreams("") == {
        "available": False,
        "serving_upstream": None,
        "serving_port": None,
        "standby_upstream": None,
        "standby_port": None,
    }
    only_green = "upstream api_green { server 127.0.0.1:3000; }"
    assert parse_nginx_upstreams(only_green)["available"] is False
