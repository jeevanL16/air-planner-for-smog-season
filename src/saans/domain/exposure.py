"""Steady-state personal PM2.5 exposure model (pure, deterministic)."""

import math
from collections.abc import Sequence
from dataclasses import dataclass

from saans.domain.catalog import load_assumptions
from saans.domain.models import (
    AssumptionsCatalog,
    CommuteMode,
    ConfidenceLevel,
    CoolingMode,
    ExerciseIntensity,
    ExerciseTimeBand,
    ExposureBreakdown,
    UserProfile,
    VentilationMode,
)

_CONFIDENCE_RANK = {
    ConfidenceLevel.LOW: 0,
    ConfidenceLevel.MEDIUM: 1,
    ConfidenceLevel.HIGH: 2,
}

_EXERCISE_BAND_HOURS = {
    ExerciseTimeBand.EARLY_MORNING: 6,
    ExerciseTimeBand.MORNING: 8,
    ExerciseTimeBand.AFTERNOON: 14,
    ExerciseTimeBand.EVENING: 18,
}


@dataclass(frozen=True)
class ScheduleOverrides:
    """Optional schedule adjustments applied by interventions or what-if scenarios."""

    closed_window_hours: frozenset[int] = frozenset()
    exercise_start_hour: int | None = None
    exercise_indoors: bool = False
    outdoor_hours_scale: float = 1.0
    infiltration_multiplier: float = 1.0


def lowest_confidence(levels: Sequence[ConfidenceLevel]) -> ConfidenceLevel:
    """Return the lowest confidence rating across a sequence of assumptions."""
    if not levels:
        return ConfidenceLevel.LOW
    return min(levels, key=lambda c: _CONFIDENCE_RANK[c])


def _get_val(catalog: AssumptionsCatalog, key: str) -> tuple[float, ConfidenceLevel]:
    entry = catalog.assumptions[key]
    return entry.value, entry.confidence


def _infiltration_factor(
    profile: UserProfile,
    hour: int,
    overrides: ScheduleOverrides,
    catalog: AssumptionsCatalog,
) -> tuple[float, ConfidenceLevel]:
    vent = (
        VentilationMode.CLOSED
        if hour in overrides.closed_window_hours
        else profile.home.ventilation
    )
    if vent == VentilationMode.OPEN:
        val, conf = _get_val(catalog, "infiltration_windows_open")
    elif profile.home.cooling == CoolingMode.AC:
        val, conf = _get_val(catalog, "infiltration_windows_closed_ac")
    else:
        val, conf = _get_val(catalog, "infiltration_windows_closed_no_ac")
    return val * overrides.infiltration_multiplier, conf


def _indoor_increment(
    profile: UserProfile,
    catalog: AssumptionsCatalog,
) -> tuple[float, list[ConfidenceLevel]]:
    cook_key = f"indoor_increment_cooking_{profile.home.cooking_fuel.value}"
    cook_val, cook_conf = _get_val(catalog, cook_key)
    confs = [cook_conf]
    total = cook_val
    if profile.home.indoor_smoke:
        smoke_val, smoke_conf = _get_val(catalog, "indoor_increment_smoke")
        total += smoke_val
        confs.append(smoke_conf)
    return total, confs


def _allocate_block(
    bucket: list[float],
    start_hour: int,
    total_hours: float,
    free_capacity: list[float],
) -> None:
    """Allocate total_hours sequentially starting at start_hour without exceeding free capacity."""
    remaining = max(0.0, total_hours)
    offset = 0
    while remaining > 1e-9 and offset < 24:
        h = (start_hour + offset) % 24
        take = min(remaining, free_capacity[h])
        bucket[h] += take
        free_capacity[h] -= take
        remaining -= take
        offset += 1


def _build_time_budget(
    profile: UserProfile,
    overrides: ScheduleOverrides,
    catalog: AssumptionsCatalog,
) -> tuple[list[float], list[float], list[float], list[float]]:
    """Return per-hour fractions (commute, exercise, other_outdoor, indoor) for 24 hours."""
    free = [1.0] * 24
    commute = [0.0] * 24
    exercise = [0.0] * 24
    other_outdoor = [0.0] * 24

    if (
        profile.mobility.exercise != ExerciseIntensity.NONE
        and profile.mobility.exercise_minutes > 0
    ):
        ex_hours = profile.mobility.exercise_minutes / 60.0
        start_h = (
            overrides.exercise_start_hour
            if overrides.exercise_start_hour is not None
            else _EXERCISE_BAND_HOURS[profile.mobility.exercise_time]
        )
        _allocate_block(exercise, start_h, ex_hours, free)

    if (
        profile.mobility.commute_mode != CommuteMode.WORK_FROM_HOME
        and profile.mobility.commute_minutes > 0
    ):
        half_commute = (profile.mobility.commute_minutes / 60.0) / 2.0
        _allocate_block(commute, 8, half_commute, free)
        _allocate_block(commute, 18, half_commute, free)

    base_outdoor, _ = _get_val(catalog, "other_outdoor_hours_per_day")
    _allocate_block(other_outdoor, 13, base_outdoor * overrides.outdoor_hours_scale, free)

    indoor = [max(0.0, free[h]) for h in range(24)]
    return commute, exercise, other_outdoor, indoor


