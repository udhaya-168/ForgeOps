"""Base class for upstream service adapters.

Adapters translate a service-specific health probe into a uniform
``ServiceHealth`` result. A broken upstream must never raise through the API:
every failure becomes ``degraded`` or ``down`` with a short reason.
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from dataclasses import dataclass
from time import perf_counter

import httpx

from ..models import ServiceHealth, SummarySection

logger = logging.getLogger(__name__)


class AdapterUnavailable(Exception):
    """Raised when an adapter cannot even attempt a probe."""


@dataclass(frozen=True)
class ProbeResult:
    version: str | None = None
    detail: str | None = None


class ServiceAdapter(ABC):
    name: str = "unknown"

    def __init__(
        self,
        base_url: str,
        *,
        timeout: float = 3.0,
        transport: httpx.AsyncBaseTransport | None = None,
        headers: dict[str, str] | None = None,
        auth: tuple[str, str] | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._transport = transport
        self._headers = headers or {}
        self._auth = auth

    def _validate(self) -> None:
        """Optional pre-flight check, e.g. a unix socket must exist."""

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self._base_url,
            timeout=self._timeout,
            transport=self._transport,
            headers=self._headers,
            auth=self._auth,
            follow_redirects=True,
        )

    @abstractmethod
    async def _probe(self, client: httpx.AsyncClient) -> ProbeResult:
        """Perform the actual request and return version/detail."""

    @abstractmethod
    async def _summarize(
        self, client: httpx.AsyncClient
    ) -> tuple[dict[str, int], str | None]:
        """Return headline metrics and an honest description of their scope."""

    def _result(
        self,
        status: str,
        started: float,
        *,
        version: str | None = None,
        detail: str | None = None,
    ) -> ServiceHealth:
        return ServiceHealth(
            name=self.name,
            status=status,  # type: ignore[arg-type]
            latency_ms=round((perf_counter() - started) * 1000),
            version=version,
            detail=detail,
        )

    async def check(self) -> ServiceHealth:
        started = perf_counter()
        try:
            self._validate()
            async with self._client() as client:
                result = await self._probe(client)
        except AdapterUnavailable as exc:
            return self._result("down", started, detail=str(exc))
        except httpx.TimeoutException:
            return self._result(
                "down", started, detail=f"timed out after {self._timeout:g}s"
            )
        except httpx.HTTPStatusError as exc:
            state = "degraded" if exc.response.status_code < 500 else "down"
            return self._result(
                state, started, detail=f"HTTP {exc.response.status_code}"
            )
        except httpx.HTTPError as exc:
            return self._result(
                "down", started, detail=f"connection failed ({type(exc).__name__})"
            )
        except Exception:  # pragma: no cover - defensive isolation
            logger.exception("%s adapter failed unexpectedly", self.name)
            return self._result("down", started, detail="unexpected adapter error")

        return self._result(
            "up", started, version=result.version, detail=result.detail
        )

    async def summary(self) -> SummarySection:
        """Collect headline metrics, degrading safely like ``check()``."""

        started = perf_counter()
        try:
            self._validate()
            async with self._client() as client:
                metrics, detail = await self._summarize(client)
        except AdapterUnavailable as exc:
            return SummarySection(
                name=self.name,
                status="down",
                latency_ms=round((perf_counter() - started) * 1000),
                detail=str(exc),
            )
        except httpx.TimeoutException:
            return SummarySection(
                name=self.name,
                status="down",
                latency_ms=round((perf_counter() - started) * 1000),
                detail=f"timed out after {self._timeout:g}s",
            )
        except httpx.HTTPStatusError as exc:
            state = "degraded" if exc.response.status_code < 500 else "down"
            return SummarySection(
                name=self.name,
                status=state,
                latency_ms=round((perf_counter() - started) * 1000),
                detail=f"HTTP {exc.response.status_code}",
            )
        except httpx.HTTPError as exc:
            return SummarySection(
                name=self.name,
                status="down",
                latency_ms=round((perf_counter() - started) * 1000),
                detail=f"connection failed ({type(exc).__name__})",
            )
        except Exception:  # pragma: no cover - defensive isolation
            logger.exception("%s summary failed unexpectedly", self.name)
            return SummarySection(
                name=self.name,
                status="down",
                latency_ms=round((perf_counter() - started) * 1000),
                detail="unexpected adapter error",
            )

        return SummarySection(
            name=self.name,
            status="up",
            latency_ms=round((perf_counter() - started) * 1000),
            metrics=metrics,
            detail=detail,
        )
