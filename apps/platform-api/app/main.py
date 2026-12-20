"""FastAPI application factory and HTTP middleware."""

from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .actions import ActionService
from .config import Settings, get_settings
from .db import Database
from .repositories import UserRepository
from .routers import (
    ai_settings,
    alerts,
    audit,
    auth,
    backup,
    containers,
    health,
    infrastructure,
    intelligence,
    logs,
    monitoring,
    pipelines,
    projects,
    registry,
    release_actions,
    release_passports,
    releases,
    restic_backup,
    security,
    security_supply_chain,
    self_service,
    settings as settings_router,
    source_control,
    summary,
    users,
)
from .security import LoginThrottle

logger = logging.getLogger("forgeops.platform_api")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    settings.validate_security()
    database = Database(settings)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        applied = database.migrate()
        if applied:
            logger.info(
                "Applied %d database migration(s): %s",
                len(applied),
                ", ".join(applied),
            )

        connection = database.connect()
        try:
            users_repository = UserRepository(connection)
            if users_repository.seed_admin(settings):
                logger.info("Seeded administrator %r", settings.admin_username)
            if users_repository.count() == 0:
                logger.warning(
                    "No users configured. Set FORGEOPS_ADMIN_PASSWORD to seed an administrator."
                )
        finally:
            connection.close()

        logger.info(
            "Platform API ready on http://%s:%s (environment=%s, database=%s)",
            settings.host,
            settings.port,
            settings.environment,
            database.dialect,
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
    app.state.database = database
    app.state.login_throttle = LoginThrottle(
        settings.login_max_failures, settings.login_window_seconds
    )
    app.state.action_service = ActionService(settings)
    # Tests inject an httpx transport here; production uses the default.
    app.state.ai_transport = None
    app.state.registry_transport = None

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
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
    app.include_router(registry.router)
    app.include_router(releases.router)
    app.include_router(release_actions.router)
    app.include_router(release_passports.router)
    app.include_router(restic_backup.router)
    app.include_router(security.router)
    app.include_router(security_supply_chain.router)
    app.include_router(backup.router)
    app.include_router(settings_router.router)
    app.include_router(ai_settings.router)
    app.include_router(projects.router)
    app.include_router(self_service.router)
    app.include_router(infrastructure.router)
    app.include_router(intelligence.router)
    app.include_router(audit.router)
    app.include_router(users.router)

    @app.get("/", tags=["meta"])
    def root() -> dict[str, str]:
        return {
            "service": settings.app_name,
            "version": __version__,
            "docs": "/docs",
            "liveness": "/healthz",
            "readiness": "/readyz",
        }

    @app.get("/healthz", tags=["meta"])
    def liveness() -> dict[str, str]:
        """Unauthenticated liveness probe for Nginx or a future container healthcheck."""

        return {"status": "ok"}

    @app.get("/readyz", tags=["meta"])
    def readiness() -> JSONResponse:
        """Readiness probe that verifies database connectivity."""

        try:
            database.ping()
        except Exception as exc:
            logger.warning(
                "Readiness check failed: %s", exc.__class__.__name__
            )
            return JSONResponse(
                status_code=503,
                content={"status": "not_ready", "database": database.dialect},
            )
        return JSONResponse(
            status_code=200,
            content={"status": "ready", "database": database.dialect},
        )

    return app
