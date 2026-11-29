"""Adapter protocols and upstream error types."""

from typing import Protocol

from saans.domain.models import AirQualityForecast, GeoCandidate


class UpstreamServiceError(Exception):
    """Raised when an external service fails and no cached fallback is available."""


class AirQualitySource(Protocol):
    """Protocol for air-quality forecast providers."""

    async def get_forecast(self, lat: float, lon: float) -> AirQualityForecast:
        """Fetch hourly air-quality series centered around today for (lat, lon)."""
        ...


class Geocoder(Protocol):
    """Protocol for place-name geocoders."""

    async def search(self, query: str) -> list[GeoCandidate]:
        """Return up to 8 matching geographic candidates for a place query."""
        ...
