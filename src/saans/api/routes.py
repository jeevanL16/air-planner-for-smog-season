"""FastAPI v1 route handlers connecting adapters, domain engine, and narrator."""

from collections.abc import Sequence

from fastapi import APIRouter, HTTPException, Query, Request, status

from saans.adapters.protocols import AirQualitySource, Geocoder
from saans.api.schemas import (
    PLACE_QUERY_PATTERN,
    AttributionItem,
    GeocodeResponse,
    MetaResponse,
    PlanActionOut,
    PlanRequest,
    PlanResponse,
    PlanWindowsOut,
    WhatIfRequest,
    WhatIfResponse,
)
from saans.domain.aqi import compute_cpcb_aqi_for_hour
from saans.domain.catalog import load_assumptions, load_interventions
from saans.domain.exposure import compute_exposure
from saans.domain.forecast import analyze_day_forecast
from saans.domain.grap import evaluate_grap_advisory
from saans.domain.impact import evaluate_impact
from saans.domain.models import (
    AirQualityForecast,
    AqiCategory,
    ForecastWindowsResult,
    HourlyPollutants,
    InterventionChange,
    Language,
    RankedIntervention,
)
from saans.domain.recommend import select_recommendations
from saans.llm.narrator import PlanNarrator
from saans.llm.templates import (
    format_headline,
    render_action_template,
    render_community_message,
)
from saans.settings import Settings

router = APIRouter(prefix="/api/v1", tags=["saans"])


def _extract_today_hours(forecast: AirQualityForecast) -> list[HourlyPollutants]:
    """Select the 24 local hours representing today from a multi-day forecast."""
    if not forecast.hourly:
        return []
    idx = forecast.current_index if forecast.current_index is not None else len(forecast.hourly) - 1
    idx = max(0, min(idx, len(forecast.hourly) - 1))
    target_date = forecast.hourly[idx].timestamp.date()
    same_day = [h for h in forecast.hourly if h.timestamp.date() == target_date]
    if len(same_day) >= 24:
        return same_day[:24]
    if same_day:
        start = max(0, min(forecast.hourly.index(same_day[0]), len(forecast.hourly) - 24))
        return forecast.hourly[start : start + 24]
    return forecast.hourly[-24:]


def _to_action_out(
    item: RankedIntervention,
    lang: Language,
    title_override: str | None = None,
    body_override: str | None = None,
    windows: ForecastWindowsResult | None = None,
) -> PlanActionOut:
    tpl_title, tpl_body = render_action_template(item, lang, windows=windows)
    return PlanActionOut(
        id=item.id,
        category=item.category,
        title=title_override or tpl_title,
        body=body_override or tpl_body,
        effort=item.effort,
        cost=item.cost,
        impact=item.impact,
        evidence_note=item.evidence_note,
        source_url=item.source_url,
        confidence=item.confidence,
    )


def _llm_mode(settings: Settings) -> str:
    for name in settings.provider_order():
        if name == "none":
            break
        if settings.has_provider_credentials(name):
            return "llm"
    return "basic"


@router.get("/meta", response_model=MetaResponse)
def get_meta(request: Request) -> MetaResponse:
    """Return application version, assumptions version, attribution, and LLM mode."""
    settings: Settings = request.app.state.settings
    assumptions = load_assumptions()
    mode = _llm_mode(settings)
    return MetaResponse(
        app_version=settings.app_version,
        assumptions_version=assumptions.version,
        attribution=[
            AttributionItem(
                name="Copernicus Atmosphere Monitoring Service (CAMS ENSEMBLE)",
                url="https://atmosphere.copernicus.eu/",
                note="Global atmospheric composition forecast data.",
            ),
            AttributionItem(
                name="Open-Meteo Air Quality & Geocoding APIs",
                url="https://open-meteo.com/en/docs/air-quality-api",
                note="Free non-commercial hourly modelled air quality and place search.",
            ),
        ],
        llm_mode="llm" if mode == "llm" else "basic",
    )


@router.get("/geocode", response_model=GeocodeResponse)
async def search_geocode(
    request: Request,
    q: str = Query(min_length=2, max_length=80),
) -> GeocodeResponse:
    """Search matching geographic candidates (letters, spaces, hyphens, apostrophes, Devanagari)."""
    cleaned = q.strip()
    if len(cleaned) < 2 or not PLACE_QUERY_PATTERN.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "Query must be 2-80 characters using letters, spaces, "
                "hyphens, apostrophes, or Devanagari."
            ),
        )
    geocoder: Geocoder = request.app.state.geocoder
    candidates = await geocoder.search(cleaned)
    return GeocodeResponse(candidates=candidates[:8])


