"""Forecast categorization and ranked daytime window selection (pure, deterministic)."""

import math
from collections.abc import Sequence

from saans.domain.aqi import aqi_to_category, compute_cpcb_aqi_for_instant, compute_sub_index
from saans.domain.models import (
    AqiCategory,
    ForecastWindowsResult,
    HeadlineSummary,
    HourlyPollutants,
    HourlyRibbonEntry,
    TimeWindow,
    WindowPurpose,
)

_DAYTIME_START_HOUR = 6
_DAYTIME_END_HOUR = 21
_WINDOW_HOURS = 2
_MAX_BEST_WINDOWS = 3


def _valid_pm25(value: float | None) -> float | None:
    """Return non-negative finite PM2.5 concentration or None."""
    if value is None or not math.isfinite(value) or value < 0.0:
        return None
    return value


def _candidate_windows(
    day_hours: Sequence[HourlyPollutants],
    purpose: WindowPurpose,
    min_hour: int = _DAYTIME_START_HOUR,
    max_hour: int = _DAYTIME_END_HOUR,
) -> list[TimeWindow]:
    """Build contiguous 2-hour candidate windows between min_hour and max_hour."""
    by_hour = {entry.timestamp.hour: entry for entry in day_hours}
    candidates: list[TimeWindow] = []
    for start in range(min_hour, max_hour - _WINDOW_HOURS + 1):
        vals: list[float] = []
        for offset in range(_WINDOW_HOURS):
            entry = by_hour.get(start + offset)
            clean = _valid_pm25(entry.pm2_5 if entry else None)
            if clean is not None:
                vals.append(clean)
        if len(vals) < _WINDOW_HOURS:
            continue
        mean_pm25 = sum(vals) / len(vals)
        mean_aqi = compute_sub_index("pm2_5", mean_pm25)
        if mean_aqi is None:
            continue
        candidates.append(
            TimeWindow(
                purpose=purpose,
                start_hour=start,
                end_hour=start + _WINDOW_HOURS,
                mean_pm2_5_ugm3=round(mean_pm25, 1),
                mean_aqi=mean_aqi,
                category=aqi_to_category(mean_aqi),
            )
        )
    return candidates


def _select_non_overlapping(
    ranked: Sequence[TimeWindow],
    limit: int = _MAX_BEST_WINDOWS,
) -> list[TimeWindow]:
    """Pick top ranked non-overlapping windows preserving priority order."""
    selected: list[TimeWindow] = []
    for window in ranked:
        overlaps = any(
            not (window.end_hour <= kept.start_hour or window.start_hour >= kept.end_hour)
            for kept in selected
        )
        if not overlaps:
            selected.append(window)
        if len(selected) >= limit:
            break
    return selected


def _build_ribbon(
    sorted_hours: Sequence[HourlyPollutants],
    primary_best: TimeWindow | None,
) -> list[HourlyRibbonEntry]:
    """Build 24 hourly ribbon entries marking the primary best window."""
    ribbon: list[HourlyRibbonEntry] = []
    for entry in sorted_hours:
        hour_local = entry.timestamp.hour
        clean_pm25 = _valid_pm25(entry.pm2_5)
        aqi_result = compute_cpcb_aqi_for_instant(entry)
        aqi = aqi_result.aqi if aqi_result is not None else None
        category = aqi_result.category if aqi_result is not None else None
        in_best = (
            primary_best is not None
            and primary_best.start_hour <= hour_local < primary_best.end_hour
        )
        ribbon.append(
            HourlyRibbonEntry(
                timestamp=entry.timestamp,
                hour_local=hour_local,
                pm2_5_ugm3=round(clean_pm25, 1) if clean_pm25 is not None else None,
                aqi=aqi,
                category=category,
                is_best_window=in_best,
            )
        )
    return ribbon


def _compute_headline(
    ribbon: Sequence[HourlyRibbonEntry],
    primary_best: TimeWindow | None,
    current_category: AqiCategory | None = None,
) -> HeadlineSummary:
    """Compute structured headline slots from today's hourly ribbon and best window."""
    elevated = {AqiCategory.POOR, AqiCategory.VERY_POOR, AqiCategory.SEVERE}
    morning_elevated = [
        entry for entry in ribbon if 6 <= entry.hour_local <= 14 and entry.category in elevated
    ]
    elevated_until = (morning_elevated[-1].hour_local + 1) % 24 if morning_elevated else None
    resolved_cat = current_category or next(
        (entry.category for entry in ribbon if entry.category is not None), None
    )
    return HeadlineSummary(
        current_category=resolved_cat,
        elevated_until_hour=elevated_until,
        best_start_hour=primary_best.start_hour if primary_best else None,
        best_end_hour=primary_best.end_hour if primary_best else None,
    )


def analyze_day_forecast(
    day_hours: Sequence[HourlyPollutants],
    current_category: AqiCategory | None = None,
    current_hour: int | None = None,
) -> ForecastWindowsResult:
    """Compute hourly ribbon categories and ranked daytime windows for 24 local hours.

    Windows are contiguous >=2 h blocks between 06:00 and 21:00 local time.
    When current_hour is provided, only windows starting at or after current_hour are considered.
    Ties break deterministically by earlier start_hour.
    """
    sorted_hours = sorted(day_hours, key=lambda h: h.timestamp)[:24]
    daytime_min = (
        max(_DAYTIME_START_HOUR, current_hour) if current_hour is not None else _DAYTIME_START_HOUR
    )
    commute_min = max(7, current_hour) if current_hour is not None else 7
    exercise = _select_non_overlapping(
        sorted(
            _candidate_windows(sorted_hours, WindowPurpose.EXERCISE, min_hour=daytime_min),
            key=lambda w: (w.mean_pm2_5_ugm3, w.start_hour),
        )
    )
    ventilate = _select_non_overlapping(
        sorted(
            _candidate_windows(sorted_hours, WindowPurpose.VENTILATE, min_hour=daytime_min),
            key=lambda w: (w.mean_pm2_5_ugm3, w.start_hour),
        )
    )
    commute = _select_non_overlapping(
        sorted(
            _candidate_windows(sorted_hours, WindowPurpose.COMMUTE, min_hour=commute_min),
            key=lambda w: (w.mean_pm2_5_ugm3, w.start_hour),
        )
    )
    worst_raw = sorted(
        _candidate_windows(sorted_hours, WindowPurpose.AVOID, min_hour=daytime_min),
        key=lambda w: (-w.mean_pm2_5_ugm3, w.start_hour),
    )
    worst = (
        worst_raw[0]
        if worst_raw and worst_raw[0].category not in {AqiCategory.GOOD, AqiCategory.SATISFACTORY}
        else None
    )
    primary_best = exercise[0] if exercise else (ventilate[0] if ventilate else None)
    ribbon = _build_ribbon(sorted_hours, primary_best)

    return ForecastWindowsResult(
        hourly_ribbon=ribbon,
        ventilate=ventilate,
        exercise=exercise,
        commute=commute,
        worst=worst,
        headline=_compute_headline(ribbon, primary_best),
    )
