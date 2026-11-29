# Architecture

Saans separates deterministic air-quality and exposure calculations from I/O and AI wording generation.

## Layered Design

```
Browser (HTML / CSS / ES modules, EN & HI)
   │  same-origin JSON (CSP: default-src 'self')
FastAPI App (src/saans/main.py)
   ├── api/       routes, strict Pydantic schemas, security middleware, problem-JSON errors
   ├── domain/    pure deterministic calculations (zero I/O, zero outward imports)
   ├── adapters/  typing.Protocol interfaces + Open-Meteo httpx client + StaleTTLCache
   └── llm/       ordered failover chain, circuit breaker, narrator, number guard, EN/HI templates
Data (YAML in src/saans/data/)
   └── aqi_breakpoints.yaml, assumptions.yaml, interventions.yaml, grap.yaml
```

### Dependency Boundaries
- `domain/` imports nothing from `api/`, `adapters/`, or `llm/` (enforced by an AST test in `tests/data/test_data_schemas.py`).
- `settings.py` (`pydantic-settings`) is the single reader of environment variables.
- External services are behind `typing.Protocol` interfaces (`AirQualitySource`, `Geocoder`, `ChatJsonProvider`) so unit and API tests inject fakes cleanly.

## Request Lifecycle

1. **`GET /api/v1/geocode?q=`**: Validates 2–80 safe characters (Latin, spaces, hyphens, apostrophes, Devanagari), checks 24 h cache, queries Open-Meteo Geocoding, returns up to 8 `GeoCandidate` records.
2. **`POST /api/v1/plan`**:
   - Fetches 48–72 h pollutant series (`past_days=1, forecast_days=2`) cached at `0.1°` grid resolution for 30 min (or returns stale cache marked `stale: true` on upstream outage).
   - `domain/aqi.py` computes 24 h / 8 h rolling means, converts CO `µg/m³ -> mg/m³`, interpolates CPCB sub-indices, and picks max sub-index.
   - `domain/forecast.py` categorizes today's 24 local hours, ranks contiguous `>= 2 h` windows (`06:00–21:00`) for `exercise`, `ventilate`, `commute`, and `worst`, and builds deterministic headline slots.
   - `domain/exposure.py` & `domain/recommend.py` compute baseline personal exposure (`µg/m³`), filter applicable interventions from `interventions.yaml`, quantify `ImpactResult` for each, and rank top 6 actions + up to 2 `community` items + fixed `health` note.
   - `domain/grap.py` checks the Delhi-NCR bounding box and adds a non-authoritative GRAP note when `aqi >= 201`.
   - `llm/narrator.py` tries configured providers (`LLM_PROVIDERS`), runs `number_guard` (supporting Latin and Devanagari digits) on the summary and every action, and falls back item-by-item or completely to `llm/templates.py`.
3. **`POST /api/v1/whatif`**: Pure engine endpoint (no LLM). Applies selected `intervention_id` changes simultaneously and returns combined exposure, cigarette-equivalent, and daily `kg CO₂e` deltas.
