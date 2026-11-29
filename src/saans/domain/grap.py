"""Delhi-NCR GRAP advisory mapping (pure, deterministic)."""

from saans.domain.catalog import load_grap_config
from saans.domain.models import GrapAdvisory, GrapCatalog


def is_in_ncr_bbox(lat: float, lon: float, catalog: GrapCatalog | None = None) -> bool:
    """Return True when (lat, lon) lies inside the configured Delhi-NCR bounding box."""
    bbox = (catalog or load_grap_config()).ncr_bounding_box
    return bbox.lat_min <= lat <= bbox.lat_max and bbox.lon_min <= lon <= bbox.lon_max


def evaluate_grap_advisory(
    lat: float,
    lon: float,
    aqi: int | None,
    catalog: GrapCatalog | None = None,
) -> GrapAdvisory | None:
    """Return non-authoritative GRAP advisory for NCR locations at Poor or worse AQI."""
    if aqi is None:
        return None
    resolved = catalog or load_grap_config()
    if not is_in_ncr_bbox(lat, lon, resolved):
        return None

    for band in resolved.stages:
        upper_ok = band.aqi_max is None or aqi <= band.aqi_max
        if aqi >= band.aqi_min and upper_ok:
            return GrapAdvisory(
                stage=band.stage,
                category_label=band.category_label,
                aqi_min=band.aqi_min,
                aqi_max=band.aqi_max,
                message=(
                    f"At this reading, GRAP Stage {band.stage} is typically invoked. "
                    "Check CAQM for orders currently in force."
                ),
                version=resolved.version,
                effective_date=resolved.effective_date,
                source_url=resolved.source_url,
            )
    return None
