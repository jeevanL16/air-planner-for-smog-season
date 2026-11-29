"""Open-Meteo Air Quality and Geocoding HTTP adapters."""

import asyncio
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import httpx

from saans.adapters.cache import StaleTTLCache
from saans.adapters.protocols import AirQualitySource, Geocoder, UpstreamServiceError
from saans.domain.models import AirQualityForecast, GeoCandidate, HourlyPollutants

_AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
_GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
_HOURLY_VARS = "pm10,pm2_5,nitrogen_dioxide,ozone,sulphur_dioxide,carbon_monoxide"
_MAX_RETRIES = 2


async def _get_json_with_retries(
    client: httpx.AsyncClient,
    url: str,
    params: dict[str, str | int | float],
    timeout_seconds: float,
    retry_base_delay: float = 0.2,
) -> dict[str, Any]:
    """Perform GET request with retries on 5xx/timeouts; fail fast on 4xx."""
    last_error: Exception | None = None
    for attempt in range(_MAX_RETRIES + 1):
        try:
            response = await client.get(url, params=params, timeout=timeout_seconds)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_error = exc
            if attempt < _MAX_RETRIES and retry_base_delay > 0.0:
                await asyncio.sleep(retry_base_delay * (2**attempt))
            continue

        if 400 <= response.status_code < 500:
            msg = f"Upstream rejected request with status {response.status_code}"
            raise UpstreamServiceError(msg)
        if response.status_code >= 500:
            last_error = UpstreamServiceError(f"Upstream returned {response.status_code}")
            if attempt < _MAX_RETRIES and retry_base_delay > 0.0:
                await asyncio.sleep(retry_base_delay * (2**attempt))
            continue

        try:
            payload = response.json()
        except ValueError as exc:
            raise UpstreamServiceError("Upstream returned invalid JSON") from exc
        if not isinstance(payload, dict):
            raise UpstreamServiceError("Upstream returned unexpected JSON structure")
        return payload

    raise UpstreamServiceError("Upstream request failed after retries") from last_error


def _safe_float(seq: Sequence[Any], idx: int) -> float | None:
    if idx >= len(seq):
        return None
    val = seq[idx]
    if isinstance(val, int | float) and not isinstance(val, bool):
        return float(val)
    return None


def _parse_hourly_series(payload: dict[str, Any]) -> tuple[list[HourlyPollutants], int]:
    """Convert Open-Meteo hourly JSON arrays into domain models and current index."""
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list):
        raise UpstreamServiceError("Missing hourly series in air-quality payload")

    offset_sec = int(payload.get("utc_offset_seconds", 0) or 0)
    local_tz = timezone(timedelta(seconds=offset_sec))
    times: list[str] = hourly["time"]
    pm25 = hourly.get("pm2_5") or []
    pm10 = hourly.get("pm10") or []
    no2 = hourly.get("nitrogen_dioxide") or []
    o3 = hourly.get("ozone") or []
    so2 = hourly.get("sulphur_dioxide") or []
    co = hourly.get("carbon_monoxide") or []

    parsed: list[HourlyPollutants] = []
    for idx, raw_ts in enumerate(times):
        dt = datetime.fromisoformat(str(raw_ts))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=local_tz)
        parsed.append(
            HourlyPollutants(
                timestamp=dt,
                pm2_5=_safe_float(pm25, idx),
                pm10=_safe_float(pm10, idx),
                no2=_safe_float(no2, idx),
                o3=_safe_float(o3, idx),
                so2=_safe_float(so2, idx),
                co=_safe_float(co, idx),
            )
        )

    now_local = datetime.now(local_tz).replace(minute=0, second=0, microsecond=0)
    current_idx = (
        min(
            range(len(parsed)), key=lambda i: abs((parsed[i].timestamp - now_local).total_seconds())
        )
        if parsed
        else 0
    )
    return parsed, current_idx


