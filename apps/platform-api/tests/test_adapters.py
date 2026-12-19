from __future__ import annotations

import asyncio

import httpx

from app.adapters.alertmanager import AlertmanagerAdapter
from app.adapters.gitea import GiteaAdapter
from app.adapters.jenkins import JenkinsAdapter
from app.adapters.loki import LokiAdapter
from app.adapters.podman import PodmanAdapter
from app.adapters.prometheus import PrometheusAdapter


def run(adapter):
    return asyncio.run(adapter.check())


def test_gitea_reports_version_and_sends_token():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/version"
        assert request.headers["authorization"] == "token secret-token"
        return httpx.Response(200, json={"version": "1.22.6"})

    result = run(GiteaAdapter("http://gitea", token="secret-token", transport=httpx.MockTransport(handler)))

    assert result.status == "up"
    assert result.version == "1.22.6"
    assert result.latency_ms is not None


def test_jenkins_reports_header_version_with_basic_auth():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"].startswith("Basic ")
        return httpx.Response(200, headers={"X-Jenkins": "2.452.3"}, text="login")

    result = run(
        JenkinsAdapter(
            "http://jenkins",
            user="ci-user",
            token="api-token",
            transport=httpx.MockTransport(handler),
        )
    )

    assert result.status == "up"
    assert result.version == "2.452.3"
    assert result.detail == "authenticated"


def test_prometheus_server_error_is_down():
    transport = httpx.MockTransport(lambda request: httpx.Response(500, text="boom"))

    result = run(PrometheusAdapter("http://prometheus", transport=transport))

    assert result.status == "down"
    assert result.detail == "HTTP 500"


def test_alertmanager_client_error_is_degraded():
    transport = httpx.MockTransport(lambda request: httpx.Response(403, text="forbidden"))

    result = run(AlertmanagerAdapter("http://alertmanager", transport=transport))

    assert result.status == "degraded"
    assert result.detail == "HTTP 403"


def test_timeout_is_reported_as_down():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    result = run(LokiAdapter("http://loki", timeout=0.5, transport=httpx.MockTransport(handler)))

    assert result.status == "down"
    assert result.detail == "timed out after 0.5s"


def test_podman_parses_the_engine_component(tmp_path):
    socket_path = tmp_path / "podman.sock"
    socket_path.touch()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v4.0.0/libpod/version"
        return httpx.Response(
            200,
            json={
                "Components": [
                    {"Name": "Podman Engine", "Version": "3.4.4"},
                    {"Name": "Conmon", "Version": "2.0.24"},
                ]
            },
        )

    result = run(PodmanAdapter(socket_path, transport=httpx.MockTransport(handler)))

    assert result.status == "up"
    assert result.version == "3.4.4"


def test_podman_without_socket_is_down(tmp_path):
    result = run(
        PodmanAdapter(
            tmp_path / "missing.sock",
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json={})),
        )
    )

    assert result.status == "down"
    assert "socket not found" in result.detail
