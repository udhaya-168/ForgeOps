"""API request and response models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, StrictBool, field_validator, model_validator

Role = Literal["admin", "developer", "viewer"]
ServiceState = Literal["up", "degraded", "down"]

PASSWORD_MIN_LENGTH = 12
PASSWORD_MAX_LENGTH = 256
USERNAME_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    username: str
    role: Role
    is_active: bool = True


class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int
    user: UserOut


class ServiceHealth(BaseModel):
    name: str
    status: ServiceState
    latency_ms: int | None = None
    version: str | None = None
    detail: str | None = None


class HealthResponse(BaseModel):
    status: ServiceState
    checked_at: str
    services: list[ServiceHealth]


class SummarySection(BaseModel):
    name: str
    status: ServiceState
    latency_ms: int | None = None
    metrics: dict[str, int] = Field(default_factory=dict)
    detail: str | None = None


class PlatformSummary(BaseModel):
    status: ServiceState
    generated_at: str
    services: list[ServiceHealth]
    sections: list[SummarySection]


class AuditEventOut(BaseModel):
    id: int
    created_at: str
    actor: str
    action: str
    target: str | None = None
    outcome: Literal["success", "failure"]
    detail: str | None = None
    client_ip: str | None = None


class UserSummary(BaseModel):
    id: int
    username: str
    role: Role
    is_active: bool
    created_at: str
    last_login_at: str | None = None


class UserCreateRequest(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=USERNAME_PATTERN)
    password: str = Field(
        min_length=PASSWORD_MIN_LENGTH,
        max_length=PASSWORD_MAX_LENGTH,
    )
    role: Role = "viewer"
    is_active: bool = True

    @field_validator("username", mode="before")
    @classmethod
    def strip_username(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class UserUpdateRequest(BaseModel):
    role: Role | None = None
    is_active: bool | None = None
    password: str | None = Field(
        default=None,
        min_length=PASSWORD_MIN_LENGTH,
        max_length=PASSWORD_MAX_LENGTH,
    )

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> "UserUpdateRequest":
        if self.role is None and self.is_active is None and self.password is None:
            raise ValueError(
                "At least one of role, is_active, or password is required"
            )
        return self


RELEASE_VERSION_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9._-]*$"


class DeployActionRequest(BaseModel):
    confirm: StrictBool = False
    version: str | None = Field(
        default=None,
        max_length=64,
        pattern=RELEASE_VERSION_PATTERN,
    )

    @field_validator("version", mode="before")
    @classmethod
    def strip_version(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @model_validator(mode="after")
    def require_confirmation(self) -> "DeployActionRequest":
        if self.confirm is not True:
            raise ValueError("Explicit confirmation is required")
        return self


class RollbackActionRequest(BaseModel):
    confirm: StrictBool = False

    @model_validator(mode="after")
    def require_confirmation(self) -> "RollbackActionRequest":
        if self.confirm is not True:
            raise ValueError("Explicit confirmation is required")
        return self


class ReleaseActionStatus(BaseModel):
    enabled: bool
    busy: bool
    role: Role
    deploy_script_available: bool
    rollback_script_available: bool
    can_deploy: bool
    can_rollback: bool


class ReleaseActionResponse(BaseModel):
    action: Literal["deploy", "rollback"]
    outcome: Literal["success", "failure"]
    exit_code: int | None = None
    duration_ms: int
    target: str | None = None
    detail: str
