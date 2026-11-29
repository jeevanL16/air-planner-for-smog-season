"""Cached YAML catalog loaders for domain data files."""

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from saans.domain.models import (
    AqiBreakpointsCatalog,
    AssumptionsCatalog,
    GrapCatalog,
    InterventionsCatalog,
)

_DATA_DIR = Path(__file__).resolve().parent.parent / "data"


def _read_yaml(filename: str) -> dict[str, Any]:
    """Read and parse a YAML mapping file from src/saans/data/."""
    path = _DATA_DIR / filename
    with path.open("r", encoding="utf-8") as handle:
        loaded = yaml.safe_load(handle)
    if not isinstance(loaded, dict):
        msg = f"Expected mapping in {filename}"
        raise ValueError(msg)
    return loaded


@lru_cache(maxsize=1)
def load_aqi_breakpoints() -> AqiBreakpointsCatalog:
    """Load and validate CPCB AQI breakpoint definitions."""
    return AqiBreakpointsCatalog.model_validate(_read_yaml("aqi_breakpoints.yaml"))


@lru_cache(maxsize=1)
def load_assumptions() -> AssumptionsCatalog:
    """Load and validate exposure and emission assumptions."""
    return AssumptionsCatalog.model_validate(_read_yaml("assumptions.yaml"))


@lru_cache(maxsize=1)
def load_interventions() -> InterventionsCatalog:
    """Load and validate intervention recommendations catalog."""
    return InterventionsCatalog.model_validate(_read_yaml("interventions.yaml"))


@lru_cache(maxsize=1)
def load_grap_config() -> GrapCatalog:
    """Load and validate Delhi-NCR GRAP configuration."""
    return GrapCatalog.model_validate(_read_yaml("grap.yaml"))
