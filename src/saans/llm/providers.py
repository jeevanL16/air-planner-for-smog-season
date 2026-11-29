"""OpenAI-compatible HTTP LLM client over httpx (no vendor SDKs)."""

from dataclasses import dataclass
from typing import Literal

import httpx

ProviderFailureKind = Literal["rate_limit", "timeout", "upstream", "invalid_output"]


class ProviderError(Exception):
    """Typed failure from an OpenAI-compatible LLM provider."""

    def __init__(self, kind: ProviderFailureKind, message: str) -> None:
        super().__init__(message)
        self.kind = kind


@dataclass(frozen=True)
class ProviderConfig:
    """Configuration for one OpenAI-compatible chat completions provider."""

    name: str
    base_url: str
    api_key: str
    model: str


class OpenAICompatibleProvider:
    """Stateless client calling /chat/completions over a shared httpx.AsyncClient."""

    def __init__(
        self,
        config: ProviderConfig,
        client: httpx.AsyncClient,
        timeout_seconds: float = 8.0,
    ) -> None:
        self._config = config
        self._client = client
        self._timeout = timeout_seconds

    @property
    def name(self) -> str:
        """Return provider identifier."""
        return self._config.name

    async def complete_json(self, system_prompt: str, user_payload: str) -> str:
        """Request a single JSON-formatted completion; never logs secrets or retries."""
        url = f"{self._config.base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self._config.api_key}",
            "Content-Type": "application/json",
        }
        body = {
            "model": self._config.model,
            "temperature": 0.2,
            "max_tokens": 700,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_payload},
            ],
        }
        try:
            response = await self._client.post(
                url, headers=headers, json=body, timeout=self._timeout
            )
        except httpx.TimeoutException as exc:
            raise ProviderError("timeout", "LLM provider timed out") from exc
        except httpx.TransportError as exc:
            raise ProviderError("upstream", "LLM transport error") from exc

        if response.status_code == 429:
            raise ProviderError("rate_limit", "LLM provider rate limited")
        if response.status_code >= 400:
            raise ProviderError("upstream", f"LLM provider HTTP {response.status_code}")

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ProviderError("invalid_output", "Unexpected LLM response payload") from exc

        if not isinstance(content, str) or not content.strip():
            raise ProviderError("invalid_output", "Empty LLM completion content")
        return content
