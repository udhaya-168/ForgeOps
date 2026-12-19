"""Service adapters used by the health aggregation endpoint."""

from __future__ import annotations

from ..config import Settings
from .alertmanager import AlertmanagerAdapter
from .base import AdapterUnavailable, ProbeResult, ServiceAdapter
from .gitea import GiteaAdapter
from .jenkins import JenkinsAdapter
from .loki import LokiAdapter
from .podman import PodmanAdapter
from .prometheus import PrometheusAdapter

__all__ = [
    "AdapterUnavailable",
    "ProbeResult",
    "ServiceAdapter",
    "build_adapters",
]


def build_adapters(settings: Settings) -> list[ServiceAdapter]:
    """Build one adapter per upstream service, in dashboard order."""

    timeout = settings.request_timeout_seconds
    return [
        GiteaAdapter(settings.gitea_url, token=settings.gitea_token, timeout=timeout),
        JenkinsAdapter(
            settings.jenkins_url,
            user=settings.jenkins_user,
            token=settings.jenkins_token,
            timeout=timeout,
        ),
        PrometheusAdapter(settings.prometheus_url, timeout=timeout),
        LokiAdapter(settings.loki_url, timeout=timeout),
        AlertmanagerAdapter(settings.alertmanager_url, timeout=timeout),
        PodmanAdapter(settings.podman_socket, timeout=timeout),
    ]
