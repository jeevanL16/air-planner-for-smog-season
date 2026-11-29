"""Intervention scenario impact, cigarette-equivalent, and CO2e calculations."""

from collections.abc import Sequence

from saans.domain.catalog import load_assumptions
from saans.domain.exposure import ScheduleOverrides, compute_exposure, lowest_confidence
from saans.domain.models import (
    AssumptionsCatalog,
    CommuteMode,
    ConfidenceLevel,
    ForecastWindowsResult,
    ImpactResult,
    InterventionChange,
    UserProfile,
)


def daily_commute_co2e_kg(
    mode: CommuteMode,
    commute_minutes: int,
    catalog: AssumptionsCatalog | None = None,
) -> tuple[float, ConfidenceLevel]:
    """Calculate daily commute emissions in kg CO2e from duration, speed, and emission factor."""
    resolved = catalog or load_assumptions()
    if mode == CommuteMode.WORK_FROM_HOME or commute_minutes <= 0:
        entry = resolved.assumptions[f"emission_{mode.value}"]
        return 0.0, entry.confidence
    speed = resolved.assumptions[f"speed_{mode.value}"]
    factor = resolved.assumptions[f"emission_{mode.value}"]
    distance_km = (commute_minutes / 60.0) * speed.value
    return distance_km * factor.value, lowest_confidence([speed.confidence, factor.confidence])


def _best_window_hours(windows: ForecastWindowsResult | None) -> frozenset[int]:
    """Return hours belonging to the primary cleanest daytime window."""
    if windows is None:
        return frozenset({14, 15})
    best = (
        windows.ventilate[0]
        if windows.ventilate
        else (windows.exercise[0] if windows.exercise else None)
    )
    if best is None:
        return frozenset({14, 15})
    return frozenset(range(best.start_hour, best.end_hour))


def _best_exercise_start(windows: ForecastWindowsResult | None) -> int:
    """Return start hour of the best exercise window."""
    if windows is not None and windows.exercise:
        return windows.exercise[0].start_hour
    return 14


def _apply_profile_mutations(updated: UserProfile, change: InterventionChange) -> None:
    """Apply direct profile field changes."""
    if change.set_mask is not None:
        updated.mask = change.set_mask
    if change.set_purifier is not None:
        updated.home.purifier = change.set_purifier
    if change.set_purifier_hours is not None:
        updated.home.purifier_hours = max(updated.home.purifier_hours, change.set_purifier_hours)
    if change.set_commute_mode is not None:
        updated.mobility.commute_mode = change.set_commute_mode
    if change.set_cooking_fuel is not None:
        updated.home.cooking_fuel = change.set_cooking_fuel
    if change.clear_indoor_smoke:
        updated.home.indoor_smoke = False


def apply_changes(
    profile: UserProfile,
    changes: Sequence[InterventionChange],
    windows: ForecastWindowsResult | None = None,
) -> tuple[UserProfile, ScheduleOverrides]:
    """Apply a sequence of intervention changes to a profile and schedule overrides."""
    updated = profile.model_copy(deep=True)
    closed_hours: set[int] = set()
    ex_start: int | None = None
    ex_indoors = False
    outdoor_scale = 1.0
    infilt_mult = 1.0
    best_hours = _best_window_hours(windows)

    for change in changes:
        _apply_profile_mutations(updated, change)
        if change.close_windows_peak:
            closed_hours.update(h for h in range(24) if h not in best_hours)
        if change.move_exercise_to_best_window:
            ex_start = _best_exercise_start(windows)
        if change.move_exercise_indoors:
            ex_indoors = True
        if change.reduce_outdoor_hours_fraction is not None:
            outdoor_scale *= 1.0 - change.reduce_outdoor_hours_fraction
        if change.indoor_infiltration_reduction is not None:
            infilt_mult *= 1.0 - change.indoor_infiltration_reduction

    overrides = ScheduleOverrides(
        closed_window_hours=frozenset(closed_hours),
        exercise_start_hour=ex_start,
        exercise_indoors=ex_indoors,
        outdoor_hours_scale=max(0.0, outdoor_scale),
        infiltration_multiplier=max(0.2, infilt_mult),
    )
    return updated, overrides


def evaluate_impact(
    profile: UserProfile,
    hourly_pm25: Sequence[float | None],
    changes: Sequence[InterventionChange],
    windows: ForecastWindowsResult | None = None,
    catalog: AssumptionsCatalog | None = None,
) -> ImpactResult:
    """Compute personal PM2.5 exposure, cigarette-equivalent, and CO2e delta for changes.

    Positive delta_ugm3 and co2e_kg_per_day_delta represent reductions achieved.
    """
    resolved = catalog or load_assumptions()
    baseline = compute_exposure(profile, hourly_pm25, catalog=resolved)
    updated_profile, overrides = apply_changes(profile, changes, windows)
    after = compute_exposure(updated_profile, hourly_pm25, overrides=overrides, catalog=resolved)

    cig_entry = resolved.assumptions["cigarette_equiv_ugm3_per_day"]
    delta_ugm3 = round(baseline.average_breathed_ugm3 - after.average_breathed_ugm3, 1)
    delta_pct = (
        round((delta_ugm3 / baseline.average_breathed_ugm3) * 100.0, 1)
        if baseline.average_breathed_ugm3 > 0.0
        else 0.0
    )

    co2_delta = 0.0
    confs = [baseline.confidence, after.confidence, cig_entry.confidence]
    if updated_profile.mobility.commute_mode != profile.mobility.commute_mode:
        # Hold trip distance constant at baseline commute distance when comparing modes.
        base_speed = resolved.assumptions[f"speed_{profile.mobility.commute_mode.value}"].value
        trip_km = (profile.mobility.commute_minutes / 60.0) * base_speed
        base_ef = resolved.assumptions[f"emission_{profile.mobility.commute_mode.value}"]
        new_ef = resolved.assumptions[f"emission_{updated_profile.mobility.commute_mode.value}"]
        co2_delta = round(trip_km * (base_ef.value - new_ef.value), 2)
        confs.extend([base_ef.confidence, new_ef.confidence])

    return ImpactResult(
        baseline_ugm3=baseline.average_breathed_ugm3,
        after_ugm3=after.average_breathed_ugm3,
        delta_ugm3=delta_ugm3,
        delta_pct=delta_pct,
        cigarette_equiv_before=round(baseline.average_breathed_ugm3 / cig_entry.value, 2),
        cigarette_equiv_after=round(after.average_breathed_ugm3 / cig_entry.value, 2),
        co2e_kg_per_day_delta=co2_delta,
        confidence=lowest_confidence(confs),
    )
