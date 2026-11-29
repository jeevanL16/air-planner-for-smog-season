"""India CPCB National Air Quality Index (NAQI) calculation functions."""

import math
from collections.abc import Sequence

from saans.domain.catalog import load_aqi_breakpoints
from saans.domain.models import (
    AqiBreakpointsCatalog,
    AqiCategory,
    AqiResult,
    HourlyPollutants,
    PollutantBreakpoints,
)

_POLLUTANT_PRIORITY: tuple[str, ...] = ("pm2_5", "pm10", "no2", "o3", "co", "so2", "nh3")


def co_ugm3_to_mgm3(co_ugm3: float) -> float:
    """Convert CO concentration from ug/m3 to mg/m3."""
    return co_ugm3 / 1000.0


def aqi_to_category(aqi: int) -> AqiCategory:
    """Map an integer CPCB AQI value (0-500) to its health category."""
    if aqi <= 50:
        return AqiCategory.GOOD
    if aqi <= 100:
        return AqiCategory.SATISFACTORY
    if aqi <= 200:
        return AqiCategory.MODERATE
    if aqi <= 300:
        return AqiCategory.POOR
    if aqi <= 400:
        return AqiCategory.VERY_POOR
    return AqiCategory.SEVERE


def _interpolate_band(
    concentration: float,
    bp_lo: float,
    bp_hi: float,
    i_lo: int,
    i_hi: int,
) -> int:
    """Compute rounded linear interpolation clamped to [0, 500]."""
    raw = ((i_hi - i_lo) / (bp_hi - bp_lo)) * (concentration - bp_lo) + i_lo
    return max(0, min(500, round(raw)))


def compute_sub_index(
    pollutant: str,
    concentration: float | None,
    catalog: AqiBreakpointsCatalog | None = None,
) -> int | None:
    """Compute CPCB AQI sub-index for one pollutant; returns None for invalid or missing values.

    Concentrations are in ug/m3 except 'co' which is in mg/m3.
    Values above the top Severe breakpoint are capped at 500.
    """
    if concentration is None or not math.isfinite(concentration) or concentration < 0.0:
        return None
    resolved = catalog or load_aqi_breakpoints()
    spec: PollutantBreakpoints | None = resolved.pollutants.get(pollutant)
    if spec is None or not spec.bands:
        return None

    prev_band = None
    for band in spec.bands:
        if prev_band is not None and prev_band.bp_hi < concentration < band.bp_lo:
            return _interpolate_band(
                concentration, prev_band.bp_hi, band.bp_lo, prev_band.i_hi, band.i_lo
            )
        if band.bp_lo <= concentration <= band.bp_hi:
            return _interpolate_band(concentration, band.bp_lo, band.bp_hi, band.i_lo, band.i_hi)
        prev_band = band

    return 500


def rolling_mean(
    values: Sequence[float | None],
    window_hours: int,
    end_index: int,
) -> float | None:
    """Compute rolling arithmetic mean over valid non-negative finite readings up to end_index."""
    if not values or end_index < 0 or end_index >= len(values) or window_hours <= 0:
        return None
    start_index = max(0, end_index - window_hours + 1)
    valid = [
        val
        for val in values[start_index : end_index + 1]
        if val is not None and math.isfinite(val) and val >= 0.0
    ]
    if not valid:
        return None
    return sum(valid) / len(valid)


def compute_cpcb_aqi_from_means(
    means: dict[str, float | None],
    catalog: AqiBreakpointsCatalog | None = None,
) -> AqiResult | None:
    """Compute overall CPCB AQI from pre-averaged pollutant concentrations (CO in mg/m3).

    Requires valid PM2.5 or PM10 data; returns None if neither is available.
    """
    resolved = catalog or load_aqi_breakpoints()
    sub_indices: dict[str, int] = {}
    for pollutant in _POLLUTANT_PRIORITY:
        sub = compute_sub_index(pollutant, means.get(pollutant), resolved)
        if sub is not None:
            sub_indices[pollutant] = sub

    if "pm2_5" not in sub_indices and "pm10" not in sub_indices:
        return None

    dominant = max(_POLLUTANT_PRIORITY, key=lambda p: sub_indices.get(p, -1))
    overall = sub_indices[dominant]
    return AqiResult(
        aqi=overall,
        category=aqi_to_category(overall),
        dominant_pollutant=dominant,
        sub_indices=sub_indices,
    )


def compute_cpcb_aqi_for_hour(
    hourly: Sequence[HourlyPollutants],
    target_index: int,
    catalog: AqiBreakpointsCatalog | None = None,
) -> AqiResult | None:
    """Compute CPCB AQI at target_index using 24h/8h rolling means and CO ug/m3->mg/m3 conversion.

    Returns None when neither PM2.5 nor PM10 has valid observations in the trailing window.
    """
    resolved = catalog or load_aqi_breakpoints()
    if not hourly or target_index < 0 or target_index >= len(hourly):
        return None

    means: dict[str, float | None] = {}
    for pollutant, spec in resolved.pollutants.items():
        series: list[float | None] = []
        for entry in hourly:
            raw_value: float | None = getattr(entry, pollutant, None)
            if pollutant == "co" and raw_value is not None and math.isfinite(raw_value):
                series.append(co_ugm3_to_mgm3(raw_value))
            else:
                series.append(raw_value)
        means[pollutant] = rolling_mean(series, spec.averaging_hours, target_index)

    return compute_cpcb_aqi_from_means(means, resolved)


def compute_cpcb_aqi_for_instant(
    entry: HourlyPollutants,
    catalog: AqiBreakpointsCatalog | None = None,
) -> AqiResult | None:
    """Compute CPCB AQI for a single hour's pollutants using max of sub-indices."""
    means: dict[str, float | None] = {}
    for pollutant in _POLLUTANT_PRIORITY:
        raw_value: float | None = getattr(entry, pollutant, None)
        if pollutant == "co" and raw_value is not None and math.isfinite(raw_value):
            means[pollutant] = co_ugm3_to_mgm3(raw_value)
        else:
            means[pollutant] = raw_value
    return compute_cpcb_aqi_from_means(means, catalog)
