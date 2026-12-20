"""API request and response models."""

from __future__ import annotations

from typing import Literal
from urllib.parse import urlsplit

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


AI_PROVIDER = Literal["openai-compatible", "openai", "anthropic", "gemini"]


class AiConfigUpdate(BaseModel):
    provider: AI_PROVIDER = "openai-compatible"
    endpoint: str = Field(min_length=1, max_length=512)
    model: str = Field(min_length=1, max_length=128)
    api_key: str | None = Field(default=None, max_length=4096)
    enabled: bool = False
    timeout_seconds: int = Field(default=30, ge=1, le=120)

    @field_validator("endpoint")
    @classmethod
    def validate_endpoint(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        parsed = urlsplit(value)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise ValueError("endpoint must be an http(s) URL")
        if parsed.username or parsed.password:
            raise ValueError("endpoint must not embed credentials")
        return value

    @field_validator("model")
    @classmethod
    def strip_model(cls, value: str) -> str:
        return value.strip()

    @field_validator("api_key", mode="before")
    @classmethod
    def strip_api_key(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class AiConfigOut(BaseModel):
    provider: str
    endpoint: str
    model: str
    enabled: bool
    timeout_seconds: int
    api_key_set: bool
    api_key_masked: str | None = None
    updated_at: str | None = None
    updated_by: str | None = None


class AiRequestOut(BaseModel):
    created_at: str
    actor: str
    provider: str
    model: str
    purpose: str
    outcome: Literal["success", "failure"]
    latency_ms: int | None = None
    detail: str | None = None
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


class AiTestResponse(BaseModel):
    ok: bool
    provider: str
    model: str
    latency_ms: int
    reply: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


PROJECT_SLUG_PATTERN = r"^[a-z0-9][a-z0-9-]*$"


def _strip_text(value: object) -> object:
    return value.strip() if isinstance(value, str) else value


class ProjectCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=64)
    slug: str | None = Field(
        default=None, min_length=1, max_length=64, pattern=PROJECT_SLUG_PATTERN
    )
    description: str = Field(default="", max_length=500)
    repository_url: str = Field(default="", max_length=512)
    default_branch: str = Field(default="main", max_length=128)
    environment: str = Field(default="local", max_length=64)
    owner: str = Field(default="", max_length=64)
    build_config: str = Field(default="", max_length=2000)
    deploy_config: str = Field(default="", max_length=2000)

    @field_validator(
        "name",
        "slug",
        "description",
        "repository_url",
        "default_branch",
        "environment",
        "owner",
        "build_config",
        "deploy_config",
        mode="before",
    )
    @classmethod
    def strip_fields(cls, value: object) -> object:
        return _strip_text(value)

    @field_validator("slug")
    @classmethod
    def lowercase_slug(cls, value: str | None) -> str | None:
        return value.lower() if value else value


class ProjectUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=64)
    description: str | None = Field(default=None, max_length=500)
    repository_url: str | None = Field(default=None, max_length=512)
    default_branch: str | None = Field(default=None, max_length=128)
    environment: str | None = Field(default=None, max_length=64)
    owner: str | None = Field(default=None, max_length=64)
    build_config: str | None = Field(default=None, max_length=2000)
    deploy_config: str | None = Field(default=None, max_length=2000)
    is_archived: bool | None = None

    @field_validator(
        "name",
        "description",
        "repository_url",
        "default_branch",
        "environment",
        "owner",
        "build_config",
        "deploy_config",
        mode="before",
    )
    @classmethod
    def strip_fields(cls, value: object) -> object:
        return _strip_text(value)

    @model_validator(mode="after")
    def require_at_least_one_change(self) -> "ProjectUpdateRequest":
        if all(
            value is None
            for value in (
                self.name,
                self.description,
                self.repository_url,
                self.default_branch,
                self.environment,
                self.owner,
                self.build_config,
                self.deploy_config,
                self.is_archived,
            )
        ):
            raise ValueError("At least one field is required")
        return self


class ProjectOut(BaseModel):
    id: int
    name: str
    slug: str
    description: str
    repository_url: str
    default_branch: str
    environment: str
    owner: str
    build_config: str
    deploy_config: str
    is_archived: bool
    health: str
    created_at: str
    updated_at: str


DeploymentRequestStatus = Literal[
    "pending", "approved", "rejected", "deployed", "cancelled"
]


