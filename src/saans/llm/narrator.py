"""Plan narrator combining prompt, failover LLM chain, number guard, and templates."""

import hashlib
import json
import logging
import re
from pathlib import Path

import httpx
from cachetools import TTLCache
from pydantic import BaseModel, ConfigDict, Field

from saans.domain.models import (
    AqiCategory,
    ForecastWindowsResult,
    ImpactResult,
    Language,
    RankedIntervention,
    UserProfile,
)
from saans.llm.chain import CircuitBreaker, ProviderChain
from saans.llm.number_guard import check_text_numbers
from saans.llm.providers import OpenAICompatibleProvider, ProviderConfig
from saans.llm.templates import render_action_template, render_summary_template
from saans.settings import Settings

logger = logging.getLogger("saans.llm")
_PROMPT_PATH = Path(__file__).resolve().parent.parent.parent.parent / "prompts" / "narrator.md"
_EMOJI_PATTERN = re.compile(r"[\U0001F300-\U0001FAFF\u2600-\u27BF]")


class NarratedAction(BaseModel):
    """Narrated title and body for a single engine-selected intervention."""

    model_config = ConfigDict(extra="forbid")

    id: str
    title: str = Field(min_length=3, max_length=120)
    body: str = Field(min_length=5, max_length=280)


class NarrationOutput(BaseModel):
    """Strict schema validated from LLM JSON response."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=10, max_length=320)
    actions: list[NarratedAction]


class PlanNarrationResult(BaseModel):
    """Final validated and number-guarded narration for a plan."""

    model_config = ConfigDict(extra="forbid")

    summary: str
    actions: dict[str, tuple[str, str]]
    narration_mode: str


def build_provider_chain(settings: Settings, http_client: httpx.AsyncClient) -> ProviderChain:
    """Build ordered ProviderChain from Settings; never hardcodes model IDs."""
    providers: list[OpenAICompatibleProvider] = []
    for name in settings.provider_order():
        if name == "none":
            break
        if not settings.has_provider_credentials(name):
            continue
        if name == "groq" and settings.groq_api_key is not None:
            providers.append(
                OpenAICompatibleProvider(
                    ProviderConfig(
                        name="groq",
                        base_url=settings.groq_base_url,
                        api_key=settings.groq_api_key.get_secret_value(),
                        model=settings.groq_model,
                    ),
                    http_client,
                    timeout_seconds=settings.llm_timeout_seconds,
                )
            )
        elif name == "gemini" and settings.gemini_api_key is not None:
            providers.append(
                OpenAICompatibleProvider(
                    ProviderConfig(
                        name="gemini",
                        base_url=settings.gemini_base_url,
                        api_key=settings.gemini_api_key.get_secret_value(),
                        model=settings.gemini_model,
                    ),
                    http_client,
                    timeout_seconds=settings.llm_timeout_seconds,
                )
            )
    return ProviderChain(providers=providers, breaker=CircuitBreaker())


def _collect_allowed_numbers(
    aqi: int | None,
    baseline_ugm3: float,
    windows: ForecastWindowsResult,
    actions: list[RankedIntervention],
) -> list[int | float]:
    nums: list[int | float] = [baseline_ugm3, round(baseline_ugm3)]
    if aqi is not None:
        nums.append(aqi)
    for hour in (
        windows.headline.elevated_until_hour,
        windows.headline.best_start_hour,
        windows.headline.best_end_hour,
        windows.worst.start_hour if windows.worst else None,
        windows.worst.end_hour if windows.worst else None,
    ):
        if hour is not None:
            nums.extend([hour, hour % 12 or 12])
    for item in actions:
        _append_impact_numbers(nums, item.impact)
    return nums


def _append_impact_numbers(nums: list[int | float], impact: ImpactResult | None) -> None:
    if impact is None:
        return
    nums.extend(
        [
            impact.baseline_ugm3,
            round(impact.baseline_ugm3),
            impact.after_ugm3,
            round(impact.after_ugm3),
            impact.delta_ugm3,
            round(impact.delta_ugm3),
            impact.delta_pct,
            round(impact.delta_pct),
            impact.cigarette_equiv_before,
            round(impact.cigarette_equiv_before, 1),
            impact.cigarette_equiv_after,
            round(impact.cigarette_equiv_after, 1),
            impact.co2e_kg_per_day_delta,
            round(impact.co2e_kg_per_day_delta, 1),
        ]
    )


def _strip_json_fences(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        lines = text.splitlines()
        if len(lines) >= 3:
            text = "\n".join(lines[1:-1]).strip()
    return text


def _build_llm_payload(
    profile: UserProfile,
    aqi: int | None,
    category: AqiCategory | None,
    baseline_ugm3: float,
    windows: ForecastWindowsResult,
    actions: list[RankedIntervention],
    lang: Language,
    allowed_numbers: list[int | float],
) -> str:
    # Only enums, action IDs, and numbers go to the LLM (never coordinates or place names).
    payload = {
        "language": lang.value,
        "aqi": aqi,
        "aqi_category": category.value if category else None,
        "baseline_breathed_ugm3": baseline_ugm3,
        "best_window_hours": (
            [windows.headline.best_start_hour, windows.headline.best_end_hour]
            if windows.headline.best_start_hour is not None
            else None
        ),
        "profile_flags": {
            "has_young_child": profile.household.child_under_5 > 0,
            "has_elder": profile.household.elder_65_plus > 0,
            "has_sensitive_condition": (
                profile.conditions.asthma_or_lung
                or profile.conditions.heart
                or profile.conditions.pregnancy
            ),
            "ventilation": profile.home.ventilation.value,
            "purifier": profile.home.purifier.value,
            "commute_mode": profile.mobility.commute_mode.value,
            "mask": profile.mask.value,
        },
        "allowed_numbers": sorted({round(float(n), 2) for n in allowed_numbers}),
        "actions": [
            {
                "id": item.id,
                "category": item.category.value,
                "impact": item.impact.model_dump() if item.impact else None,
            }
            for item in actions
        ],
    }
    return json.dumps(payload, ensure_ascii=False)


def _cache_key(
    profile: UserProfile,
    aqi: int | None,
    category: AqiCategory | None,
    windows: ForecastWindowsResult,
    lang: Language,
) -> tuple[str, str, str, str]:
    profile_hash = hashlib.sha256(profile.model_dump_json().encode("utf-8")).hexdigest()[:16]
    aqi_bucket = f"{category.value if category else 'none'}:{aqi // 10 if aqi is not None else -1}"
    best = f"{windows.headline.best_start_hour}-{windows.headline.best_end_hour}"
    worst = f"{windows.worst.start_hour}-{windows.worst.end_hour}" if windows.worst else "none"
    return (profile_hash, aqi_bucket, f"{best}|{worst}", lang.value)


def _is_valid_narration_json(raw: str, expected_ids: list[str]) -> bool:
    """Validate JSON schema, exact action ID order, and absence of emoji."""
    try:
        parsed = NarrationOutput.model_validate_json(_strip_json_fences(raw))
    except ValueError:
        return False
    if [a.id for a in parsed.actions] != expected_ids:
        return False
    all_texts = [parsed.summary, *(f"{a.title} {a.body}" for a in parsed.actions)]
    return not any(_EMOJI_PATTERN.search(txt) for txt in all_texts)


class PlanNarrator:
    """Narrate deterministic plans via LLM failover chain with number guard and caching."""

    def __init__(self, chain: ProviderChain, cache_ttl_seconds: float = 3600.0) -> None:
        self._chain = chain
        self._prompt = (
            _PROMPT_PATH.read_text(encoding="utf-8")
            if _PROMPT_PATH.exists()
            else "Return concise JSON narration using only provided numbers."
        )
        self._cache: TTLCache[tuple[str, str, str, str], PlanNarrationResult] = TTLCache(
            maxsize=512, ttl=cache_ttl_seconds
        )

    def _template_result(
        self,
        aqi: int | None,
        category: AqiCategory | None,
        baseline_ugm3: float,
        windows: ForecastWindowsResult,
        actions: list[RankedIntervention],
        lang: Language,
    ) -> PlanNarrationResult:
        rendered_actions = {
            item.id: render_action_template(item, lang, windows=windows) for item in actions
        }
        return PlanNarrationResult(
            summary=render_summary_template(aqi, category, baseline_ugm3, lang),
            actions=rendered_actions,
            narration_mode="basic",
        )

    async def narrate(
        self,
        profile: UserProfile,
        aqi: int | None,
        category: AqiCategory | None,
        baseline_ugm3: float,
        windows: ForecastWindowsResult,
        actions: list[RankedIntervention],
        lang: Language,
    ) -> PlanNarrationResult:
        """Return validated LLM narration or deterministic bilingual template fallback."""
        key = _cache_key(profile, aqi, category, windows, lang)
        allowed = _collect_allowed_numbers(aqi, baseline_ugm3, windows, actions)
        cached = self._cache.get(key)
        if cached is not None and _cached_matches_numbers(cached, allowed):
            return cached

        if not self._chain.has_active_providers:
            return self._template_result(aqi, category, baseline_ugm3, windows, actions, lang)

        expected_ids = [item.id for item in actions]
        user_payload = _build_llm_payload(
            profile, aqi, category, baseline_ugm3, windows, actions, lang, allowed
        )
        llm_response = await self._chain.complete_with_fallback(
            self._prompt,
            user_payload,
            validator=lambda raw: _is_valid_narration_json(raw, expected_ids),
        )
        if llm_response is None:
            return self._template_result(aqi, category, baseline_ugm3, windows, actions, lang)

        parsed = NarrationOutput.model_validate_json(_strip_json_fences(llm_response[1]))
        result = _apply_number_guard(
            parsed, aqi, category, baseline_ugm3, windows, actions, lang, allowed
        )
        self._cache[key] = result
        return result


def _cached_matches_numbers(cached: PlanNarrationResult, allowed: list[int | float]) -> bool:
    if cached.narration_mode == "basic":
        return False
    if not check_text_numbers(cached.summary, allowed):
        return False
    return all(check_text_numbers(f"{t} {b}", allowed) for t, b in cached.actions.values())


def _apply_number_guard(
    parsed: NarrationOutput,
    aqi: int | None,
    category: AqiCategory | None,
    baseline_ugm3: float,
    windows: ForecastWindowsResult,
    actions: list[RankedIntervention],
    lang: Language,
    allowed: list[int | float],
) -> PlanNarrationResult:
    """Replace any summary or individual action failing number_guard with its template."""
    used_llm = False
    if check_text_numbers(parsed.summary, allowed):
        summary = parsed.summary
        used_llm = True
    else:
        summary = render_summary_template(aqi, category, baseline_ugm3, lang)

    by_id = {item.id: item for item in actions}
    narrated_map: dict[str, tuple[str, str]] = {}
    for act in parsed.actions:
        candidate = f"{act.title} {act.body}"
        if check_text_numbers(candidate, allowed):
            narrated_map[act.id] = (act.title, act.body)
            used_llm = True
        else:
            narrated_map[act.id] = render_action_template(by_id[act.id], lang, windows=windows)

    return PlanNarrationResult(
        summary=summary,
        actions=narrated_map,
        narration_mode="llm" if used_llm else "basic",
    )
