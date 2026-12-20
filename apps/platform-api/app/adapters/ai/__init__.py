"""AI provider registry.

Only providers with a real implementation are listed, so the portal never
offers a provider that cannot work. Anthropic and Gemini adapters are added
in later M01 tasks.
"""

from __future__ import annotations

import httpx

from .base import AiProvider, AiProviderError, AiReply, AiUsage
from .openai_compatible import OpenAICompatibleProvider

AI_PROVIDERS = ("openai-compatible",)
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
    if name == "openai-compatible":
        return OpenAICompatibleProvider(
            endpoint=endpoint,
            api_key=api_key,
            model=model,
            timeout=timeout,
            transport=transport,
        )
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
