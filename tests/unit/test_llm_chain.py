"""Unit tests for LLM provider failover chain, circuit breaker, narrator, and guard."""

import json
from datetime import UTC, datetime, timedelta

import httpx
import respx

from saans.domain.forecast import analyze_day_forecast
from saans.domain.models import (
    AqiCategory,
    HourlyPollutants,
    Language,
    UserProfile,
)
from saans.domain.recommend import select_recommendations
from saans.llm.chain import ChatJsonProvider, CircuitBreaker, ProviderChain
from saans.llm.narrator import PlanNarrator, build_provider_chain
from saans.llm.providers import (
    OpenAICompatibleProvider,
    ProviderConfig,
    ProviderError,
    ProviderFailureKind,
)
from saans.settings import Settings


class FakeProvider:
    """In-memory fake ChatJsonProvider for testing failover scenarios."""

    def __init__(self, name: str, outcomes: list[str | ProviderFailureKind]) -> None:
        self.name = name
        self._outcomes = list(outcomes)
        self.calls = 0

    async def complete_json(self, system_prompt: str, user_payload: str) -> str:
        self.calls += 1
        outcome = self._outcomes.pop(0) if self._outcomes else "invalid_output"
        if outcome in {"rate_limit", "timeout", "upstream", "invalid_output"}:
            raise ProviderError(outcome, f"fake {outcome}")  # type: ignore[arg-type]
        return outcome


def _sample_context() -> tuple[UserProfile, list[HourlyPollutants]]:
    base = datetime(2026, 11, 20, 0, 0, tzinfo=UTC)
    hourly = [
        HourlyPollutants(timestamp=base + timedelta(hours=h), pm2_5=150.0 if h < 12 else 70.0)
        for h in range(24)
    ]
    return UserProfile(), hourly


async def test_narrator_works_with_llm_providers_none() -> None:
    profile, hourly = _sample_context()
    windows = analyze_day_forecast(hourly)
    pm25 = [h.pm2_5 for h in hourly]
    bundle = select_recommendations(profile, AqiCategory.POOR, pm25, windows=windows)

    async with httpx.AsyncClient() as http:
        chain = build_provider_chain(Settings(llm_providers="none"), http)
    narrator = PlanNarrator(chain)
    result = await narrator.narrate(
        profile, 240, AqiCategory.POOR, 95.0, windows, bundle.actions, Language.EN
    )

    assert result.narration_mode == "basic"
    assert "240" in result.summary
    assert set(result.actions.keys()) == {a.id for a in bundle.actions}


async def test_chain_failover_on_429_timeout_malformed_and_guard_rejection() -> None:
    profile, hourly = _sample_context()
    windows = analyze_day_forecast(hourly)
    pm25 = [h.pm2_5 for h in hourly]
    bundle = select_recommendations(profile, AqiCategory.POOR, pm25, windows=windows)
    action_ids = [a.id for a in bundle.actions]

    good_with_one_bad_num = json.dumps(
        {
            "summary": "Estimated AQI is 240 today with cleaner afternoon air.",
            "actions": [
                {
                    "id": aid,
                    "title": f"Action {aid}",
                    # Inject fake number 999 on the first action only; rest use safe wording
                    "body": (
                        "Hallucinated 999 drop." if idx == 0 else "Helps lower your exposure today."
                    ),
                }
                for idx, aid in enumerate(action_ids)
            ],
        }
    )

    p1 = FakeProvider("groq", ["rate_limit"])
    p2 = FakeProvider("backup", ["timeout"])
    p3 = FakeProvider("badjson", ["{not valid json"])
    p4 = FakeProvider("gemini", [f"```json\n{good_with_one_bad_num}\n```"])
    providers: list[ChatJsonProvider] = [p1, p2, p3, p4]

    narrator = PlanNarrator(ProviderChain(providers=providers))
    res = await narrator.narrate(
        profile, 240, AqiCategory.POOR, 95.0, windows, bundle.actions, Language.EN
    )

    assert p1.calls == 1 and p2.calls == 1 and p3.calls == 1 and p4.calls == 1
    assert res.narration_mode == "llm"
    assert "240" in res.summary
    # First action failed number guard -> replaced by template, not "Hallucinated 999 drop."
    assert "999" not in res.actions[action_ids[0]][1]
    assert res.actions[action_ids[1]][0] == f"Action {action_ids[1]}"

    # Second call with identical inputs hits cache without invoking providers again
    cached = await narrator.narrate(
        profile, 240, AqiCategory.POOR, 95.0, windows, bundle.actions, Language.EN
    )
    assert cached == res
    assert p4.calls == 1


async def test_all_fail_and_circuit_breaker_skips_and_recovers() -> None:
    profile, hourly = _sample_context()
    windows = analyze_day_forecast(hourly)
    pm25 = [h.pm2_5 for h in hourly]
    bundle = select_recommendations(profile, AqiCategory.POOR, pm25, windows=windows)

    now = [100.0]
    breaker = CircuitBreaker(failure_threshold=2, cooldown_seconds=60.0, clock=lambda: now[0])
    flaky = FakeProvider("groq", ["upstream", "upstream", "upstream"])
    chain = ProviderChain(providers=[flaky], breaker=breaker)
    narrator = PlanNarrator(chain)

    # First two failures trip the breaker
    res1 = await narrator.narrate(
        profile, 240, AqiCategory.POOR, 95.0, windows, bundle.actions, Language.EN
    )
    res2 = await narrator.narrate(
        profile, 240, AqiCategory.POOR, 95.0, windows, bundle.actions, Language.EN
    )
    # Third call during cooldown skips provider without calling it
    res3 = await narrator.narrate(
        profile, 240, AqiCategory.POOR, 95.0, windows, bundle.actions, Language.EN
    )
    assert res1.narration_mode == "basic"
    assert res2.narration_mode == "basic"
    assert res3.narration_mode == "basic"
    assert flaky.calls == 2

    # Advance clock past cooldown -> provider is tried again
    now[0] += 61.0
    await narrator.narrate(
        profile, 240, AqiCategory.POOR, 95.0, windows, bundle.actions, Language.EN
    )
    assert flaky.calls == 3


@respx.mock
async def test_openai_compatible_provider_http_and_chain_builder() -> None:
    route = respx.post("https://api.groq.com/openai/v1/chat/completions").mock(
        side_effect=[
            httpx.Response(200, json={"choices": [{"message": {"content": '{"ok": true}'}}]}),
            httpx.Response(429),
            httpx.TimeoutException("timeout"),
        ]
    )
    settings = Settings(
        llm_providers="groq,gemini,none",
        groq_api_key="test-key",
        groq_model="llama-test",
    )
    async with httpx.AsyncClient() as http:
        chain = build_provider_chain(settings, http)
        assert chain.has_active_providers is True
        provider = OpenAICompatibleProvider(
            ProviderConfig("groq", "https://api.groq.com/openai/v1", "test-key", "llama-test"),
            http,
        )
        assert await provider.complete_json("sys", "usr") == '{"ok": true}'
        try:
            await provider.complete_json("sys", "usr")
            raise AssertionError("Expected 429 ProviderError")
        except ProviderError as exc:
            assert exc.kind == "rate_limit"
        try:
            await provider.complete_json("sys", "usr")
            raise AssertionError("Expected timeout ProviderError")
        except ProviderError as exc:
            assert exc.kind == "timeout"

    assert route.call_count == 3
