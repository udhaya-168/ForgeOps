from __future__ import annotations

import threading
from pathlib import Path

import pytest

from app.actions import ActionResult, ActionService, ScriptActionRunner
from app.config import Settings

VIEWER_PASSWORD = "test-viewer-password"


class FakeRunner:
    def __init__(
        self,
        *,
        deploy_result: ActionResult | None = None,
        rollback_result: ActionResult | None = None,
        error: Exception | None = None,
    ) -> None:
        self.deploy_result = deploy_result or ActionResult(
            "success", 0, "Deploy script completed"
        )
        self.rollback_result = rollback_result or ActionResult(
            "success", 0, "Rollback script completed"
        )
        self.error = error
        self.calls: list[tuple[str, str | None]] = []

    def _result(self, result: ActionResult) -> ActionResult:
        if self.error is not None:
            raise self.error
        return result

    def run_deploy(self, version: str | None) -> ActionResult:
        self.calls.append(("deploy", version))
        return self._result(self.deploy_result)

    def run_rollback(self) -> ActionResult:
        self.calls.append(("rollback", None))
        return self._result(self.rollback_result)


def _write_script(path: Path, body: str, *, executable: bool = True) -> Path:
    path.write_text(body, encoding="utf-8")
    path.chmod(0o755 if executable else 0o644)
    return path


def _enable_actions(app, settings, tmp_path, runner=None) -> ActionService:
    deploy = _write_script(tmp_path / "deploy.sh", "#!/bin/sh\nexit 0\n")
    rollback = _write_script(tmp_path / "rollback.sh", "#!/bin/sh\nexit 0\n")
    settings.actions_enabled = True
    settings.deploy_script_path = deploy
    settings.rollback_script_path = rollback
    service = ActionService(settings, runner=runner or FakeRunner())
    app.state.action_service = service
    return service


def _token(login, username: str, password: str = VIEWER_PASSWORD) -> str:
    response = login(username, password)
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def test_action_status_requires_auth(client):
    assert client.get("/api/v1/releases/actions").status_code == 401


def test_action_status_reports_role_script_and_enabled_state(
    client, app, settings, make_user, login, auth_headers, tmp_path
):
    make_user("viewer")
    make_user("dev", role="developer")
    _enable_actions(app, settings, tmp_path)
    viewer_headers = auth_headers(_token(login, "viewer"))
    dev_headers = auth_headers(_token(login, "dev"))

    viewer_body = client.get("/api/v1/releases/actions", headers=viewer_headers).json()
    assert viewer_body == {
        "enabled": True,
        "busy": False,
        "role": "viewer",
        "deploy_script_available": True,
        "rollback_script_available": True,
        "can_deploy": False,
        "can_rollback": False,
    }

    dev_body = client.get("/api/v1/releases/actions", headers=dev_headers).json()
    assert dev_body["role"] == "developer"
    assert dev_body["can_deploy"] is True
    assert dev_body["can_rollback"] is True

    settings.actions_enabled = False
    disabled_body = client.get(
        "/api/v1/releases/actions", headers=dev_headers
    ).json()
    assert disabled_body["enabled"] is False
    assert disabled_body["can_deploy"] is False
    assert disabled_body["can_rollback"] is False

    settings.actions_enabled = True
    settings.deploy_script_path = tmp_path / "missing.sh"
    missing_body = client.get("/api/v1/releases/actions", headers=dev_headers).json()
    assert missing_body["deploy_script_available"] is False
    assert missing_body["can_deploy"] is False
    assert missing_body["can_rollback"] is True


def test_disabled_actions_reject_deploy_and_rollback(
    client, make_user, login, auth_headers, admin_token
):
    make_user("dev", role="developer")
    headers = auth_headers(_token(login, "dev"))
    admin_headers = auth_headers(admin_token)

    deploy = client.post(
        "/api/v1/releases/deploy", json={"confirm": True}, headers=headers
    )
    rollback = client.post(
        "/api/v1/releases/rollback", json={"confirm": True}, headers=headers
    )

    assert deploy.status_code == 503
    assert deploy.json() == {"detail": "Guarded release actions are disabled"}
    assert rollback.status_code == 503
    assert rollback.json() == {"detail": "Guarded release actions are disabled"}
    assert (
        client.get(
            "/api/v1/audit?action=release.deploy", headers=admin_headers
        ).json()
        == []
    )
    assert (
        client.get(
            "/api/v1/audit?action=release.rollback", headers=admin_headers
        ).json()
        == []
    )


