"""Ordered LLM provider failover chain with per-provider circuit breaker."""

import logging
import time
from collections.abc import Callable, Sequence
from typing import Protocol

from saans.llm.providers import ProviderError

logger = logging.getLogger("saans.llm")


class ChatJsonProvider(Protocol):
    """Protocol implemented by LLM providers and test fakes."""

    @property
    def name(self) -> str:
        """Provider identifier."""
        ...

    async def complete_json(self, system_prompt: str, user_payload: str) -> str:
        """Return raw JSON text completion."""
        ...


class CircuitBreaker:
    """Per-provider short circuit breaker skipping repeatedly failing providers."""

    def __init__(
        self,
        failure_threshold: int = 2,
        cooldown_seconds: float = 60.0,
        clock: Callable[[], float] | None = None,
    ) -> None:
        self._threshold = failure_threshold
        self._cooldown = cooldown_seconds
        self._clock = clock or time.monotonic
        self._failures: dict[str, int] = {}
        self._open_until: dict[str, float] = {}

    def is_open(self, provider_name: str) -> bool:
        """Return True while provider is in cooldown after repeated failures."""
        until = self._open_until.get(provider_name)
        if until is None:
            return False
        if self._clock() >= until:
            self._open_until.pop(provider_name, None)
            self._failures[provider_name] = 0
            return False
        return True

    def record_success(self, provider_name: str) -> None:
        """Reset failure tracking after a valid completion."""
        self._failures[provider_name] = 0
        self._open_until.pop(provider_name, None)

    def record_failure(self, provider_name: str) -> None:
        """Increment failure counter and open circuit when threshold is reached."""
        count = self._failures.get(provider_name, 0) + 1
        self._failures[provider_name] = count
        if count >= self._threshold:
            self._open_until[provider_name] = self._clock() + self._cooldown


class ProviderChain:
    """Try configured LLM providers once in order and fall back cleanly when all fail."""

    def __init__(
        self,
        providers: Sequence[ChatJsonProvider],
        breaker: CircuitBreaker | None = None,
    ) -> None:
        self._providers = list(providers)
        self._breaker = breaker or CircuitBreaker()

    @property
    def has_active_providers(self) -> bool:
        """Return True when at least one real provider is configured."""
        return len(self._providers) > 0

    async def complete_with_fallback(
        self,
        system_prompt: str,
        user_payload: str,
        validator: Callable[[str], bool] | None = None,
    ) -> tuple[str, str] | None:
        """Attempt each non-tripped provider once; return (provider_name, text) or None."""
        for provider in self._providers:
            if self._breaker.is_open(provider.name):
                continue
            try:
                raw = await provider.complete_json(system_prompt, user_payload)
                if validator is not None and not validator(raw):
                    raise ProviderError("invalid_output", "Completion failed schema validation")
                self._breaker.record_success(provider.name)
                return provider.name, raw
            except ProviderError as exc:
                self._breaker.record_failure(provider.name)
                logger.warning(
                    "LLM provider failed (%s); trying next fallback",
                    exc.kind,
                    extra={"provider": provider.name},
                )
        return None
