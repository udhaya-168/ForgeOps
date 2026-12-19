"""FastAPI application factory and HTTP middleware."""

from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from . import __version__
from .config import Settings, get_settings
from .db import connect, count_users, init_db, seed_admin
from .routers import alerts, audit, auth, containers, health, infrastructure, logs, monitoring, pipelines, source_control, summary, users
from .security import LoginThrottle

logger = logging.getLogger("forgeops.platform_api")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    if settings.ensure_runtime_secret():
        logger.warning(
            "FORGEOPS_JWT_SECRET is not set; using an ephemeral secret. "
            "Tokens will be invalid after restart. Set it for persistent sessions."
        )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        connection = connect(settings.database_path)
        try:
            init_db(connection)
            if seed_admin(connection, settings):
                logger.info("Seeded administrator %r", settings.admin_username)
            if count_users(connection) == 0:
                logger.warning(
                    "No users configured. Set FORGEOPS_ADMIN_PASSWORD to seed an administrator."
                )
        finally:
            connection.close()

        logger.info(
            "Platform API ready on http://%s:%s (environment=%s)",
            settings.host,
            settings.port,
            settings.environment,
        )
        yield

    app = FastAPI(
        title=settings.app_name,
        version=__version__,
        description="Aggregates Gitea, Jenkins, Prometheus, Loki, Alertmanager and Podman for the ForgeOps portal.",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url=None,
        openapi_url="/openapi.json",
    )
    app.state.settings = settings
    app.state.login_throttle = LoginThrottle(
        settings.login_max_failures, settings.login_window_seconds
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or secrets.token_hex(8)
        started = perf_counter()
        response = await call_next(request)

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cache-Control"] = "no-store"

        logger.info(
            "%s %s -> %s %.1fms",
            request.method,
            request.url.path,
            response.status_code,
            (perf_counter() - started) * 1000,
        )
        return response

    app.include_router(auth.router)
    app.include_router(health.router)
    app.include_router(summary.router)
    app.include_router(alerts.router)
    app.include_router(monitoring.router)
    app.include_router(source_control.router)
    app.include_router(pipelines.router)
    app.include_router(logs.router)
    app.include_router(containers.router)
    app.include_router(infrastructure.router)
    app.include_router(audit.router)
    app.include_router(users.router)

    @app.get("/", tags=["meta"])
    def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "liveness": "/healthz",
        }

    @app.get("/healthz", tags=["meta"])
    def liveness() -> dict[str, str]:
        """Unauthenticated liveness probe for Nginx or a future container healthcheck."""

        return {"status": "ok"}

    return app


app = create_app()