def test_release_actions_require_developer_role(
    client, app, settings, make_user, login, auth_headers, admin_token, tmp_path
):
    make_user("viewer")
    runner = FakeRunner()
    _enable_actions(app, settings, tmp_path, runner)
    viewer_headers = auth_headers(_token(login, "viewer"))

    deploy = client.post(
        "/api/v1/releases/deploy", json={"confirm": True}, headers=viewer_headers
    )
    rollback = client.post(
        "/api/v1/releases/rollback", json={"confirm": True}, headers=viewer_headers
    )
    unauth = client.post("/api/v1/releases/deploy", json={"confirm": True})

    assert deploy.status_code == 403
    assert rollback.status_code == 403
    assert unauth.status_code == 401
    assert runner.calls == []
    assert (
        client.get(
            "/api/v1/audit?action=release.deploy",
            headers=auth_headers(admin_token),
        ).json()
        == []
    )


def test_deploy_rejects_missing_confirmation_and_invalid_version(
    client, app, settings, make_user, login, auth_headers, tmp_path
):
    make_user("dev", role="developer")
    runner = FakeRunner()
    _enable_actions(app, settings, tmp_path, runner)
    headers = auth_headers(_token(login, "dev"))

    payloads = [
        {},
        {"confirm": False},
        {"confirm": "true"},
        {"confirm": True, "version": "bad tag"},
        {"confirm": True, "version": "../latest"},
        {"confirm": True, "version": "x" * 65},
    ]
    for payload in payloads:
        response = client.post(
            "/api/v1/releases/deploy", json=payload, headers=headers
        )
        assert response.status_code == 422, payload
    assert runner.calls == []

    auto = client.post(
        "/api/v1/releases/deploy",
        json={"confirm": True, "version": "   "},
        headers=headers,
    )
    assert auto.status_code == 200
    assert auto.json()["target"] == "auto"
    assert runner.calls == [("deploy", None)]


def test_rollback_requires_confirmation(
    client, app, settings, make_user, login, auth_headers, tmp_path
):
    make_user("dev", role="developer")
    runner = FakeRunner()
    _enable_actions(app, settings, tmp_path, runner)
    headers = auth_headers(_token(login, "dev"))

    for payload in [{}, {"confirm": False}, {"confirm": "true"}]:
        response = client.post(
            "/api/v1/releases/rollback", json=payload, headers=headers
        )
        assert response.status_code == 422, payload
    assert runner.calls == []


