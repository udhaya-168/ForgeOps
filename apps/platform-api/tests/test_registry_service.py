from __future__ import annotations

import asyncio
import json

import httpx
import pytest

from app.adapters.registry import (
    RegistryAdapter,
    RegistryConflict,
    RegistryNotFound,
    RegistryUnavailable,
)

REPO = "forgeops/task-api"
TARGET = "forgeops/prod-api"

MANIFEST = {
    "schemaVersion": 2,
    "config": {"digest": "sha256:cfg"},
    "layers": [{"size": 100}, {"size": 50}],
}


def run(coro):
    return asyncio.run(coro)


def handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/v2/_catalog":
        return httpx.Response(200, json={"repositories": [REPO]})
    if path == f"/v2/{REPO}/tags/list":
        return httpx.Response(200, json={"name": REPO, "tags": ["ci-2", "ci-1"]})
    if path == f"/v2/{REPO}/manifests/ci-2":
        if request.method == "GET":
            return httpx.Response(
                200,
                content=json.dumps(MANIFEST).encode(),
                headers={
                    "Docker-Content-Digest": "sha256:aaa",
                    "Content-Type": "application/vnd.docker.distribution.manifest.v2+json",
                },
            )
    if path == f"/v2/{REPO}/blobs/sha256:cfg":
        return httpx.Response(200, json={"created": "2026-12-20T00:00:00Z"})
    if path == f"/v2/{TARGET}/blobs/uploads/":
        assert request.url.params["mount"] == "sha256:cfg"
        assert request.url.params["from"] == REPO
        return httpx.Response(201)
    if path == f"/v2/{TARGET}/manifests/stable":
        if request.method == "HEAD":
            return httpx.Response(404)
        if request.method == "PUT":
            return httpx.Response(201, headers={"Docker-Content-Digest": "sha256:aaa"})
    return httpx.Response(404)


def make_adapter() -> RegistryAdapter:
    return RegistryAdapter(
        "http://registry", transport=httpx.MockTransport(handler)
    )


def test_repositories_and_tags_are_sorted():
    adapter = make_adapter()

    assert run(adapter.repositories()) == [REPO]
    assert run(adapter.tags(REPO)) == ["ci-1", "ci-2"]


def test_manifest_metadata_includes_digest_layers_and_created():
    metadata = run(make_adapter().manifest(REPO, "ci-2"))

    assert metadata["digest"] == "sha256:aaa"
    assert metadata["layers"] == 2
    assert metadata["layer_bytes"] == 150
    assert metadata["created"] == "2026-12-20T00:00:00Z"
    assert metadata["media_type"].startswith("application/vnd.docker")


def test_missing_manifest_raises_not_found():
    with pytest.raises(RegistryNotFound):
        run(make_adapter().manifest(REPO, "does-not-exist"))


def test_promotion_copies_the_manifest():
    result = run(
        make_adapter().promote(
            source_repository=REPO,
            source_tag="ci-2",
            target_repository=TARGET,
            target_tag="stable",
        )
    )

    assert result["source"] == f"{REPO}:ci-2"
    assert result["target"] == f"{TARGET}:stable"
    assert result["digest"] == "sha256:aaa"


def test_promotion_refuses_existing_target_without_overwrite():
    def existing_target(request: httpx.Request) -> httpx.Response:
        if request.method == "HEAD":
            return httpx.Response(200)
        return handler(request)

    adapter = RegistryAdapter(
        "http://registry", transport=httpx.MockTransport(existing_target)
    )

    with pytest.raises(RegistryConflict):
        run(
            adapter.promote(
                source_repository=REPO,
                source_tag="ci-2",
                target_repository=TARGET,
                target_tag="stable",
            )
        )


