"""AI provider registry.

Every listed provider has a real adapter, so the portal never offers a
provider that cannot work.
"""

from __future__ import annotations

import httpx

from .anthropic import AnthropicProvider
from .base import AiProvider, AiProviderError, AiReply, AiUsage
from .gemini import GeminiProvider
from .openai_compatible import OpenAICompatibleProvider

AI_PROVIDERS = ("openai-compatible", "openai", "anthropic", "gemini")
DEFAULT_AI_PROVIDER = AI_PROVIDERS[0]


def build_ai_provider(
    name: str,
    *,
    endpoint: str,
    api_key: str,
    model: str,
    timeout: float = 30.0,
    transport: httpx.AsyncBaseTransport | None = None,
) -> AiProvider:
    common = {
        "endpoint": endpoint,
        "api_key": api_key,
        "model": model,
        "timeout": timeout,
        "transport": transport,
    }
    if name in ("openai", "openai-compatible"):
        return OpenAICompatibleProvider(**common)
    if name == "anthropic":
        return AnthropicProvider(**common)
    if name == "gemini":
        return GeminiProvider(**common)
    raise ValueError(f"unsupported AI provider: {name}")


__all__ = [
    "AI_PROVIDERS",
    "DEFAULT_AI_PROVIDER",
    "AiProvider",
    "AiProviderError",
    "AiReply",
    "AiUsage",
    "build_ai_provider",
]
