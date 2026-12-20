"""Anthropic Messages API provider."""

from __future__ import annotations

import httpx

from .base import AiProvider, AiProviderError, AiReply, AiUsage, check_response

API_VERSION = "2023-06-01"


class AnthropicProvider(AiProvider):
    name = "anthropic"

    async def complete(self, prompt: str, *, max_tokens: int = 64) -> AiReply:
        payload = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": [{"role": "user", "content": prompt}],
        }
        headers = {
            "x-api-key": self._api_key,
            "anthropic-version": API_VERSION,
            "Content-Type": "application/json",
        }

        try:
            async with self._client() as client:
                response = await client.post(
                    f"{self._endpoint}/messages",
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
            blocks = body["content"]
            text = "".join(
                block["text"]
                for block in blocks
                if block.get("type") == "text" and isinstance(block.get("text"), str)
            )
        except (ValueError, KeyError, TypeError):
            raise AiProviderError("provider returned an unexpected response") from None

        usage = body.get("usage") or {}
        return AiReply(
            text=text.strip(),
            model=str(body.get("model") or self._model),
            usage=AiUsage(
                prompt_tokens=usage.get("input_tokens")
                if isinstance(usage.get("input_tokens"), int)
                else None,
                completion_tokens=usage.get("output_tokens")
                if isinstance(usage.get("output_tokens"), int)
                else None,
            ),
        )
