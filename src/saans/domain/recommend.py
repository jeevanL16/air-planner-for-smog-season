"""Intervention filtering, impact scoring, and ranking (pure, deterministic)."""

from collections.abc import Sequence
from dataclasses import dataclass

from saans.domain.catalog import load_assumptions, load_interventions
from saans.domain.impact import evaluate_impact
from saans.domain.models import (
    AqiCategory,
    AssumptionsCatalog,
    EffortLevel,
    ForecastWindowsResult,
    InterventionCategory,
    InterventionPredicates,
    InterventionsCatalog,
    InterventionSpec,
    MaskType,
    RankedIntervention,
    UserProfile,
)

_AQI_SEVERITY = {
    AqiCategory.GOOD: 0,
    AqiCategory.SATISFACTORY: 1,
    AqiCategory.MODERATE: 2,
    AqiCategory.POOR: 3,
    AqiCategory.VERY_POOR: 4,
    AqiCategory.SEVERE: 5,
}

_EFFORT_WEIGHT = {
    EffortLevel.NONE: 0.5,
    EffortLevel.LOW: 1.0,
    EffortLevel.MEDIUM: 2.0,
    EffortLevel.HIGH: 4.0,
}


@dataclass(frozen=True)
class RecommendationBundle:
    """Ranked actions, community actions, and fixed health guidance."""

    actions: list[RankedIntervention]
    community: list[RankedIntervention]
    health_note: RankedIntervention | None


def _has_vulnerable_member(profile: UserProfile) -> bool:
    """Return True if household includes young children, elders, or sensitive conditions."""
    return (
        profile.household.child_under_5 > 0
        or profile.household.elder_65_plus > 0
        or profile.conditions.asthma_or_lung
        or profile.conditions.heart
        or profile.conditions.pregnancy
    )


def _matches_predicates(
    pred: InterventionPredicates,
    profile: UserProfile,
    aqi_category: AqiCategory,
) -> bool:
    """Check whether an intervention's applicability predicates hold for profile and AQI."""
    if pred.min_aqi_category and _AQI_SEVERITY[aqi_category] < _AQI_SEVERITY[pred.min_aqi_category]:
        return False
    if pred.requires_child_under_5 and profile.household.child_under_5 <= 0:
        return False
    if pred.requires_elder_65_plus and profile.household.elder_65_plus <= 0:
        return False
    if pred.requires_vulnerable_member and not _has_vulnerable_member(profile):
        return False
    if pred.requires_indoor_smoke and not profile.home.indoor_smoke:
        return False
    return _matches_home_mobility(pred, profile)


def _matches_home_mobility(pred: InterventionPredicates, profile: UserProfile) -> bool:
    """Check home, commute, exercise, and mask predicates."""
    if pred.ventilation_in is not None and profile.home.ventilation not in pred.ventilation_in:
        return False
    if pred.purifier_in is not None and profile.home.purifier not in pred.purifier_in:
        return False
    if (
        pred.max_purifier_hours is not None
        and profile.home.purifier_hours > pred.max_purifier_hours
    ):
        return False
    if pred.cooking_fuel_in is not None and profile.home.cooking_fuel not in pred.cooking_fuel_in:
        return False
    if (
        pred.commute_mode_in is not None
        and profile.mobility.commute_mode not in pred.commute_mode_in
    ):
        return False
    if (
        pred.min_commute_minutes is not None
        and profile.mobility.commute_minutes < pred.min_commute_minutes
    ):
        return False
    if pred.exercise_not_none and (
        profile.mobility.exercise == "none" or profile.mobility.exercise_minutes <= 0
    ):
        return False
    return not (pred.mask_not_n95 and profile.mask == MaskType.N95)


def _score_item(item: RankedIntervention) -> tuple[float, str]:
    """Return ranking key: higher impact per effort ranks first; tie-break by id."""
    weight = _EFFORT_WEIGHT[item.effort]
    if item.impact is None:
        return (-0.1 / weight, item.id)
    benefit = max(0.0, item.impact.delta_ugm3) + max(0.0, item.impact.co2e_kg_per_day_delta) * 2.0
    if benefit <= 0.0:
        return (-0.05 / weight, item.id)
    return (-(benefit / weight), item.id)


def _to_ranked(
    spec: InterventionSpec,
    profile: UserProfile,
    hourly_pm25: Sequence[float | None],
    windows: ForecastWindowsResult | None,
    assumptions: AssumptionsCatalog,
) -> RankedIntervention:
    impact = (
        evaluate_impact(profile, hourly_pm25, [spec.change], windows=windows, catalog=assumptions)
        if spec.change is not None
        else None
    )
    return RankedIntervention(
        id=spec.id,
        category=spec.category,
        title_key=spec.title_key,
        effort=spec.effort,
        cost=spec.cost,
        impact=impact,
        evidence_note=spec.evidence_note,
        source_url=spec.source_url,
        confidence=spec.confidence,
    )


def select_recommendations(
    profile: UserProfile,
    aqi_category: AqiCategory,
    hourly_pm25: Sequence[float | None],
    windows: ForecastWindowsResult | None = None,
    interventions_catalog: InterventionsCatalog | None = None,
    assumptions_catalog: AssumptionsCatalog | None = None,
) -> RecommendationBundle:
    """Filter, quantify, and rank top 6 actions plus up to 2 community items and health note."""
    catalog = interventions_catalog or load_interventions()
    assumptions = assumptions_catalog or load_assumptions()

    action_items: list[RankedIntervention] = []
    community_items: list[RankedIntervention] = []
    health_note: RankedIntervention | None = None

    for spec in catalog.interventions:
        if not _matches_predicates(spec.applies_when, profile, aqi_category):
            continue
        ranked = _to_ranked(spec, profile, hourly_pm25, windows, assumptions)
        if spec.category == InterventionCategory.COMMUNITY:
            community_items.append(ranked)
        elif spec.category == InterventionCategory.HEALTH:
            health_note = ranked
        else:
            action_items.append(ranked)

    action_items.sort(key=_score_item)
    max_actions = 3 if aqi_category in {AqiCategory.GOOD, AqiCategory.SATISFACTORY} else 6
    max_actions = (
        3 if aqi_category in {AqiCategory.GOOD, AqiCategory.SATISFACTORY} else 6
    )
    return RecommendationBundle(
        actions=action_items[:max_actions],
        community=community_items[:2],
        health_note=health_note,
    )