def test_developer_deploy_success_records_audit(
    client, app, settings, make_user, login, auth_headers, admin_token, tmp_path
):
    make_user("dev", role="developer")
    runner = FakeRunner()
    _enable_actions(app, settings, tmp_path, runner)
    headers = auth_headers(_token(login, "dev"))

    response = client.post(
        "/api/v1/releases/deploy",
        json={"confirm": True, "version": "v1.2.3"},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["action"] == "deploy"
    assert body["outcome"] == "success"
    assert body["exit_code"] == 0
    assert body["target"] == "v1.2.3"
    assert body["detail"] == "Deploy script completed"
    assert isinstance(body["duration_ms"], int)
    assert body["duration_ms"] >= 0
    assert runner.calls == [("deploy", "v1.2.3")]

    events = client.get(
        "/api/v1/audit?action=release.deploy",
        headers=auth_headers(admin_token),
    ).json()
    assert len(events) == 1
    assert events[0]["actor"] == "dev"
    assert events[0]["outcome"] == "success"
    assert events[0]["target"] == "v1.2.3"
    assert events[0]["detail"] == "Deploy script completed"
    assert events[0]["client_ip"] == "testclient"


def test_deploy_failure_outcome_records_failure_audit(
    client, app, settings, make_user, login, auth_headers, admin_token, tmp_path
):
    make_user("dev", role="developer")
    runner = FakeRunner(
        deploy_result=ActionResult(
            "failure", 1, "Deploy script failed with exit code 1"
        )
    )
    _enable_actions(app, settings, tmp_path, runner)
    headers = auth_headers(_token(login, "dev"))

    response = client.post(
        "/api/v1/releases/deploy",
        json={"confirm": True},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "failure"
    assert body["exit_code"] == 1
    assert body["target"] == "auto"
    assert body["detail"] == "Deploy script failed with exit code 1"

    events = client.get(
        "/api/v1/audit?action=release.deploy",
        headers=auth_headers(admin_token),
    ).json()
    assert len(events) == 1
    assert events[0]["outcome"] == "failure"
    assert events[0]["target"] == "auto"


def test_developer_rollback_success_records_audit(
    client, app, settings, make_user, login, auth_headers, admin_token, tmp_path
):
    make_user("dev", role="developer")
    runner = FakeRunner()
    _enable_actions(app, settings, tmp_path, runner)
    headers = auth_headers(_token(login, "dev"))

    response = client.post(
        "/api/v1/releases/rollback",
        json={"confirm": True},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["action"] == "rollback"
    assert body["outcome"] == "success"
    assert body["target"] == "standby"
    assert body["detail"] == "Rollback script completed"
    assert runner.calls == [("rollback", None)]

    events = client.get(
        "/api/v1/audit?action=release.rollback",
        headers=auth_headers(admin_token),
    ).json()
    assert len(events) == 1
    assert events[0]["actor"] == "dev"
    assert events[0]["outcome"] == "success"
    assert events[0]["target"] == "standby"


def test_action_runner_exception_is_contained_and_audited(
    client, app, settings, make_user, login, auth_headers, admin_token, tmp_path
):
    make_user("dev", role="developer")
    runner = FakeRunner(error=RuntimeError("secret-marker-should-not-leak"))
    _enable_actions(app, settings, tmp_path, runner)
    headers = auth_headers(_token(login, "dev"))

    response = client.post(
        "/api/v1/releases/deploy", json={"confirm": True}, headers=headers
    )

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "failure"
    assert body["exit_code"] is None
    assert body["detail"] == "Deploy action failed unexpectedly"
    assert "secret-marker" not in response.text

    events = client.get(
        "/api/v1/audit?action=release.deploy",
        headers=auth_headers(admin_token),
    ).json()
    assert len(events) == 1
    assert events[0]["outcome"] == "failure"
    assert events[0]["detail"] == "Deploy action failed unexpectedly"
    assert "secret-marker" not in str(events)


def test_concurrent_action_is_rejected_by_service(
    client, app, settings, make_user, login, auth_headers, tmp_path
):
    class BlockingRunner(FakeRunner):
        def __init__(self) -> None:
            super().__init__()
            self.started = threading.Event()
            self.release = threading.Event()

        def run_deploy(self, version: str | None) -> ActionResult:
            self.started.set()
            assert self.release.wait(timeout=5)
            return super().run_deploy(version)

    make_user("dev", role="developer")
    runner = BlockingRunner()
    service = _enable_actions(app, settings, tmp_path, runner)
    headers = auth_headers(_token(login, "dev"))

    results: list[object] = []
    thread = threading.Thread(
        target=lambda: results.append(service.execute("deploy", version="v1"))
    )
    thread.start()
    try:
        assert runner.started.wait(timeout=2)
        assert service.busy is True
        status_body = client.get("/api/v1/releases/actions", headers=headers).json()
        assert status_body["busy"] is True
        assert status_body["can_deploy"] is False
        assert status_body["can_rollback"] is False
        assert service.execute("rollback") is None
    finally:
        runner.release.set()
        thread.join(timeout=5)

    assert not thread.is_alive()
    assert len(results) == 1
    assert results[0].result.outcome == "success"  # type: ignore[attr-defined]
    assert service.busy is False


def test_busy_endpoint_returns_409(
    client, app, settings, make_user, login, auth_headers, admin_token, monkeypatch, tmp_path
):
    make_user("dev", role="developer")
    service = _enable_actions(app, settings, tmp_path)
    monkeypatch.setattr(service, "execute", lambda *args, **kwargs: None)
    headers = auth_headers(_token(login, "dev"))

    response = client.post(
        "/api/v1/releases/deploy", json={"confirm": True}, headers=headers
    )

    assert response.status_code == 409
    assert response.json() == {
        "detail": "Another release action is already in progress"
    }
    assert (
        client.get(
            "/api/v1/audit?action=release.deploy",
            headers=auth_headers(admin_token),
        ).json()
        == []
    )


def test_missing_script_returns_failure_outcome(
    client, app, settings, make_user, login, auth_headers, admin_token, tmp_path
):
    make_user("dev", role="developer")
    settings.actions_enabled = True
    settings.deploy_script_path = tmp_path / "missing-deploy.sh"
    settings.rollback_script_path = tmp_path / "missing-rollback.sh"
    app.state.action_service = ActionService(settings)
    headers = auth_headers(_token(login, "dev"))

    response = client.post(
        "/api/v1/releases/deploy", json={"confirm": True}, headers=headers
    )

    assert response.status_code == 200
    body = response.json()
    assert body["outcome"] == "failure"
    assert body["exit_code"] is None
    assert body["detail"] == "Deploy script is not available"

    events = client.get(
        "/api/v1/audit?action=release.deploy",
        headers=auth_headers(admin_token),
    ).json()
    assert events[0]["outcome"] == "failure"


def _runner_settings(
    tmp_path: Path,
    script: Path,
    *,
    timeout: int = 5,
) -> Settings:
    return Settings(
        _env_file=None,
        environment="test",
        jwt_secret="s" * 48,
        admin_password="strong-test-password",
        actions_enabled=True,
        deploy_script_path=script,
        rollback_script_path=script,
        action_workdir=tmp_path,
        action_timeout_seconds=timeout,
    )


def test_script_runner_passes_version_and_hides_output(tmp_path):
    capture = tmp_path / "captured-version.txt"
    script = _write_script(
        tmp_path / "deploy.sh",
        "#!/bin/sh\n"
        f"printf '%s' \"${{1:-}}\" > '{capture}'\n"
        "printf 'secret-stdout-marker'\n"
        "printf 'secret-stderr-marker' >&2\n"
        "exit 0\n",
    )
    result = ScriptActionRunner(_runner_settings(tmp_path, script)).run_deploy(
        "v1.2.3"
    )

    assert result == ActionResult("success", 0, "Deploy script completed")
    assert capture.read_text(encoding="utf-8") == "v1.2.3"
    assert "secret" not in result.detail


def test_script_runner_passes_script_inputs_but_not_api_secrets(tmp_path, monkeypatch):
    capture = tmp_path / "env-capture.txt"
    script = _write_script(
        tmp_path / "deploy.sh",
        "#!/bin/sh\n"
        f"printf '%s|%s' \"${{POSTGRES_PASSWORD:-}}\" \"${{FORGEOPS_JWT_SECRET:-missing}}\" > '{capture}'\n"
        "exit 0\n",
    )
    monkeypatch.setenv("POSTGRES_PASSWORD", "db-test-password")
    monkeypatch.setenv("FORGEOPS_JWT_SECRET", "jwt-test-secret")
    result = ScriptActionRunner(_runner_settings(tmp_path, script)).run_deploy(None)

    assert result.outcome == "success"
    assert capture.read_text(encoding="utf-8") == "db-test-password|missing"


def test_script_runner_failure_reports_exit_code_without_output(tmp_path):
    script = _write_script(
        tmp_path / "deploy.sh",
        "#!/bin/sh\n"
        "printf 'secret-stdout-marker'\n"
        "printf 'secret-stderr-marker' >&2\n"
        "exit 7\n",
    )
    result = ScriptActionRunner(_runner_settings(tmp_path, script)).run_deploy(None)

    assert result.outcome == "failure"
    assert result.exit_code == 7
    assert result.detail == "Deploy script failed with exit code 7"
    assert "secret" not in result.detail


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("missing", "Deploy script is not available"),
        ("nonexec", "Deploy script is not executable"),
    ],
)
def test_script_runner_rejects_missing_or_non_executable_script(
    tmp_path, kind, expected
):
    script = tmp_path / "deploy.sh"
    if kind == "nonexec":
        _write_script(script, "#!/bin/sh\nexit 0\n", executable=False)
    result = ScriptActionRunner(_runner_settings(tmp_path, script)).run_deploy(None)

    assert result == ActionResult("failure", None, expected)


def test_script_runner_times_out(tmp_path):
    script = _write_script(tmp_path / "deploy.sh", "#!/bin/sh\nexec sleep 5\n")
    result = ScriptActionRunner(
        _runner_settings(tmp_path, script, timeout=1)
    ).run_deploy(None)

    assert result == ActionResult(
        "failure", None, "Deploy script timed out after 1 seconds"
    )
