"""Unit tests for Open-Meteo adapters, retries, TTL caching, and stale fallback."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx

from saans.adapters.open_meteo import OpenMeteoAirQualityClient, OpenMeteoGeocoder
from saans.adapters.protocols import UpstreamServiceError


def _sample_aq_payload() -> dict[str, object]:
    now_hour = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    start = now_hour - timedelta(hours=24)
    times = [(start + timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(48)]
    return {
        "timezone": "Asia/Kolkata",
        "utc_offset_seconds": 19800,
        "hourly": {
            "time": times,
            "pm2_5": [115.0 + (i % 5) for i in range(48)],
            "pm10": [210.0 for _ in range(48)],
            "nitrogen_dioxide": [45.0 for _ in range(48)],
            "ozone": [35.0 for _ in range(48)],
            "sulphur_dioxide": [12.0 for _ in range(48)],
            "carbon_monoxide": [1200.0 for _ in range(48)],
        },
    }


@respx.mock
async def test_air_quality_fetches_parses_and_caches_rounded_coords() -> None:
    route = respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        return_value=httpx.Response(200, json=_sample_aq_payload())
    )
    async with httpx.AsyncClient() as http:
        client = OpenMeteoAirQualityClient(http, retry_base_delay=0.0)
        first = await client.get_forecast(28.6139, 77.2090)
        # 28.64, 77.24 round to the same (28.6, 77.2) bucket
        second = await client.get_forecast(28.64, 77.24)

    assert route.call_count == 1
    assert first.stale is False
    assert len(first.hourly) == 48
    assert first.current_index is not None
    assert second.lat == 28.6
    assert second.lon == 77.2


@respx.mock
async def test_air_quality_retries_5xx_then_succeeds() -> None:
    route = respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        side_effect=[
            httpx.Response(502),
            httpx.Response(503),
            httpx.Response(200, json=_sample_aq_payload()),
        ]
    )
    async with httpx.AsyncClient() as http:
        client = OpenMeteoAirQualityClient(http, retry_base_delay=0.0)
        forecast = await client.get_forecast(28.6, 77.2)

    assert route.call_count == 3
    assert len(forecast.hourly) == 48


@respx.mock
async def test_air_quality_never_retries_4xx_and_raises_on_cold_cache() -> None:
    route = respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        return_value=httpx.Response(400)
    )
    async with httpx.AsyncClient() as http:
        client = OpenMeteoAirQualityClient(http, retry_base_delay=0.0)
        with pytest.raises(UpstreamServiceError):
            await client.get_forecast(28.6, 77.2)

    assert route.call_count == 1


@respx.mock
async def test_air_quality_serves_stale_cache_when_upstream_fails_after_ttl() -> None:
    route = respx.get("https://air-quality-api.open-meteo.com/v1/air-quality").mock(
        side_effect=[
            httpx.Response(200, json=_sample_aq_payload()),
            httpx.TimeoutException("timed out"),
            httpx.TimeoutException("timed out"),
            httpx.TimeoutException("timed out"),
        ]
    )
    async with httpx.AsyncClient() as http:
        client = OpenMeteoAirQualityClient(http, ttl_seconds=0.0, retry_base_delay=0.0)
        fresh = await client.get_forecast(28.6, 77.2)
        stale = await client.get_forecast(28.6, 77.2)

    assert fresh.stale is False
    assert stale.stale is True
    assert len(stale.hourly) == 48
    assert route.call_count == 4


@respx.mock
async def test_geocoder_returns_candidates_empty_and_stale_fallback() -> None:
    route = respx.get("https://geocoding-api.open-meteo.com/v1/search").mock(
        side_effect=[
            httpx.Response(
                200,
                json={
                    "results": [
                        {
                            "id": 1273294,
                            "name": "Delhi",
                            "admin1": "Delhi",
                            "country": "India",
                            "latitude": 28.65195,
                            "longitude": 77.23149,
                        }
                    ]
                },
            ),
            httpx.Response(500),
            httpx.Response(500),
            httpx.Response(500),
            httpx.Response(200, json={}),
        ]
    )
    async with httpx.AsyncClient() as http:
        geocoder = OpenMeteoGeocoder(http, ttl_seconds=0.0, retry_base_delay=0.0)
        first = await geocoder.search("Delhi")
        fallback = await geocoder.search("delhi")
        empty = await geocoder.search("NoSuchPlaceXYZ")

    assert len(first) == 1
    assert first[0].name == "Delhi"
    assert fallback == first
    assert empty == []
    assert route.call_count == 5


@respx.mock
async def test_geocoder_raises_on_cold_cache_failure_and_invalid_json() -> None:
    respx.get("https://geocoding-api.open-meteo.com/v1/search").mock(
        side_effect=[
            httpx.Response(200, text="not-json"),
            httpx.Response(404),
        ]
    )
    async with httpx.AsyncClient() as http:
        geocoder = OpenMeteoGeocoder(http, retry_base_delay=0.0)
        with pytest.raises(UpstreamServiceError):
            await geocoder.search("Delhi")
        with pytest.raises(UpstreamServiceError):
            await geocoder.search("Noida")
