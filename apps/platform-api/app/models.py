"""API request and response models."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Role = Literal["admin", "developer", "viewer"]
ServiceState = Literal["up", "degraded", "down"]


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
