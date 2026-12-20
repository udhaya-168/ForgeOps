from __future__ import annotations

import asyncio

import httpx
import pytest

from app.adapters.ai import build_ai_provider
from app.adapters.ai.anthropic import AnthropicProvider
from app.adapters.ai.base import AiProviderError
from app.adapters.ai.gemini import GeminiProvider
from app.adapters.ai.openai_compatible import OpenAICompatibleProvider


def run(provider, prompt="hello"):
    return asyncio.run(provider.complete(prompt))


def test_openai_compatible_parses_reply_and_usage():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/chat/completions"
        assert request.headers["authorization"] == "Bearer secret-key"
        return httpx.Response(
            200,
            json={
                "model": "gpt-test",
                "choices": [{"message": {"content": " hi there "}}],
                "usage": {"prompt_tokens": 5, "completion_tokens": 2},
            },
        )

    reply = run(
        OpenAICompatibleProvider(
            endpoint="http://provider/v1",
            api_key="secret-key",
            model="gpt-test",
            transport=httpx.MockTransport(handler),
        )
    )

    assert reply.text == "hi there"
    assert reply.model == "gpt-test"
    assert reply.usage.prompt_tokens == 5
    assert reply.usage.completion_tokens == 2


def test_anthropic_sends_key_header_and_parses_usage():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/messages"
        assert request.headers["x-api-key"] == "secret-key"
        assert request.headers["anthropic-version"] == "2023-06-01"
        return httpx.Response(
            200,
            json={
                "model": "claude-test",
                "content": [
                    {"type": "text", "text": "Hello "},
                    {"type": "text", "text": "world"},
                ],
                "usage": {"input_tokens": 7, "output_tokens": 3},
            },
        )

    reply = run(
        AnthropicProvider(
            endpoint="http://provider/v1",
            api_key="secret-key",
            model="claude-test",
            transport=httpx.MockTransport(handler),
        )
    )

    assert reply.text == "Hello world"
    assert reply.model == "claude-test"
    assert reply.usage.prompt_tokens == 7
    assert reply.usage.completion_tokens == 3


def test_gemini_keeps_key_out_of_the_url():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1beta/models/gemini-test:generateContent"
        assert "key" not in request.url.params
        assert request.headers["x-goog-api-key"] == "secret-key"
        return httpx.Response(
            200,
            json={
                "modelVersion": "gemini-test-001",
                "candidates": [{"content": {"parts": [{"text": "pong"}]}}],
                "usageMetadata": {
                    "promptTokenCount": 4,
                    "candidatesTokenCount": 1,
                },
            },
        )

    reply = run(
        GeminiProvider(
            endpoint="http://provider/v1beta",
            api_key="secret-key",
            model="gemini-test",
            transport=httpx.MockTransport(handler),
        )
    )

    assert reply.text == "pong"
    assert reply.model == "gemini-test-001"
    assert reply.usage.prompt_tokens == 4
    assert reply.usage.completion_tokens == 1


def test_rate_limit_includes_retry_after():
    transport = httpx.MockTransport(
        lambda request: httpx.Response(429, headers={"Retry-After": "7"})
    )

    with pytest.raises(AiProviderError) as excinfo:
        run(
            OpenAICompatibleProvider(
                endpoint="http://provider/v1",
                api_key="secret-key",
                model="m",
                transport=transport,
            )
        )

    assert "HTTP 429" in str(excinfo.value)
    assert "retry after 7s" in str(excinfo.value)


def test_timeout_is_sanitized():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectTimeout("timed out", request=request)

    with pytest.raises(AiProviderError) as excinfo:
        run(
            AnthropicProvider(
                endpoint="http://provider/v1",
                api_key="secret-key",
                model="m",
                timeout=0.5,
                transport=httpx.MockTransport(handler),
            )
        )

    assert "timed out after 0.5s" in str(excinfo.value)


def test_registry_rejects_unknown_provider():
    with pytest.raises(ValueError):
        build_ai_provider(
            "local-llm",
            endpoint="http://provider/v1",
            api_key="k",
            model="m",
        )