class DeploymentRequestCreate(BaseModel):
    project_id: int = Field(gt=0)
    version: str | None = Field(
        default=None, max_length=64, pattern=RELEASE_VERSION_PATTERN
    )

    @field_validator("version", mode="before")
    @classmethod
    def strip_version(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value


class DeploymentRequestDecision(BaseModel):
    status: Literal["approved", "rejected"]
    note: str = Field(default="", max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def strip_note(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class DeploymentRequestOut(BaseModel):
    id: int
    project_id: int
    project_name: str
    project_slug: str
    requested_by: str
    version: str | None
    status: DeploymentRequestStatus
    created_at: str
    updated_at: str
    decided_by: str | None
    decision_note: str | None


EVIDENCE_KINDS = (
    "commit",
    "build",
    "tests",
    "security_scan",
    "sbom",
    "image",
    "signature",
    "approval",
    "deployment",
    "health_verification",
)
EvidenceKind = Literal[
    "commit",
    "build",
    "tests",
    "security_scan",
    "sbom",
    "image",
    "signature",
    "approval",
    "deployment",
    "health_verification",
]


class ReleasePassportCreate(BaseModel):
    version: str = Field(
        min_length=1, max_length=64, pattern=RELEASE_VERSION_PATTERN
    )
    project_id: int | None = Field(default=None, gt=0)
    commit_sha: str = Field(default="", max_length=64)
    image: str = Field(default="", max_length=255)
    notes: str = Field(default="", max_length=2000)

    @field_validator(
        "version", "commit_sha", "image", "notes", mode="before"
    )
    @classmethod
    def strip_fields(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ReleaseEvidenceUpsert(BaseModel):
    status: Literal["present", "missing", "failed"] = "present"
    reference: str = Field(default="", max_length=255)
    detail: str = Field(default="", max_length=500)

    @field_validator("reference", "detail", mode="before")
    @classmethod
    def strip_fields(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ReleaseEvidenceOut(BaseModel):
    kind: str
    status: str
    reference: str | None = None
    detail: str | None = None
    recorded_by: str
    recorded_at: str


class ReleasePassportOut(BaseModel):
    id: int
    version: str
    project_id: int | None = None
    project_name: str | None = None
    commit_sha: str | None = None
    image: str | None = None
    notes: str
    created_by: str
    created_at: str
    updated_at: str
    evidence: list[ReleaseEvidenceOut] = Field(default_factory=list)
    present: int = 0
    required: int = len(EVIDENCE_KINDS)
    missing: list[str] = Field(default_factory=list)


class SbomRequest(BaseModel):
    image: str = Field(min_length=1, max_length=255)

    @field_validator("image", mode="before")
    @classmethod
    def strip_image(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class SignatureVerifyRequest(BaseModel):
    image: str = Field(min_length=1, max_length=255)

    @field_validator("image", mode="before")
    @classmethod
    def strip_image(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class SecurityFindingOut(BaseModel):
    id: int
    passport_id: int | None = None
    fingerprint: str
    source: str
    kind: str
    severity: str
    title: str
    detail: str | None = None
    status: str
    resolution_note: str | None = None
    resolved_by: str | None = None
    created_at: str
    updated_at: str


class SecurityFindingUpdate(BaseModel):
    status: Literal["remediated", "accepted"]
    note: str = Field(default="", max_length=500)

    @field_validator("note", mode="before")
    @classmethod
    def strip_note(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class SupplyChainArtifactOut(BaseModel):
    id: int
    kind: str
    image: str
    size_bytes: int
    detail: str | None = None
    created_by: str
    created_at: str


RESTIC_SNAPSHOT_PATTERN = r"^[0-9a-f]{4,64}$"


class ResticRestorePlanRequest(BaseModel):
    snapshot_id: str = Field(
        min_length=4, max_length=64, pattern=RESTIC_SNAPSHOT_PATTERN
    )
    target: str = Field(min_length=1, max_length=512)

    @field_validator("snapshot_id", "target", mode="before")
    @classmethod
    def strip_fields(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class ResticRestoreRequest(ResticRestorePlanRequest):
    confirm: StrictBool = False

    @model_validator(mode="after")
    def require_confirmation(self) -> "ResticRestoreRequest":
        if self.confirm is not True:
            raise ValueError("Explicit confirmation is required")
        return self


class ResticRunOut(BaseModel):
    id: int
    kind: str
    snapshot_id: str | None = None
    target: str | None = None
    outcome: str
    detail: str | None = None
    actor: str
    created_at: str
