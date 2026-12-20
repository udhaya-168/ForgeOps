"""Runtime configuration for the ForgeOps platform API.

Every value can be overridden with a ``FORGEOPS_``-prefixed environment
variable or an entry in ``apps/platform-api/.env`` (which is git-ignored).
"""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent

DEFAULT_PODMAN_SOCKET = Path(f"/run/user/{os.getuid()}/podman/podman.sock")

WEAK_CREDENTIALS = frozenset(
    {
        "admin",
        "change-me-locally",
        "local-dev-password",
        "password",
        "replace-with-a-strong-password",
        "replace-with-at-least-32-random-characters",
    }
)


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
    database_url: str = ""
    database_connect_timeout_seconds: int = 5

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
    registry_url: str = "http://127.0.0.1:5000"
    podman_socket: Path = DEFAULT_PODMAN_SOCKET

    # Local release metadata (read-only files; mounted in the container)
    release_log_path: Path = BASE_DIR.parent.parent / "deployment" / "releases.log"
    nginx_config_path: Path = (
        BASE_DIR.parent.parent / "containers" / "nginx" / "nginx.conf"
    )

    # Local security scan metadata and backup inventory (read-only)
    security_dir: Path = BASE_DIR.parent.parent / "security"
    backup_root: Path = BASE_DIR.parent.parent / "backups"

    # AI providers use external APIs only (no local models). API keys are
    # encrypted with a key derived from ai_encryption_secret when set,
    # otherwise from the mandatory JWT secret.
    ai_encryption_secret: str = ""
    ai_request_timeout_seconds: int = Field(default=30, ge=1, le=120)

    # Supply-chain tooling (external binaries; absent tools are reported,
    # never faked).
    syft_path: str = "syft"
    cosign_path: str = "cosign"
    cosign_public_key_path: Path | None = None
    tool_timeout_seconds: int = Field(default=60, ge=5, le=600)

    # Restic backup and recovery (external binary; never simulated)
    restic_path: str = "restic"
    restic_repository: str = ""
    restic_password_file: Path | None = None
    restic_backup_paths: str = ""
    restic_restore_root: Path = BASE_DIR / "data" / "restore"

    @property
    def restic_backup_path_list(self) -> list[str]:
        return [
            item.strip()
            for item in self.restic_backup_paths.split(",")
            if item.strip()
        ]

    # Guarded release actions. Disabled by default; intended for a host-run API
    # with access to the repository scripts and rootless Podman.
    actions_enabled: bool = False
    deploy_script_path: Path = BASE_DIR.parent.parent / "scripts" / "deploy.sh"
    rollback_script_path: Path = BASE_DIR.parent.parent / "scripts" / "rollback.sh"
    action_workdir: Path = BASE_DIR.parent.parent
    action_timeout_seconds: int = Field(default=300, ge=1, le=3600)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def validate_security(self) -> None:
        """Reject missing, short or placeholder credentials at startup.

        Both the JWT signing key and any configured administrator password must
        be explicitly provisioned. There is no built-in default or ephemeral
        fallback, so a fresh deployment fails fast instead of starting with
        predictable credentials.
        """

        if len(self.jwt_secret) < 32 or self.jwt_secret.casefold() in WEAK_CREDENTIALS:
            raise RuntimeError(
                "FORGEOPS_JWT_SECRET must be set to at least 32 random characters"
            )

        if self.admin_password and (
            len(self.admin_password) < 12
            or self.admin_password.casefold() in WEAK_CREDENTIALS
        ):
            raise RuntimeError(
                "FORGEOPS_ADMIN_PASSWORD must be at least 12 characters and not a known default"
            )

        if self.ai_encryption_secret and len(self.ai_encryption_secret) < 32:
            raise RuntimeError(
                "FORGEOPS_AI_ENCRYPTION_SECRET must be at least 32 random characters"
            )


@lru_cache
def get_settings() -> Settings:
    return Settings()
