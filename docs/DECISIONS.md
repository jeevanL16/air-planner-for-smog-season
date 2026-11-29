# Architectural & Engineering Decisions

This log captures choices made when implementing the specification in `build.md`.

## 2026-11-29 — Phase 0: Scaffold & tooling

- **Specification filename**: The specification arrived in the workspace as `build (1).md`; we keep `build.md` as the canonical path referenced by `PROGRESS.md` and rename `build (1).md` to `build.md` during Phase 0 (and will move it to `docs/BUILD_SPEC.md` in Phase 7). `MASTER_PROMPT.md` was provided directly in the session prompt and not as a workspace file.
- **Virtual environment & Python 3.12**: Local development uses `uv venv --python 3.12 .venv` on Windows so local tooling matches the Python 3.12 runtime in `Dockerfile` and CI. `Makefile` targets follow GNU Make conventions for CI/Unix while local Windows verification invokes `.venv\Scripts\*` directly when `make` is unavailable.
- **Default `LLM_PROVIDERS`**: `Settings.llm_providers` defaults to `"none"` so local runs and tests work deterministically with zero API keys, while `.env.example` documents `LLM_PROVIDERS=groq,gemini,none` for deployments.
- **Secret protection in settings**: `GROQ_API_KEY`, `GEMINI_API_KEY`, and `OPENAQ_API_KEY` are modeled with `pydantic.SecretStr` so secrets cannot leak into logs, reprs, or serialized diagnostics.

## 2026-11-29 — Phase 1: Domain engine & data catalogs

- **CPCB Severe upper bound & fractional gaps**: CPCB's National AQI table leaves `Severe (401–500)` open-ended (`>250` µg/m³ for PM2.5, etc.). To preserve continuous differentiation across Stage III (`401–450`) and Stage IV (`>450`), we map operational Severe upper bounds (`380` for PM2.5, `550` for PM10/NO₂, `950` for O₃, `50` mg/m³ for CO, `2100` for SO₂, `2400` for NH₃) and cap outputs at `500`. Fractional concentrations in the 1-unit boundary gap (e.g., `30.5` between `30` and `31`) interpolate linearly across the adjacent endpoints so `compute_sub_index` is continuous and strictly monotonic.
- **Outdoor mask protection scope**: `mask_efficiency` applies to both commute hours and outdoor exercise / errand hours (not commute alone), ensuring mask changes behave consistently for remote workers or walkers.
- **Transport emission factors**: `car` (`0.17`), `two_wheeler` (`0.04`), and `bus` (`0.015` per passenger-km) use the India GHG Program / WRI India road transport factor report (`confidence: medium`); `metro` (`0.03`) remains `confidence: low` (`source_url: null`) as an operational grid-weighted estimate.
- **Delhi-NCR GRAP bounding box**: `27.9°–29.45°N, 76.5°–77.9°E` covers Delhi and core NCR cities (Gurugram, Faridabad, Noida, Ghaziabad, Sonipat, Meerut, Panipat, Bhiwadi) while excluding outside cities such as Jaipur, Agra, Mathura, Chandigarh, and Lucknow.
- **Minimum pollutant requirement**: Per `build.md` §3.1, AQI computation requires at least valid `pm2_5` or `pm10` (rather than CPCB's 3-pollutant station rule) because modelled hourly series may omit secondary pollutants.
