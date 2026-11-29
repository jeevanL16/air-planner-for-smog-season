"""Unit tests for CPCB National AQI calculation, rolling means, and CO conversion."""

import math
from datetime import UTC, datetime, timedelta

from saans.domain.aqi import (
    aqi_to_category,
    co_ugm3_to_mgm3,
    compute_cpcb_aqi_for_hour,
    compute_cpcb_aqi_from_means,
    compute_sub_index,
    rolling_mean,
)
from saans.domain.models import AqiCategory, HourlyPollutants


def test_pm25_cpcb_boundaries_and_categories() -> None:
    assert compute_sub_index("pm2_5", 0.0) == 0
    assert compute_sub_index("pm2_5", 30.0) == 50
    assert compute_sub_index("pm2_5", 31.0) == 51
    assert compute_sub_index("pm2_5", 60.0) == 100
    assert compute_sub_index("pm2_5", 61.0) == 101
    assert compute_sub_index("pm2_5", 90.0) == 200
    assert compute_sub_index("pm2_5", 120.0) == 300
    assert compute_sub_index("pm2_5", 250.0) == 400
    assert compute_sub_index("pm2_5", 251.0) == 401
    assert compute_sub_index("pm2_5", 500.0) == 500

    assert aqi_to_category(50) == AqiCategory.GOOD
    assert aqi_to_category(51) == AqiCategory.SATISFACTORY
    assert aqi_to_category(101) == AqiCategory.MODERATE
    assert aqi_to_category(201) == AqiCategory.POOR
    assert aqi_to_category(301) == AqiCategory.VERY_POOR
    assert aqi_to_category(401) == AqiCategory.SEVERE


def test_fractional_gap_between_bands_interpolates_smoothly() -> None:
    mid = compute_sub_index("pm2_5", 30.5)
    assert mid is not None
    assert 50 <= mid <= 51
    assert compute_sub_index("pm2_5", None) is None
    assert compute_sub_index("pm2_5", -5.0) is None
    assert compute_sub_index("pm2_5", math.nan) is None
    assert compute_sub_index("unknown_pollutant", 50.0) is None


def test_overall_aqi_uses_max_of_sub_indices() -> None:
    result = compute_cpcb_aqi_from_means({"pm2_5": 45.0, "pm10": 300.0, "no2": 30.0})
    assert result is not None
    assert result.dominant_pollutant == "pm10"
    assert result.aqi == compute_sub_index("pm10", 300.0)
    assert result.category == AqiCategory.POOR


def test_missing_pm_returns_none_without_crashing() -> None:
    assert compute_cpcb_aqi_from_means({"no2": 50.0, "o3": 60.0}) is None
    assert compute_cpcb_aqi_for_hour([], 0) is None
    assert compute_cpcb_aqi_for_hour([HourlyPollutants(timestamp=datetime.now(UTC))], 5) is None


def test_co_conversion_and_rolling_mean() -> None:
    assert co_ugm3_to_mgm3(1500.0) == 1.5
    assert rolling_mean([10.0, None, 20.0], 24, 2) == 15.0
    assert rolling_mean([None, None], 24, 1) is None
    assert rolling_mean([], 24, 0) is None


def test_rolling_24h_and_8h_aqi_computation() -> None:
    base = datetime(2026, 11, 15, 0, 0, tzinfo=UTC)
    hourly = [
        HourlyPollutants(
            timestamp=base + timedelta(hours=i),
            pm2_5=100.0 if i < 24 else 110.0,
            pm10=150.0,
            co=2000.0,  # 2.0 mg/m3 -> Satisfactory (100)
            o3=40.0,
        )
        for i in range(25)
    ]
    result = compute_cpcb_aqi_for_hour(hourly, 24)
    assert result is not None
    assert "pm2_5" in result.sub_indices
    assert "co" in result.sub_indices
    assert result.sub_indices["co"] == 100
    assert result.dominant_pollutant == "pm2_5"
    assert result.category == AqiCategory.POOR
