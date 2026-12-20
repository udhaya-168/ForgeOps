"""Google Gemini generateContent provider.

The API key travels in the ``x-goog-api-key`` header, never in the URL, so it
cannot leak through access logs or error messages.
"""

from __future__ import annotations

import httpx

from .base import AiProvider, AiProviderError, AiReply, AiUsage, check_response


class GeminiProvider(AiProvider):
    name = "gemini"

    async def complete(self, prompt: str, *, max_tokens: int = 64) -> AiReply:
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens},
        }
        headers = {
            "x-goog-api-key": self._api_key,
            "Content-Type": "application/json",
        }

        try:
            async with self._client() as client:
                response = await client.post(
                    f"{self._endpoint}/models/{self._model}:generateContent",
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
            text = body["candidates"][0]["content"]["parts"][0]["text"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise AiProviderError("provider returned an unexpected response") from None

        usage = body.get("usageMetadata") or {}
        return AiReply(
            text=str(text).strip(),
            model=str(body.get("modelVersion") or self._model),
            usage=AiUsage(
                prompt_tokens=usage.get("promptTokenCount")
                if isinstance(usage.get("promptTokenCount"), int)
                else None,
                completion_tokens=usage.get("candidatesTokenCount")
                if isinstance(usage.get("candidatesTokenCount"), int)
                else None,
            ),
        )