class OpenMeteoAirQualityClient(AirQualitySource):
    """Open-Meteo Air Quality API client with 0.1-degree TTL cache and stale fallback."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        timeout_seconds: float = 5.0,
        ttl_seconds: float = 1800.0,
        retry_base_delay: float = 0.2,
    ) -> None:
        self._client = client
        self._timeout = timeout_seconds
        self._retry_base_delay = retry_base_delay
        self._cache: StaleTTLCache[tuple[float, float], AirQualityForecast] = StaleTTLCache(
            maxsize=256, ttl_seconds=ttl_seconds
        )
        self._in_flight: dict[tuple[float, float], asyncio.Task[AirQualityForecast]] = {}

    async def _fetch_and_cache(self, key: tuple[float, float]) -> AirQualityForecast:
        params: dict[str, str | int | float] = {
            "latitude": key[0],
            "longitude": key[1],
            "hourly": _HOURLY_VARS,
            "timezone": "auto",
            "forecast_days": 2,
            "past_days": 1,
        }
        try:
            payload = await _get_json_with_retries(
                self._client,
                _AIR_QUALITY_URL,
                params,
                self._timeout,
                self._retry_base_delay,
            )
            hourly, current_idx = _parse_hourly_series(payload)
            forecast = AirQualityForecast(
                lat=key[0],
                lon=key[1],
                timezone=str(payload.get("timezone", "UTC")),
                fetched_at=datetime.now(UTC),
                hourly=hourly,
                stale=False,
                current_index=current_idx,
            )
            self._cache.set(key, forecast)
            return forecast
        except UpstreamServiceError:
            stale = self._cache.get_stale(key)
            if stale is not None:
                return stale.model_copy(update={"stale": True})
            raise

    async def get_forecast(self, lat: float, lon: float) -> AirQualityForecast:
        """Fetch forecast for (lat, lon) rounded to 0.1 deg, using stale fallback on failure."""
        key = (round(lat, 1), round(lon, 1))
        cached = self._cache.get_fresh(key)
        if cached is not None:
            return cached

        existing_task = self._in_flight.get(key)
        if existing_task is not None:
            return await existing_task

        task = asyncio.create_task(self._fetch_and_cache(key))
        self._in_flight[key] = task
        try:
            return await task
        finally:
            self._in_flight.pop(key, None)


class OpenMeteoGeocoder(Geocoder):
    """Open-Meteo Geocoding API client with 24-hour TTL cache and stale fallback."""

    def __init__(
        self,
        client: httpx.AsyncClient,
        timeout_seconds: float = 5.0,
        ttl_seconds: float = 86400.0,
        retry_base_delay: float = 0.2,
    ) -> None:
        self._client = client
        self._timeout = timeout_seconds
        self._retry_base_delay = retry_base_delay
        self._cache: StaleTTLCache[str, list[GeoCandidate]] = StaleTTLCache(
            maxsize=256, ttl_seconds=ttl_seconds
        )

    async def search(self, query: str) -> list[GeoCandidate]:
        """Search places by name, returning up to 8 candidates."""
        key = query.strip().lower()
        cached = self._cache.get_fresh(key)
        if cached is not None:
            return cached

        params: dict[str, str | int | float] = {
            "name": query.strip(),
            "count": 8,
            "language": "en",
            "format": "json",
        }
        try:
            payload = await _get_json_with_retries(
                self._client,
                _GEOCODING_URL,
                params,
                self._timeout,
                self._retry_base_delay,
            )
            raw_results = payload.get("results") or []
            candidates = [
                GeoCandidate(
                    id=int(item["id"]),
                    name=str(item["name"]),
                    admin1=str(item["admin1"]) if item.get("admin1") else None,
                    country=str(item.get("country", "")),
                    lat=float(item["latitude"]),
                    lon=float(item["longitude"]),
                )
                for item in raw_results[:8]
            ]
            self._cache.set(key, candidates)
            return candidates
        except UpstreamServiceError:
            stale = self._cache.get_stale(key)
            if stale is not None:
                return stale
            raise