def test_timeout_is_reported_as_unavailable():
    def timeout(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    adapter = RegistryAdapter(
        "http://registry", timeout=0.5, transport=httpx.MockTransport(timeout)
    )

    with pytest.raises(RegistryUnavailable) as excinfo:
        run(adapter.repositories())

    assert "0.5s" in str(excinfo.value)


def cleanup_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path == "/v2/_catalog":
        return httpx.Response(200, json={"repositories": [REPO]})
    if path == f"/v2/{REPO}/tags/list":
        return httpx.Response(200, json={"name": REPO, "tags": ["ci-1", "ci-2"]})
    for tag, created, digest in (
        ("ci-1", "2026-12-19T00:00:00Z", "sha256:old"),
        ("ci-2", "2026-12-20T00:00:00Z", "sha256:new"),
    ):
        if path == f"/v2/{REPO}/manifests/{tag}":
            body = {**MANIFEST, "config": {"digest": f"sha256:cfg-{tag}"}}
            return httpx.Response(
                200,
                content=json.dumps(body).encode(),
                headers={
                    "Docker-Content-Digest": digest,
                    "Content-Type": "application/vnd.docker.distribution.manifest.v2+json",
                },
            )
        if path == f"/v2/{REPO}/blobs/sha256:cfg-{tag}":
            return httpx.Response(200, json={"created": created})
    return httpx.Response(404)


def test_registry_routes_require_authentication(client):
    assert client.get("/api/v1/registry/repositories").status_code == 401
    assert client.get("/api/v1/registry/cleanup-proposals").status_code == 401
    assert (
        client.post(
            "/api/v1/registry/promotions",
            json={
                "source_repository": REPO,
                "source_tag": "ci-2",
                "target_repository": TARGET,
                "target_tag": "stable",
            },
        ).status_code
        == 401
    )


def test_registry_catalog_and_manifest_for_viewer(
    client, make_user, login, auth_headers, app
):
    make_user("viewer-user", role="viewer")
    headers = auth_headers(
        login("viewer-user", "test-viewer-password").json()["access_token"]
    )
    app.state.registry_transport = httpx.MockTransport(handler)

    catalog = client.get("/api/v1/registry/repositories", headers=headers)
    assert catalog.status_code == 200
    assert catalog.json() == [REPO]

    tags = client.get(f"/api/v1/registry/repositories/{REPO}/tags", headers=headers)
    assert tags.status_code == 200
    assert tags.json()["tags"] == ["ci-1", "ci-2"]

    manifest = client.get(
        f"/api/v1/registry/repositories/{REPO}/tags/ci-2", headers=headers
    )
    assert manifest.status_code == 200
    assert manifest.json()["digest"] == "sha256:aaa"

    missing = client.get(
        f"/api/v1/registry/repositories/{REPO}/tags/missing", headers=headers
    )
    assert missing.status_code == 404


def test_promotion_is_developer_only_and_audited(
    client, make_user, login, auth_headers, app
):
    make_user("viewer-user", role="viewer")
    make_user("dev-user", role="developer")
    viewer = auth_headers(
        login("viewer-user", "test-viewer-password").json()["access_token"]
    )
    developer = auth_headers(
        login("dev-user", "test-viewer-password").json()["access_token"]
    )
    app.state.registry_transport = httpx.MockTransport(handler)
    payload = {
        "source_repository": REPO,
        "source_tag": "ci-2",
        "target_repository": TARGET,
        "target_tag": "stable",
    }

    assert client.post("/api/v1/registry/promotions", json=payload, headers=viewer).status_code == 403

    promoted = client.post(
        "/api/v1/registry/promotions", json=payload, headers=developer
    )
    assert promoted.status_code == 200, promoted.text
    assert promoted.json()["target"] == f"{TARGET}:stable"

    connection = app.state.database.connect()
    try:
        audited = connection.execute(
            "SELECT outcome FROM audit_events WHERE action = 'registry.promote' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    finally:
        connection.close()
    assert audited["outcome"] == "success"


def test_cleanup_proposals_never_delete(
    client, admin_token, auth_headers, app, settings, tmp_path
):
    settings.podman_socket = tmp_path / "missing.sock"
    app.state.registry_transport = httpx.MockTransport(cleanup_handler)

    response = client.get(
        "/api/v1/registry/cleanup-proposals", headers=auth_headers(admin_token)
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["images_available"] is False
    assert body["note"].startswith("Proposals only")
    assert [item["tag"] for item in body["proposed"]] == ["ci-1"]
    assert body["proposed"][0]["newer_tag"] == "ci-2"
