"""Strict Pydantic v2 API request and response schemas (extra='forbid', bounded types)."""

import re
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from saans.domain.models import (
    AqiCategory,
    ConfidenceLevel,
    CostLevel,
    EffortLevel,
    GeoCandidate,
    GrapAdvisory,
    HourlyRibbonEntry,
    ImpactResult,
    InterventionCategory,
    Language,
    TimeWindow,
    UserProfile,
)

PLACE_QUERY_PATTERN = re.compile(r"^[A-Za-z\u0900-\u097F\s'.-]{2,80}$")
PLACE_LABEL_PATTERN = re.compile(r"^[A-Za-z0-9\u0900-\u097F\s,.'-]{1,80}$")


class StrictApiModel(BaseModel):
    """Base model forbidding extra fields and non-finite numbers."""

    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ProblemDetail(StrictApiModel):
    """Consistent RFC-style problem-JSON error payload without stack traces."""

    type: str
    title: str
    detail: str
    request_id: str


class AttributionItem(StrictApiModel):
    """Required third-party data source attribution."""

    name: str
    url: str
    note: str


class MetaResponse(StrictApiModel):
    """Application metadata, attribution, and active LLM mode."""

    app_version: str
    assumptions_version: str
    attribution: list[AttributionItem]
    llm_mode: Literal["llm", "basic"]


class GeocodeResponse(StrictApiModel):
    """Bounded geocoding candidate list."""

    candidates: list[GeoCandidate] = Field(max_length=8)


class PlanRequest(StrictApiModel):
    """Request payload for POST /api/v1/plan."""

    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    place_name: str = Field(default="your area", min_length=1, max_length=80)
    lang: Language = Language.EN
    profile: UserProfile = Field(default_factory=UserProfile)

    @field_validator("place_name")
    @classmethod
    def _validate_place_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or not PLACE_LABEL_PATTERN.match(cleaned):
            msg = "place_name contains unsupported characters"
            raise ValueError(msg)
        return cleaned


class PlanActionOut(StrictApiModel):
    """Localized, quantified recommendation item in plan response."""

    id: str
    category: InterventionCategory
    title: str
    body: str
    effort: EffortLevel
    cost: CostLevel
    impact: ImpactResult | None = None
    evidence_note: str
    source_url: str | None = None
    confidence: ConfidenceLevel


class PlanWindowsOut(StrictApiModel):
    """Ranked daytime windows and worst window to avoid."""

    ventilate: list[TimeWindow]
    exercise: list[TimeWindow]
    commute: list[TimeWindow]
    worst: TimeWindow | None = None


class PlanResponse(StrictApiModel):
    """Complete clean-air plan response for POST /api/v1/plan."""

    aqi: int | None = None
    category: AqiCategory | None = None
    dominant_pollutant: str | None = None
    headline: str
    summary: str
    baseline_ugm3: float = Field(ge=0.0)
    cigarette_equiv_before: float = Field(ge=0.0)
    updated_at: datetime
    hourly_ribbon: list[HourlyRibbonEntry]
    windows: PlanWindowsOut
    actions: list[PlanActionOut]
    community: list[PlanActionOut]
    community_message: str
    health_note: PlanActionOut | None = None
    grap: GrapAdvisory | None = None
    stale: bool
    narration_mode: Literal["llm", "basic"]


class WhatIfRequest(StrictApiModel):
    """Request payload for POST /api/v1/whatif."""

    lat: float = Field(ge=-90.0, le=90.0)
    lon: float = Field(ge=-180.0, le=180.0)
    profile: UserProfile = Field(default_factory=UserProfile)
    changes: list[str] = Field(default_factory=list, max_length=12)


class WhatIfResponse(StrictApiModel):
    """Combined deterministic impact response for POST /api/v1/whatif."""

    impact: ImpactResult
    stale: bool
