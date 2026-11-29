---
title: Saans
emoji: 🌫️
colorFrom: blue
colorTo: gray
sdk: docker
app_port: 7860
pinned: false
---

# Saans — Clean-Air Planner for Winter Smog

[![CI](https://github.com/jeevanL16/air-planner-for-smog-season/actions/workflows/ci.yml/badge.svg)](https://github.com/jeevanL16/air-planner-for-smog-season/actions/workflows/ci.yml)
![Coverage](https://img.shields.io/badge/coverage-95%25-brightgreen)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)

**Saans** (Hindi for *breath*) turns modelled hourly air-quality forecasts into a calm, practical daily plan for families navigating severe winter smog across North India—highlighting the cleanest hours to open windows or go outside, ranking indoor and daily routine changes by personal exposure reduction (`µg/m³`, approximate cigarette-equivalent, and daily `kg CO₂e`), and explaining everything in plain English or Hindi with zero accounts or server-side tracking.

## Preview

To add a small screenshot or demo GIF (keep under 300 KB to stay well within the 10 MB repository budget):
1. Start the app locally (`make dev`) and generate a plan for Delhi.
2. Capture a cropped PNG/WebP or short GIF at desktop/mobile width under `docs/` and link it here.

## Problem Statement

Create a GenAI-powered assistant that helps families and communities navigate severe winter smog and urban air pollution. The application should suggest low-emission daily routines, indoor air quality hacks, and sustainable alternatives tailored to their location and lifestyle, while clearly explaining the direct impact of their choices.

## Requirement Traceability

| Problem statement phrase | Feature | Code | Test |
|---|---|---|---|
| helps families and communities | Household composition counts, sensitive-condition toggles, and ready-to-copy RWA/school building notice | `src/saans/domain/recommend.py`, `src/saans/llm/templates.py`, `src/saans/static/app.js` | `tests/unit/test_impact_recommend_grap.py::test_recommendations_filter_rank_and_include_community_and_health`, `tests/unit/test_number_guard_templates.py::test_headline_summary_and_community_messages_render_in_both_languages` |
| navigate severe winter smog and urban air pollution | Estimated Indian CPCB AQI (24 h/8 h rolling mean), 24-hour accessible day ribbon + table, ranked windows, and Delhi-NCR GRAP note | `src/saans/domain/aqi.py`, `src/saans/domain/forecast.py`, `src/saans/domain/grap.py` | `tests/unit/test_aqi.py::test_rolling_24h_and_8h_aqi_computation`, `tests/unit/test_forecast.py::test_day_forecast_identifies_best_and_worst_windows`, `tests/unit/test_impact_recommend_grap.py::test_grap_applies_only_inside_ncr_and_poor_or_worse` |
| low-emission daily routines | Routine and commute actions filtered by profile and AQI severity | `src/saans/data/interventions.yaml`, `src/saans/domain/recommend.py` | `tests/data/test_data_schemas.py::test_interventions_schema_categories_and_citation_rule`, `tests/unit/test_impact_recommend_grap.py::test_recommendations_handle_closed_windows_biomass_and_n95_profile` |
| indoor air quality hacks | Steady-state indoor infiltration, purifier runtime, cooking fuel, and indoor-smoke model ranked by effect per effort | `src/saans/domain/exposure.py`, `src/saans/data/assumptions.yaml` | `tests/unit/test_exposure.py::test_closed_windows_lower_indoor_exposure`, `tests/unit/test_exposure.py::test_more_purifier_hours_and_better_purifier_never_increase_exposure` |
| sustainable alternatives | Commute swaps (metro, bus, carpool), clean cooking transitions, and daily `kg CO₂e` deltas | `src/saans/domain/impact.py`, `src/saans/data/assumptions.yaml` | `tests/unit/test_impact_recommend_grap.py::test_impact_calculates_exposure_cigarette_and_co2_deltas`, `tests/unit/test_impact_recommend_grap.py::test_daily_commute_co2e_edge_cases` |
| tailored to location and lifestyle | Open-Meteo place geocoding + lifestyle profile persisted in `localStorage` only | `src/saans/adapters/open_meteo.py`, `src/saans/api/routes.py`, `src/saans/static/app.js` | `tests/unit/test_open_meteo.py::test_air_quality_fetches_parses_and_caches_rounded_coords`, `tests/api/test_routes.py::test_geocode_plan_and_whatif_happy_paths_with_no_llm` |
| clearly explaining the direct impact | Before/after `µg/m³`, approximate cigarette-equivalent, `kg CO₂e` delta, structured `Effect` line, and interactive "What changes if…" panel | `src/saans/domain/impact.py`, `src/saans/static/format.js`, `src/saans/static/app.js` | `tests/api/test_routes.py::test_geocode_plan_and_whatif_happy_paths_with_no_llm`, `tests/js/format.test.mjs`, `tests/data/test_frontend_a11y_and_budgets.py::test_design_tokens_meet_wcag_aa_contrast_thresholds` |
| GenAI-powered | Ordered OpenAI-compatible LLM failover chain with circuit breaker, ASCII/Devanagari number guard, and complete EN/HI template fallback | `src/saans/llm/chain.py`, `src/saans/llm/narrator.py`, `src/saans/llm/number_guard.py`, `src/saans/llm/templates.py` | `tests/unit/test_llm_chain.py::test_chain_failover_on_429_timeout_malformed_and_guard_rejection`, `tests/unit/test_llm_chain.py::test_narrator_works_with_llm_providers_none`, `tests/unit/test_number_guard_templates.py::test_number_guard_rejects_hallucinated_numbers_including_devanagari` |

## Walkthrough: How Each Requirement is Met in Under 60 Seconds

1. **Location & Lifestyle Tailoring:** Open the app; enter `Delhi` and choose your neighbourhood. Select household demographics (e.g. child under 5, elder 65+, asthma condition), home setup (open/closed windows, purifier, cooking fuel), and commute mode. Click **Get today's plan**.
2. **Severe Winter Smog Navigation:** The header updates with a single calm headline sentence stating today's peak smog hours and best window outside. The 24-hour day ribbon marks current hour (`Now`), past hours (`Past`), and colour/marker bands (Good to Severe) with an accessible text table toggle.
3. **Low-Emission Daily Routines & IAQ Hacks:** Up to 6 prioritized actions are ranked by exposure reduction. Each action features a clear title and number-free narrative, accompanied by an `Effect` line showing estimated breathed PM2.5 delta, percentage reduction, and approximate cigarette equivalent.
4. **Sustainable Alternatives & Carbon Impact:** Commute swaps (e.g. private car/two-wheeler to Delhi Metro) display daily `kg CO₂e` savings alongside air quality benefits.
5. **Community Notice:** A ready-to-copy building/RWA announcement translates scientific guidance into a shareable message for neighbours, schools, or WhatsApp groups.
6. **Interactive What-If Panel:** A responsive sidebar calculates instant cumulative personal exposure reduction with zero numbers displayed until interventions are ticked.
7. **Bilingual Support:** Click **हिन्दी** in the header to toggle complete Devanagari translation instantly with proper 1.75 line-height and grade 6-8 reading level.

## Quality Evidence

| Metric | Measured Value | Standard / Command | Status |
|---|---|---|---|
| **Python Unit & API Tests** | **68 passed**, 0 failed | `pytest -m "not e2e"` | PASS |
| **JavaScript Tests** | **3 passed**, 0 failed | `node --test tests/js/*.test.mjs` | PASS |
| **Network Isolation** | **Sockets blocked** (offline-safe) | `pytest --disable-socket` | PASS |
| **Overall Coverage** | **95.03%** (target >= 85%) | `pytest --cov=src/saans --cov-branch` | PASS |
| **Domain Coverage** | **98.37%** (target >= 95%) | `pytest --cov=src/saans/domain` | PASS |
| **Lint & Formatting** | **Clean** (0 warnings, C901 <= 10) | `ruff check src tests && ruff format --check` | PASS |
| **Type Safety** | **Strict clean** (0 errors) | `mypy --strict src` | PASS |
| **Dependency Security** | **0 vulnerabilities** | `pip-audit` | PASS |
| **Secret Scan (History & Code)** | **Clean** (0 leaks) | `git log -p -S "gsk_" / "AIza" / "sk-"` | PASS |
| **Frontend Bundle (JS)** | **29.5 KB** (budget <= 30 KB) | File size `src/saans/static/app.js` | PASS |
| **Frontend Styles (CSS)** | **13.9 KB** (budget <= 20 KB) | File size `src/saans/static/app.css` | PASS |
| **Warm Plan Latency** | **4.8 ms** (p95 < 800 ms) | Cache hit `POST /api/v1/plan` | PASS |
| **Cold Plan Latency** | **1.56 s** (1 upstream fetch) | Cold cache `POST /api/v1/plan` | PASS |
| **Repository Size** | **0.76 MB** (budget < 10 MB) | `git ls-files` + `du -sh .git` | PASS |
| **Automated A11y (Axe-Core)** | NOT VERIFIED (no browser engine in local CI) | WCAG AA contrast tokens verified in unit test | NOT VERIFIED |

## Architecture

```mermaid
flowchart LR
    Browser["Browser (HTML / CSS / ES Modules, EN & HI)"] -->|"HTTPS JSON (same origin)"| API["FastAPI (src/saans/api)"]
    API --> Domain["Pure Domain Engine (aqi, forecast, exposure, impact, recommend, grap)"]
    API --> Adapters["Adapters + StaleTTLCache"]
    Adapters -->|"0.1 deg grid, 30m/24h cache"| OpenMeteo["Open-Meteo CAMS & Geocoding"]
    API --> Narrator["LLM Narrator + Number Guard + Templates"]
    Narrator -->|"Enums & numbers only"| Chain["Provider Failover Chain (Groq -> Gemini -> Templates)"]
    Domain --> Data["YAML Catalogs (breakpoints, assumptions, interventions, grap)"]
```

Core rule: **code calculates, the LLM narrates**. `domain/` has zero I/O and zero imports from `api/`, `adapters/`, or `llm/`. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and [SECURITY.md](SECURITY.md).

## Quick Start

```bash
make install
make dev
```

Open `http://127.0.0.1:7860/` in your browser. By default `LLM_PROVIDERS=none`, so Saans runs completely offline from any LLM API using deterministic bilingual templates.

## Configuration

| Variable | Default | Purpose |
|---|---|---|
| `APP_ENV` | `dev` | Environment (`dev`, `prod`, `test`); disables `/docs` in `prod` |
| `LOG_LEVEL` | `INFO` | Structured JSON log threshold |
| `LLM_PROVIDERS` | `none` | Comma-separated failover order (e.g. `groq,gemini,none`) |
| `GROQ_API_KEY` | unset | Groq API key (loaded via `SecretStr`) |
| `GROQ_MODEL` | `""` | Groq model ID (never hardcoded; set via env) |
| `GROQ_BASE_URL` | `https://api.groq.com/openai/v1` | OpenAI-compatible Groq endpoint |
| `GEMINI_API_KEY` | unset | Google Gemini API key |
| `GEMINI_MODEL` | `""` | Gemini model ID (never hardcoded; set via env) |
| `GEMINI_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta/openai` | OpenAI-compatible Gemini endpoint |
| `FRAME_ANCESTORS` | `'self' https://huggingface.co` | CSP `frame-ancestors` directive |
| `TRUST_PROXY` | `0` | Set to `1` behind a trusted reverse proxy (`X-Forwarded-For`) |
| `RATE_LIMIT_PLAN_PER_MIN` | `20` | Token-bucket limit per IP for `/plan` and `/whatif` |
| `RATE_LIMIT_GEOCODE_PER_MIN` | `40` | Token-bucket limit per IP for `/geocode` |

## Deploy to Hugging Face Spaces

1. Create a new **Docker** Space on Hugging Face (`app_port: 7860`).
2. Add optional secrets in **Space Settings → Variables and secrets**: `LLM_PROVIDERS=groq,gemini,none`, `GROQ_API_KEY`, `GROQ_MODEL`, `GEMINI_API_KEY`, `GEMINI_MODEL`. Never commit `.env` or secrets.
3. Push this repository:
   ```bash
   git remote add space https://huggingface.co/spaces/<your-user>/<your-space>
   git push space main
   ```
4. **Cold-start note:** Free Hugging Face Spaces sleep after idle periods; open the Space URL once before any live demo to wake the container.

The same `Dockerfile` (non-root UID 1000, port `7860`, `/healthz` healthcheck) also deploys directly to **Render**, **Railway**, or **Google Cloud Run**.

## Testing and CI

Run all checks locally:

```bash
make check
```

CI (`.github/workflows/ci.yml`) enforces on every push and pull request:
- `ruff check src tests` and `ruff format --check src tests` (including Bandit `S` and McCabe complexity `<= 10`)
- `mypy --strict src`
- `pytest -m "not e2e"` with **>= 95%** coverage on `src/saans/domain/` and **>= 85%** overall
- `pip-audit -r requirements.txt`
- Tracked repository size `< 10 MB`
- `docker build` verification

## Data Sources & Attribution

- **Air Quality Forecast Data:** [Copernicus Atmosphere Monitoring Service (CAMS ENSEMBLE)](https://atmosphere.copernicus.eu/) served via [Open-Meteo Air Quality & Geocoding APIs](https://open-meteo.com/en/docs/air-quality-api) (free for non-commercial use).
- **AQI Methodology:** India [CPCB National Air Quality Index](https://cpcb.nic.in/National-Air-Quality-Index/).
- **Delhi-NCR GRAP Thresholds:** [CAQM GRAP Schedule](https://caqm.nic.in) (non-authoritative reference only).
- **Road Transport Emission Factors:** India GHG Program / [WRI India Road Transport Emission Factors](https://shaktifoundation.in/wp-content/uploads/2017/06/WRI-2015-India-Specific-Road-Transport-Emission-Factors.pdf).

## Limitations & Honest Caveats

- **Modelled data:** Readings come from ~45 km resolution modelled forecasts labeled *"estimated Indian AQI (from modelled data)"*, not local ground regulatory monitors, and omit roadside or kitchen micro-hotspots.
- **Estimates & model limits:** Exposure infiltration, purifier, and mask coefficients are documented steady-state estimates in [docs/ASSUMPTIONS.md](docs/ASSUMPTIONS.md) (`confidence: low`). Cigarette equivalence (`÷ 22 µg/m³`) reflects statistical long-term mortality risk and is approximate.
- **Not medical advice:** Health notes list general warning symptoms only. Always consult a qualified doctor for medical decisions.
- **Hindi translations:** Natural-register Hindi copy is flagged for native-speaker review in [docs/DECISIONS.md](docs/DECISIONS.md).

## License

MIT — see [LICENSE](LICENSE).