def _render_actions(
    actions: list[RankedIntervention],
    narration_actions: dict[str, tuple[str, str]],
    lang: Language,
    windows: ForecastWindowsResult | None = None,
) -> list[PlanActionOut]:
    return [
        _to_action_out(
            item,
            lang,
            narration_actions[item.id][0] if item.id in narration_actions else None,
            narration_actions[item.id][1] if item.id in narration_actions else None,
            windows=windows,
        )
        for item in actions
    ]


async def _build_plan_response(
    body: PlanRequest,
    forecast: AirQualityForecast,
    narrator: PlanNarrator,
) -> PlanResponse:
    assumptions = load_assumptions()
    cig_divisor = assumptions.assumptions["cigarette_equiv_ugm3_per_day"].value
    current_idx = (
        forecast.current_index if forecast.current_index is not None else len(forecast.hourly) - 1
    )
    aqi_result = compute_cpcb_aqi_for_hour(forecast.hourly, current_idx)
    aqi_val = aqi_result.aqi if aqi_result else None
    aqi_cat = aqi_result.category if aqi_result else None
    current_hour = (
        forecast.hourly[current_idx].timestamp.hour
        if forecast.hourly and forecast.current_index is not None
        else None
    )
    today_hours = _extract_today_hours(forecast)
    pm25_series = [h.pm2_5 for h in today_hours]

    windows = analyze_day_forecast(today_hours, current_category=aqi_cat, current_hour=current_hour)
    baseline = compute_exposure(body.profile, pm25_series, catalog=assumptions)
    bundle = select_recommendations(
        body.profile, aqi_cat or AqiCategory.MODERATE, pm25_series, windows=windows
    )
    narration = await narrator.narrate(
        body.profile,
        aqi_val,
        aqi_cat,
        baseline.average_breathed_ugm3,
        windows,
        bundle.actions,
        body.lang,
    )
    return PlanResponse(
        aqi=aqi_val,
        category=aqi_cat,
        dominant_pollutant=aqi_result.dominant_pollutant if aqi_result else None,
        headline=format_headline(windows.headline, body.lang),
        summary=narration.summary,
        baseline_ugm3=baseline.average_breathed_ugm3,
        cigarette_equiv_before=round(baseline.average_breathed_ugm3 / cig_divisor, 2),
        updated_at=forecast.fetched_at,
        hourly_ribbon=windows.hourly_ribbon,
        windows=PlanWindowsOut(
            ventilate=windows.ventilate,
            exercise=windows.exercise,
            commute=windows.commute,
            worst=windows.worst,
        ),
        actions=_render_actions(bundle.actions, narration.actions, body.lang, windows=windows),
        community=[_to_action_out(item, body.lang) for item in bundle.community],
        community_message=render_community_message(body.place_name, aqi_val, aqi_cat, body.lang),
        health_note=_to_action_out(bundle.health_note, body.lang) if bundle.health_note else None,
        grap=evaluate_grap_advisory(body.lat, body.lon, aqi_val),
        stale=forecast.stale,
        narration_mode="llm" if narration.narration_mode == "llm" else "basic",
    )


@router.post("/plan", response_model=PlanResponse)
async def generate_plan(request: Request, body: PlanRequest) -> PlanResponse:
    """Compute today's estimated Indian AQI, forecast windows, exposure, and narrated plan."""
    aq_source: AirQualitySource = request.app.state.air_quality_source
    narrator: PlanNarrator = request.app.state.narrator
    forecast = await aq_source.get_forecast(body.lat, body.lon)
    return await _build_plan_response(body, forecast, narrator)


def _resolve_changes(change_ids: Sequence[str]) -> list[InterventionChange]:
    catalog = load_interventions()
    by_id = {item.id: item for item in catalog.interventions}
    resolved: list[InterventionChange] = []
    for cid in change_ids:
        spec = by_id.get(cid)
        if spec is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"Unknown intervention id: {cid}",
            )
        if spec.change is not None:
            resolved.append(spec.change)
    return resolved


@router.post("/whatif", response_model=WhatIfResponse)
async def compute_whatif(request: Request, body: WhatIfRequest) -> WhatIfResponse:
    """Compute combined deterministic exposure and CO2e impact for selected changes (no LLM)."""
    aq_source: AirQualitySource = request.app.state.air_quality_source
    changes = _resolve_changes(body.changes)
    forecast = await aq_source.get_forecast(body.lat, body.lon)
    today_hours = _extract_today_hours(forecast)
    current_hour = (
        forecast.hourly[forecast.current_index].timestamp.hour
        if forecast.hourly and forecast.current_index is not None
        else None
    )
    windows = analyze_day_forecast(today_hours, current_hour=current_hour)
    pm25_series = [h.pm2_5 for h in today_hours]
    impact = evaluate_impact(body.profile, pm25_series, changes, windows=windows)
    return WhatIfResponse(impact=impact, stale=forecast.stale)
