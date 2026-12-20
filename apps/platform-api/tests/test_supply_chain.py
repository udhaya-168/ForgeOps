from __future__ import annotations

import json
from pathlib import Path

from app.services.supply_chain import ToolFailed, ToolUnavailable, run_tool

SBOM_DOC = {"spdxVersion": "SPDX-2.3", "packages": [{"name": "a"}, {"name": "b"}]}


def write_tool(path: Path, body: str) -> Path:
    path.write_text("#!/bin/sh\n" + body + "\n")
    path.chmod(0o755)
    return path


def test_run_tool_never_uses_a_shell(tmp_path):
    tool = write_tool(tmp_path / "fake", 'echo "$1"')
    result = run_tool([str(tool), "hello; rm -rf /"])
    assert result.stdout.strip() == "hello; rm -rf /"


def test_run_tool_reports_missing_binary():
    try:
        run_tool(["/nonexistent/tool"])
    except ToolUnavailable as exc:
        assert "not installed" in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ToolUnavailable")


def test_run_tool_reports_failure_without_output(tmp_path):
    tool = write_tool(tmp_path / "fake", "echo secret-output >&2; exit 3")
    try:
        run_tool([str(tool)])
    except ToolFailed as exc:
        assert "exited with status 3" in str(exc)
        assert "secret-output" not in str(exc)
    else:  # pragma: no cover
        raise AssertionError("expected ToolFailed")


def test_tools_status_and_sbom_require_tool(client, admin_token, auth_headers, settings):
    headers = auth_headers(admin_token)
    settings.syft_path = "/nonexistent/syft"
    settings.cosign_path = "/nonexistent/cosign"
    settings.cosign_public_key_path = None

    tools = client.get("/api/v1/security/tools", headers=headers)
    assert tools.status_code == 200
    assert {tool["name"]: tool["available"] for tool in tools.json()} == {
        "Syft": False,
        "Cosign": False,
        "Cosign public key": False,
    }

    response = client.post(
        "/api/v1/security/sbom", json={"image": "localhost/app:1"}, headers=headers
    )
    assert response.status_code == 503
    assert "not installed" in response.json()["detail"]
    assert client.get("/api/v1/security/artifacts", headers=headers).json() == []


def test_sbom_is_generated_stored_and_listed(
    client, admin_token, auth_headers, settings, tmp_path
):
    tool = write_tool(
        tmp_path / "syft",
        "cat <<'JSON'\n" + json.dumps(SBOM_DOC) + "\nJSON",
    )
    settings.syft_path = str(tool)
    headers = auth_headers(admin_token)

    response = client.post(
        "/api/v1/security/sbom", json={"image": "localhost/app:1"}, headers=headers
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["kind"] == "sbom"
    assert body["detail"] == "2 packages"
    assert body["size_bytes"] > 0

    listed = client.get("/api/v1/security/artifacts", headers=headers)
    assert [artifact["image"] for artifact in listed.json()] == ["localhost/app:1"]


def test_sbom_failure_is_sanitized(
    client, admin_token, auth_headers, settings, tmp_path
):
    tool = write_tool(tmp_path / "syft", "echo top-secret >&2; exit 2")
    settings.syft_path = str(tool)

    response = client.post(
        "/api/v1/security/sbom",
        json={"image": "localhost/app:1"},
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 502
    assert "exited with status 2" in response.json()["detail"]
    assert "top-secret" not in response.text


def test_signature_verification_paths(
    client, admin_token, auth_headers, settings, tmp_path
):
    headers = auth_headers(admin_token)
    settings.cosign_public_key_path = None
    assert (
        client.post(
            "/api/v1/security/verify-signature",
            json={"image": "localhost/app:1"},
            headers=headers,
        ).status_code
        == 409
    )

    public_key = tmp_path / "cosign.pub"
    public_key.write_text("public-key")
    settings.cosign_public_key_path = public_key
    settings.cosign_path = "/nonexistent/cosign"
    assert (
        client.post(
            "/api/v1/security/verify-signature",
            json={"image": "localhost/app:1"},
            headers=headers,
        ).status_code
        == 503
    )

    settings.cosign_path = str(write_tool(tmp_path / "cosign", "exit 0"))
    verified = client.post(
        "/api/v1/security/verify-signature",
        json={"image": "localhost/app:1"},
        headers=headers,
    )
    assert verified.status_code == 200
    assert verified.json()["verified"] is True
    assert verified.json()["key"] == "cosign.pub"

    settings.cosign_path = str(write_tool(tmp_path / "cosign-bad", "exit 1"))
    failed = client.post(
        "/api/v1/security/verify-signature",
        json={"image": "localhost/app:1"},
        headers=headers,
    )
    assert failed.status_code == 502


def create_passport(client, headers):
    response = client.post(
        "/api/v1/releases/passports",
        json={"version": "v0.5.0", "image": "localhost/app:0.5.0"},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_passport_evaluation_is_idempotent(
    client, admin_token, auth_headers, make_user, login
):
    headers = auth_headers(admin_token)
    passport_id = create_passport(client, headers)

    first = client.post(
        f"/api/v1/security/passports/{passport_id}/evaluate", headers=headers
    )
    assert first.status_code == 200, first.text
    assert len(first.json()) == 10
    assert {finding["severity"] for finding in first.json()} >= {"critical", "high"}
    assert any(finding["kind"] == "security_scan" for finding in first.json())

    second = client.post(
        f"/api/v1/security/passports/{passport_id}/evaluate", headers=headers
    )
    assert len(second.json()) == 10
    assert client.get(
        "/api/v1/security/findings?status=open", headers=headers
    ).json()[0]["status"] == "open"

    make_user("viewer-user", role="viewer")
    viewer = auth_headers(
        login("viewer-user", "test-viewer-password").json()["access_token"]
    )
    assert client.get("/api/v1/security/findings", headers=viewer).status_code == 200


def test_findings_require_auth_and_remediation(
    client, admin_token, auth_headers, make_user, login
):
    assert client.get("/api/v1/security/findings").status_code == 401

    headers = auth_headers(admin_token)
    passport_id = create_passport(client, headers)
    finding_id = client.post(
        f"/api/v1/security/passports/{passport_id}/evaluate", headers=headers
    ).json()[0]["id"]

    make_user("viewer-user", role="viewer")
    viewer = auth_headers(
        login("viewer-user", "test-viewer-password").json()["access_token"]
    )
    assert (
        client.patch(
            f"/api/v1/security/findings/{finding_id}",
            json={"status": "remediated", "note": "fixed"},
            headers=viewer,
        ).status_code
        == 403
    )

    resolved = client.patch(
        f"/api/v1/security/findings/{finding_id}",
        json={"status": "remediated", "note": "upgraded package"},
        headers=headers,
    )
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "remediated"
    assert resolved.json()["resolved_by"] == "admin"

    again = client.patch(
        f"/api/v1/security/findings/{finding_id}",
        json={"status": "accepted"},
        headers=headers,
    )
    assert again.status_code == 409

    audit = client.get("/api/v1/audit?action=security.finding.resolve", headers=headers)
    assert len(audit.json()) == 1