def _sanitize_hourly_pm25(hourly_pm25: Sequence[float | None]) -> list[float]:
    """Produce a 24-hour non-negative PM2.5 series, filling isolated gaps with valid mean."""
    valid = [v for v in hourly_pm25[:24] if v is not None and math.isfinite(v) and v >= 0.0]
    fallback = sum(valid) / len(valid) if valid else 0.0
    series = [
        v if v is not None and math.isfinite(v) and v >= 0.0 else fallback for v in hourly_pm25[:24]
    ]
    while len(series) < 24:
        series.append(fallback)
    return series


def _hour_breathed(
    c_out: float,
    infilt: float,
    pur_eff: float,
    pur_frac: float,
    mask_eff: float,
    commute_factor: float,
    inc_val: float,
    exercise_indoors: bool,
    fractions: tuple[float, float, float, float],
    inhalations: tuple[float, float, float],
) -> tuple[float, float]:
    """Return weighted exposure numerator and inhalation-hours denominator for one hour."""
    ind_f, comm_f, ex_f, other_f = fractions
    rest_inh, comm_inh, ex_inh = inhalations
    c_ind = c_out * infilt * (1.0 - pur_eff * pur_frac) + inc_val
    c_comm = c_out * commute_factor * (1.0 - mask_eff)
    c_ex = c_ind if exercise_indoors else c_out * (1.0 - mask_eff)
    c_other = c_out * (1.0 - mask_eff)

    num = (
        c_ind * rest_inh * ind_f
        + c_comm * comm_inh * comm_f
        + c_ex * ex_inh * ex_f
        + c_other * rest_inh * other_f
    )
    den = rest_inh * ind_f + comm_inh * comm_f + ex_inh * ex_f + rest_inh * other_f
    return num, den


def _load_profile_coeffs(
    profile: UserProfile,
    catalog: AssumptionsCatalog,
) -> tuple[float, float, float, float, float, tuple[float, float, float], list[ConfidenceLevel]]:
    """Extract purifier, mask, commute, indoor increment, and inhalation coefficients."""
    pur_eff, pur_conf = _get_val(catalog, f"purifier_efficiency_{profile.home.purifier.value}")
    pur_frac = min(1.0, max(0.0, profile.home.purifier_hours / 24.0))
    mask_eff, mask_conf = _get_val(catalog, f"mask_efficiency_{profile.mask.value}")
    comm_factor, comm_conf = _get_val(
        catalog, f"commute_factor_{profile.mobility.commute_mode.value}"
    )
    inc_val, inc_confs = _indoor_increment(profile, catalog)
    rest_inh, _ = _get_val(catalog, "inhalation_rest")
    ex_inh, _ = _get_val(catalog, _exercise_inhalation_key(profile.mobility.exercise))
    comm_inh_key = (
        "inhalation_commute_active"
        if profile.mobility.commute_mode == CommuteMode.WALK_CYCLE
        else "inhalation_rest"
    )
    comm_inh, _ = _get_val(catalog, comm_inh_key)
    confs = [pur_conf, mask_conf, comm_conf, *inc_confs]
    return pur_eff, pur_frac, mask_eff, comm_factor, inc_val, (rest_inh, comm_inh, ex_inh), confs


def compute_exposure(
    profile: UserProfile,
    hourly_pm25: Sequence[float | None],
    overrides: ScheduleOverrides | None = None,
    catalog: AssumptionsCatalog | None = None,
) -> ExposureBreakdown:
    """Compute 24-hour steady-state weighted PM2.5 exposure (ug/m3) for a profile."""
    resolved = catalog or load_assumptions()
    sched = overrides or ScheduleOverrides()
    outdoor = _sanitize_hourly_pm25(hourly_pm25)
    pur_eff, pur_frac, mask_eff, comm_factor, inc_val, inhalations, used_confs = (
        _load_profile_coeffs(profile, resolved)
    )
    comm_h, ex_h, other_h, ind_h = _build_time_budget(profile, sched, resolved)
    hourly_breathed: list[float] = []
    weighted_sum = 0.0
    weight_total = 0.0

    for h in range(24):
        infilt, inf_conf = _infiltration_factor(profile, h, sched, resolved)
        used_confs.append(inf_conf)
        h_num, h_den = _hour_breathed(
            outdoor[h],
            infilt,
            pur_eff,
            pur_frac,
            mask_eff,
            comm_factor,
            inc_val,
            sched.exercise_indoors,
            (ind_h[h], comm_h[h], ex_h[h], other_h[h]),
            inhalations,
        )
        hourly_breathed.append(round(h_num / h_den, 2) if h_den > 0 else 0.0)
        weighted_sum += h_num
        weight_total += h_den

    avg = round(weighted_sum / weight_total, 1) if weight_total > 0 else 0.0
    return ExposureBreakdown(
        average_breathed_ugm3=avg,
        hourly_breathed_ugm3=hourly_breathed,
        confidence=lowest_confidence(used_confs),
    )


def _exercise_inhalation_key(intensity: ExerciseIntensity) -> str:
    if intensity == ExerciseIntensity.RUN_OR_SPORT:
        return "inhalation_run_or_sport"
    if intensity == ExerciseIntensity.WALK:
        return "inhalation_walk"
    return "inhalation_rest"
