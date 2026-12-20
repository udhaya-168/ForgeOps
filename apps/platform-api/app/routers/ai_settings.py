"""AI provider configuration and connectivity test.

Administrator-only. API keys are encrypted before storage and are never
returned to the browser: responses expose only a masked hint. AI failures are
isolated to this router and can never break normal DevOps operations.
"""

from __future__ import annotations

from time import perf_counter

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from ..adapters.ai import DEFAULT_AI_PROVIDER, AiProviderError, build_ai_provider
from ..config import Settings
from ..db import Connection
from ..deps import UserPrincipal, get_db, get_settings, require_role
from ..models import AiConfigOut, AiConfigUpdate, AiRequestOut, AiTestResponse
from ..repositories import AiRepository, AuditRepository
from ..secrets import SecretCipher, SecretDecryptionError

router = APIRouter(prefix="/api/v1/settings/ai", tags=["settings"])

AUDIT_TARGET = "ai-provider"
TEST_PROMPT = "Reply with the single word: pong"


def mask_api_key(hint: str | None) -> str:
    return f"••••{hint}" if hint else "••••"


def _cipher(settings: Settings) -> SecretCipher:
    return SecretCipher(settings.ai_encryption_secret or settings.jwt_secret)


def _view(row: object, settings: Settings) -> AiConfigOut:
    if row is None:
        return AiConfigOut(
            provider=DEFAULT_AI_PROVIDER,
            endpoint="",
            model="",
            enabled=False,
            timeout_seconds=settings.ai_request_timeout_seconds,
            api_key_set=False,
        )
    key_set = bool(row["api_key_ciphertext"])
    return AiConfigOut(
        provider=row["provider"],
        endpoint=row["endpoint"],
        model=row["model"],
        enabled=bool(row["enabled"]),
        timeout_seconds=int(row["timeout_seconds"]),
        api_key_set=key_set,
        api_key_masked=mask_api_key(row["api_key_hint"]) if key_set else None,
        updated_at=row["updated_at"],
        updated_by=row["updated_by"],
    )


@router.get("", response_model=AiConfigOut)
def read_ai_config(
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("admin")),
    settings: Settings = Depends(get_settings),
) -> AiConfigOut:
    row = AiRepository(connection).get_config()
    return _view(row, settings)


@router.get("/history", response_model=list[AiRequestOut])
def ai_request_history(
    limit: int = Query(default=10, ge=1, le=50),
    connection: Connection = Depends(get_db),
    _user: UserPrincipal = Depends(require_role("admin")),
) -> list[AiRequestOut]:
    rows = AiRepository(connection).recent_requests(limit=limit)
    return [AiRequestOut(**dict(row)) for row in rows]


@router.put("", response_model=AiConfigOut)
def update_ai_config(
    payload: AiConfigUpdate,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("admin")),
    settings: Settings = Depends(get_settings),
) -> AiConfigOut:
    repository = AiRepository(connection)
    row = repository.get_config()

    if payload.api_key is None:
        ciphertext = row["api_key_ciphertext"] if row else None
        hint = row["api_key_hint"] if row else None
    elif payload.api_key == "":
        ciphertext = None
        hint = None
    else:
        ciphertext = _cipher(settings).encrypt(payload.api_key)
        hint = payload.api_key[-4:] if len(payload.api_key) >= 4 else ""

    if payload.enabled and not ciphertext:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="An API key is required before enabling the AI provider",
        )

    repository.save_config(
        provider=payload.provider,
        endpoint=payload.endpoint,
        model=payload.model,
        api_key_ciphertext=ciphertext,
        api_key_hint=hint,
        enabled=payload.enabled,
        timeout_seconds=payload.timeout_seconds,
        updated_by=user.username,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="ai.config.update",
        outcome="success",
        target=AUDIT_TARGET,
        detail=(
            f"provider={payload.provider} enabled={payload.enabled} "
            f"key={'set' if ciphertext else 'unset'}"
        ),
    )
    return _view(repository.get_config(), settings)


@router.post("/test", response_model=AiTestResponse)
async def test_ai_config(
    request: Request,
    connection: Connection = Depends(get_db),
    user: UserPrincipal = Depends(require_role("admin")),
    settings: Settings = Depends(get_settings),
) -> AiTestResponse:
    repository = AiRepository(connection)
    row = repository.get_config()
    if row is None or not row["api_key_ciphertext"]:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="AI provider is not configured",
        )

    try:
        api_key = _cipher(settings).decrypt(row["api_key_ciphertext"])
    except SecretDecryptionError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Stored API key cannot be decrypted; enter it again",
        ) from None

    provider = build_ai_provider(
        row["provider"],
        endpoint=row["endpoint"],
        api_key=api_key,
        model=row["model"],
        timeout=float(row["timeout_seconds"]),
        transport=request.app.state.ai_transport,
    )

    started = perf_counter()
    try:
        reply = await provider.complete(TEST_PROMPT, max_tokens=16)
    except AiProviderError as exc:
        latency_ms = round((perf_counter() - started) * 1000)
        repository.record_request(
            actor=user.username,
            provider=row["provider"],
            model=row["model"],
            purpose="connection-test",
            outcome="failure",
            latency_ms=latency_ms,
            detail=str(exc),
        )
        AuditRepository(connection).record(
            actor=user.username,
            action="ai.test",
            outcome="failure",
            target=AUDIT_TARGET,
            detail=str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"AI provider test failed: {exc}",
        ) from None

    latency_ms = round((perf_counter() - started) * 1000)
    repository.record_request(
        actor=user.username,
        provider=row["provider"],
        model=reply.model,
        purpose="connection-test",
        outcome="success",
        latency_ms=latency_ms,
        prompt_tokens=reply.usage.prompt_tokens,
        completion_tokens=reply.usage.completion_tokens,
    )
    AuditRepository(connection).record(
        actor=user.username,
        action="ai.test",
        outcome="success",
        target=AUDIT_TARGET,
        detail=f"model={reply.model}",
    )
    return AiTestResponse(
        ok=True,
        provider=row["provider"],
        model=reply.model,
        latency_ms=latency_ms,
        reply=reply.text[:200],
        prompt_tokens=reply.usage.prompt_tokens,
        completion_tokens=reply.usage.completion_tokens,
    )
