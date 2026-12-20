from __future__ import annotations

import asyncio

import httpx
import pytest

from app.adapters.alertmanager import AlertmanagerAdapter
from app.adapters.base import AdapterUnavailable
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


def test_gitea_summary_counts_repositories():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v1/repos/search"
        assert request.url.params["limit"] == "50"
        return httpx.Response(200, json={"ok": True, "data": [{"id": 1}, {"id": 2}]})

    result = asyncio.run(
        GiteaAdapter("http://gitea", transport=httpx.MockTransport(handler)).summary()
    )

    assert result.status == "up"
    assert result.metrics == {"repositories": 2}


def test_jenkins_summary_counts_failing_and_unstable_jobs():
    payload = {
        "jobs": [
            {"name": "build", "color": "red"},
            {"name": "deploy", "color": "blue"},
            {"name": "scan", "color": "yellow"},
            {"name": "test", "color": "red_anime"},
        ]
    }

    result = asyncio.run(
        JenkinsAdapter(
            "http://jenkins",
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=payload)),
        ).summary()
    )

    assert result.metrics == {"jobs": 4, "failing": 2, "unstable": 1}


def test_prometheus_summary_reads_scalar_queries():
    values = {
        "sum(up)": "11",
        "count(up)": "11",
        'sum(ALERTS{alertstate="firing"})': "0",
    }

    def handler(request: httpx.Request) -> httpx.Response:
        query = request.url.params["query"]
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {"result": [{"metric": {}, "value": [0, values[query]]}]},
            },
        )

    result = asyncio.run(
        PrometheusAdapter(
            "http://prometheus", transport=httpx.MockTransport(handler)
        ).summary()
    )

    assert result.metrics == {
        "targets_up": 11,
        "targets_total": 11,
        "firing_alerts": 0,
    }


def test_loki_summary_counts_log_lines():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["query"] == 'sum(count_over_time({job=~".+"}[1h]))'
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {"result": [{"metric": {}, "value": [0, "3552"]}]},
            },
        )

    result = asyncio.run(
        LokiAdapter("http://loki", transport=httpx.MockTransport(handler)).summary()
    )

    assert result.metrics == {"log_lines_last_hour": 3552}


def test_alertmanager_summary_counts_active_alerts():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.params["active"] == "true"
        assert request.url.params["silenced"] == "false"
        return httpx.Response(200, json=[{"labels": {}}, {"labels": {}}])

    result = asyncio.run(
        AlertmanagerAdapter(
            "http://alertmanager", transport=httpx.MockTransport(handler)
        ).summary()
    )

    assert result.metrics == {"active_alerts": 2}


def test_podman_summary_counts_running_containers(tmp_path):
    socket_path = tmp_path / "podman.sock"
    socket_path.touch()

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v4.0.0/libpod/containers/json"
        assert request.url.params["all"] == "true"
        return httpx.Response(
            200,
            json=[
                {"State": "running"},
                {"State": "exited"},
                {"State": "running"},
            ],
        )

    result = asyncio.run(
        PodmanAdapter(socket_path, transport=httpx.MockTransport(handler)).summary()
    )

    assert result.metrics == {"containers_total": 3, "containers_running": 2}


def test_summary_failure_is_isolated():
    transport = httpx.MockTransport(lambda request: httpx.Response(500, text="boom"))

    result = asyncio.run(LokiAdapter("http://loki", transport=transport).summary())

    assert result.status == "down"
    assert result.metrics == {}
    assert result.detail == "HTTP 500"


def test_podman_list_images_sanitizes_and_counts_usage(tmp_path):
    socket_path = tmp_path / "podman.sock"
    socket_path.touch()
    image_a = "a" * 64
    image_b = "b" * 64
    image_c = "c" * 64

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v4.0.0/libpod/images/json":
            return httpx.Response(
                200,
                json=[
                    {
                        "Id": f"sha256:{image_a}",
                        "RepoTags": ["localhost/forgeops-task-api:0.1.0"],
                        "Created": 1766140000,
                        "Size": 157286400,
                        "Labels": {"secret": "never-return-this"},
                        "History": [{"CreatedBy": "secret-build-argument"}],
                    },
                    {
                        "Id": f"sha256:{image_b}",
                        "RepoTags": None,
                        "Created": "invalid",
                        "Size": -5,
                    },
                    {
                        "Id": f"sha256:{image_c}",
                        "RepoTags": ["localhost/other:latest"],
                        "Created": 1766140001,
                        "Size": 10,
                    },
                ],
            )
        assert request.url.path == "/v4.0.0/libpod/containers/json"
        assert request.url.params["all"] == "true"
        return httpx.Response(
            200,
            json=[
                {"ImageID": f"sha256:{image_a}"},
                {"Image": "localhost/forgeops-task-api:0.1.0"},
                {"ImageID": f"sha256:{image_a}"},
                {"ImageID": f"sha256:{image_b}"},
            ],
        )

    adapter = PodmanAdapter(
        socket_path, transport=httpx.MockTransport(handler)
    )
    images = asyncio.run(adapter.list_images())

    assert [image["id"] for image in images] == [
        image_a[:12],
        image_c[:12],
        image_b[:12],
    ]
    assert images[0] == {
        "id": image_a[:12],
        "tags": ["localhost/forgeops-task-api:0.1.0"],
        "created": 1766140000,
        "size_bytes": 157286400,
        "containers": 3,
        "in_use": True,
    }
    assert images[1]["containers"] == 0
    assert images[1]["in_use"] is False
    assert images[2] == {
        "id": image_b[:12],
        "tags": [],
        "created": None,
        "size_bytes": 0,
        "containers": 1,
        "in_use": True,
    }
    assert "Labels" not in images[0]
    assert "History" not in images[0]


def test_podman_list_images_requires_socket(tmp_path):
    adapter = PodmanAdapter(
        tmp_path / "missing.sock",
        transport=httpx.MockTransport(lambda request: httpx.Response(200, json=[])),
    )

    with pytest.raises(AdapterUnavailable, match="socket not found"):
        asyncio.run(adapter.list_images())
