"""Runtime configuration for the ForgeOps platform API.

Every value can be overridden with a ``FORGEOPS_``-prefixed environment
variable or an entry in ``apps/platform-api/.env`` (which is git-ignored).
"""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_PODMAN_SOCKET = Path(f"/run/user/{os.getuid()}/podman/podman.sock")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="FORGEOPS_",
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Application
    app_name: str = "ForgeOps Platform API"
    environment: str = "development"
    host: str = "127.0.0.1"
    port: int = 8090

    # Persistence
    database_path: Path = BASE_DIR / "data" / "platform.db"

    # Authentication
    jwt_secret: str = ""
    jwt_issuer: str = "forgeops-platform-api"
    jwt_audience: str = "forgeops-portal"
    token_ttl_minutes: int = 480
    password_iterations: int = 600_000
    admin_username: str = "admin"
    admin_password: str = ""
    login_max_failures: int = 5
    login_window_seconds: int = 300

    # Browser access (Vite dev server by default)
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173"

    # Service adapters
    request_timeout_seconds: float = 3.0
    gitea_url: str = "http://127.0.0.1:3001"
    gitea_token: str = ""
    jenkins_url: str = "http://127.0.0.1:8082"
    jenkins_user: str = ""
    jenkins_token: str = ""
    prometheus_url: str = "http://127.0.0.1:9090"
    loki_url: str = "http://127.0.0.1:3100"
    alertmanager_url: str = "http://127.0.0.1:9093"
    podman_socket: Path = DEFAULT_PODMAN_SOCKET

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def ensure_runtime_secret(self) -> bool:
        """Validate or create the JWT signing secret.

        Returns ``True`` when an ephemeral secret was generated. Production
        deployments must provide ``FORGEOPS_JWT_SECRET`` so tokens survive a
        restart and are not signed with a throwaway key.
        """

        if self.jwt_secret:
            if len(self.jwt_secret) < 32:
                raise RuntimeError("FORGEOPS_JWT_SECRET must be at least 32 characters long")
            return False

        if self.environment == "production":
            raise RuntimeError("FORGEOPS_JWT_SECRET is required when FORGEOPS_ENVIRONMENT=production")

        self.jwt_secret = secrets.token_urlsafe(48)
        return True


@lru_cache
def get_settings() -> Settings:
    return Settings()
