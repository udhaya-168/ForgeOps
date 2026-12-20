"""AI provider abstraction.

ForgeOps uses external model APIs only: no Ollama, no local models, no GPU
inference. Providers translate a prompt into a reply and a sanitized error;
they never receive platform credentials or action-runner access.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx


@dataclass(frozen=True)
class AiUsage:
    prompt_tokens: int | None = None
    completion_tokens: int | None = None


@dataclass(frozen=True)
class AiReply:
    text: str
    model: str
    usage: AiUsage = AiUsage()


class AiProviderError(Exception):
    """Sanitized provider failure that is safe to show to the caller."""


class AiProvider(ABC):
    name: str = "unknown"

    def __init__(
        self,
        *,
        endpoint: str,
        api_key: str,
        model: str,
        timeout: float = 30.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._endpoint = endpoint.rstrip("/")
        self._api_key = api_key
        self._model = model
        self._timeout = timeout
        self._transport = transport

    @abstractmethod
    async def complete(self, prompt: str, *, max_tokens: int = 64) -> AiReply:
        """Send one prompt and return the reply or raise ``AiProviderError``."""
