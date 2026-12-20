"""OpenAI-compatible chat completions provider.

Works with OpenAI and any server exposing the same ``/chat/completions``
contract (for example compatible gateways).
"""

from __future__ import annotations

import httpx

from .base import AiProvider, AiProviderError, AiReply, AiUsage, check_response


def _int_or_none(value: object) -> int | None:
    return value if isinstance(value, int) else None


class OpenAICompatibleProvider(AiProvider):
    name = "openai-compatible"

    async def complete(self, prompt: str, *, max_tokens: int = 64) -> AiReply:
        payload = {
            "model": self._model,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens,
        }
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

        try:
            async with self._client() as client:
                response = await client.post(
                    f"{self._endpoint}/chat/completions",
                    json=payload,
                    headers=headers,
                )
        except httpx.TimeoutException:
            raise AiProviderError(
                f"provider timed out after {self._timeout:g}s"
            ) from None
        except httpx.HTTPError as exc:
            raise AiProviderError(
                f"connection failed ({type(exc).__name__})"
            ) from None

        check_response(response)

        try:
            body = response.json()
            text = body["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise AiProviderError("provider returned an unexpected response") from None

        usage = body.get("usage") or {}
        return AiReply(
            text=str(text).strip(),
            model=str(body.get("model") or self._model),
            usage=AiUsage(
                prompt_tokens=_int_or_none(usage.get("prompt_tokens")),
                completion_tokens=_int_or_none(usage.get("completion_tokens")),
            ),
        )
