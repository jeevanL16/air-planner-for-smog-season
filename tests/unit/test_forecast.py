"""Unit tests for hourly forecast categorization and ranked windows."""

from datetime import UTC, datetime, timedelta

from saans.domain.forecast import analyze_day_forecast
from saans.domain.models import AqiCategory, HourlyPollutants


def _make_day(pm25_values: list[float | None]) -> list[HourlyPollutants]:
    base = datetime(2026, 11, 20, 0, 0, tzinfo=UTC)
    return [
        HourlyPollutants(timestamp=base + timedelta(hours=h), pm2_5=val)
        for h, val in enumerate(pm25_values)
    ]


def test_day_forecast_identifies_best_and_worst_windows() -> None:
    # Morning smog peak at 7-9 am (220), afternoon clean dip at 14-16 pm (45)
    pm25 = [150.0] * 24
    pm25[7] = 220.0
    pm25[8] = 220.0
    pm25[14] = 45.0
    pm25[15] = 45.0

    result = analyze_day_forecast(_make_day(pm25))
    assert len(result.hourly_ribbon) == 24
    assert result.exercise[0].start_hour == 14
    assert result.exercise[0].end_hour == 16
    assert result.exercise[0].category == AqiCategory.SATISFACTORY
    assert result.ventilate[0].start_hour == 14
    assert result.worst is not None
    assert result.worst.start_hour == 7
    assert result.worst.end_hour == 9
    assert result.hourly_ribbon[14].is_best_window is True
    assert result.hourly_ribbon[15].is_best_window is True
    assert result.hourly_ribbon[7].is_best_window is False


def test_window_ties_break_by_earlier_hour() -> None:
    # Flat PM2.5 across all hours -> earliest eligible window wins
    pm25 = [80.0] * 24
    result = analyze_day_forecast(_make_day(pm25))
    assert result.exercise[0].start_hour == 6
    assert result.commute[0].start_hour == 7
    assert result.worst is not None
    assert result.worst.start_hour == 6


def test_missing_hours_do_not_crash_window_selection() -> None:
    pm25: list[float | None] = [None] * 24
    pm25[14] = 50.0
    pm25[15] = 50.0
    result = analyze_day_forecast(_make_day(pm25))
    assert len(result.exercise) == 1
    assert result.exercise[0].start_hour == 14


def test_ribbon_and_headline_reflect_pm10_dominant_pollutant() -> None:
    base = datetime(2026, 11, 20, 0, 0, tzinfo=UTC)
    hourly = [
        HourlyPollutants(
            timestamp=base + timedelta(hours=h),
            pm2_5=25.0,  # Good if PM2.5-only
            pm10=380.0,  # Very Poor (sub-index > 300)
        )
        for h in range(24)
    ]
    result = analyze_day_forecast(hourly)
    assert result.hourly_ribbon[0].category == AqiCategory.VERY_POOR
    assert result.headline.current_category == AqiCategory.VERY_POOR


def test_windows_filter_from_current_hour_and_worst_requires_moderate_or_worse() -> None:
    # Cleanest hours are 8-10 (35 ug/m3), but current_hour=12 -> must pick from 12 onward
    pm25 = [150.0] * 24
    pm25[8] = 35.0
    pm25[9] = 35.0
    pm25[16] = 65.0
    pm25[17] = 65.0
    result = analyze_day_forecast(_make_day(pm25), current_hour=12)
    assert all(w.start_hour >= 12 for w in result.exercise)
    assert all(w.start_hour >= 12 for w in result.ventilate)
    assert all(w.start_hour >= 12 for w in result.commute)
    assert result.exercise[0].start_hour == 16

    # All Good/Satisfactory day -> worst must be None
    clean_pm25 = [25.0] * 24
    clean_result = analyze_day_forecast(_make_day(clean_pm25), current_hour=8)
    assert clean_result.worst is None
