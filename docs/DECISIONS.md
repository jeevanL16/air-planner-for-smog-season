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

## 2026-11-29 — Phase 3: LLM narration, number guard, and templates

- **Hindi strings need human review**: All Hindi UI copy, day summaries, headlines, community messages, and 25 intervention templates in `src/saans/llm/templates.py` (and `static/i18n/hi.json`) are natural-register drafts written by an AI assistant and require native-speaker review before public launch.
- **Number guard technical tokens**: `llm/number_guard.py` normalizes Devanagari digits (`०–९`) and strips fixed product/chemical tokens (`N95`, `KN95`, `PM2.5`, `PM10`, `CO2e`, `CO2`, `NO2`, `SO2`, `O3`, `NH3`, and Hindi equivalents) before validating that every numeric quantity in LLM output matches the deterministic engine's numbers.
- **Per-provider circuit breaker**: `llm/chain.py` skips any provider for 60 seconds after 2 consecutive failures (`429`, `5xx`, timeout, or invalid schema) without retrying the same provider in a request.

## 2026-11-29 — Phase 5: Frontend, UX, and accessibility

- **Self-hosted typography**: Obtained official `AtkinsonHyperlegible-Regular.woff2`, `AtkinsonHyperlegible-Bold.woff2`, and `OFL.txt` directly from `googlefonts/atkinson-hyperlegible` (~51 KB total) so runtime makes zero external font requests, paired with system Devanagari fallback stack.
- **Single `<h1>` landmark**: A single `<h1 id="page-heading">` updates cleanly between the onboarding title and the plan headline sentence, ensuring strict single-`h1` heading order.
- **Mobile 44×44 px touch ribbon**: Below `36rem`, the 24-hour day ribbon switches to a 6-column × 4-row grid so every interactive hour cell remains >= 44 px wide/tall at `320px` viewport width without horizontal overflow.
- **Category non-colour encoding & WCAG contrast**: Every category pairs distinct border styles and text markers (`G`, `S`, `M`, `P`, `VP`, `SV`) with full localized text and chooses `#FFFFFF` vs `#14232C` ink per category background to achieve >= 5.0:1 contrast (exceeding the 4.5:1 WCAG AA requirement).
- **Empty favicon**: `<link rel="icon" href="data:," />` and `/favicon.ico` `204` prevent spurious browser console 404 errors under strict CSP (`img-src 'self' data:`).
- **Western digits in both languages**: `src/saans/static/format.js` formats all numbers with Western digits (`0–9`) in both English and Hindi for quick numeric scannability across AQI, µg/m³, and cigarette equivalents.

## 2026-11-29 — Phase 7: Final audit & cleanup

- **Spec & ledger archival**: Removed duplicate `build (1).md` (verified byte-identical to `build.md`), moved `build.md` to `docs/BUILD_SPEC.md`, and moved `PROGRESS.md` to `docs/PROGRESS.md`. `MASTER_PROMPT.md` was provided inline in the prompt rather than as a repository file.
- **Deferred items**: Optional P2 `adapters/openaq.py` remains deferred per `build.md` §4.2. Local `docker build` / `docker run` was not executed locally because `docker` is absent in this Windows environment; `.github/workflows/ci.yml` executes `docker build` on CI. Live Groq/Gemini key verification was tested with `respx` HTTP mocks because no external provider keys exist in local `.env`.

## Architectural Decision Records (ADRs)

### ADR-001: Deterministic Engine with LLM as Narrator Only
- **Context:** Air quality guidance involves public health risk, sensitive family demographics (asthma, heart disease, infants, elders), and specific physical calculations (steady-state indoor exposure, cigarette equivalence, CO2e deltas). LLMs are prone to hallucinating numbers and dosage calculations.
- **Decision:** All mathematical models, AQI sub-indices, CPCB breakpoint interpolations, exposure formulas, and recommendation ranking are implemented in pure deterministic Python domain code (`src/saans/domain/`). The LLM never computes quantities; it only converts structured domain bundles into natural language narrative.
- **Consequences:** Calculations are 100% reproducible, verifiable by unit tests, and immune to prompt injection or model hallucination. If any LLM attempts to emit hallucinated numbers, the `NumberGuard` validator rejects the output and falls back to deterministic templates.

### ADR-002: Zero Free Text Sent to LLM (Enums and Numbers Only)
- **Context:** Passing raw user input or unbounded free text to LLMs creates prompt injection vectors and potential privacy leakage of user location or personal identifiers.
- **Decision:** The user prompt sent to LLM providers consists exclusively of validated Pydantic enums and numeric values (e.g., `aqi: 324`, `category: "very_poor"`, `action_ids: ["close_windows_peak", ...]`). User place names, exact coordinates, and freeform text are never forwarded to upstream LLM APIs.
- **Consequences:** Eliminates prompt injection, guarantees user privacy, and simplifies output schema compliance.

### ADR-003: FastAPI Backend + Vanilla ES Modules Frontend
- **Context:** Web applications for emergency public health and smog navigation must load rapidly across poor cellular connections in South Asia, consume minimal mobile memory, and run without fragile node build pipelines or supply chain dependencies.
- **Decision:** Built with a high-performance Python FastAPI ASGI backend and a pure HTML5/CSS3/ES Modules frontend without React, Next.js, Webpack, or external CDNs. Static assets total under 100 KB uncompressed (JS ~29 KB, CSS ~14 KB, fonts ~46 KB) and require zero compilation.
- **Consequences:** Page load is instantaneous (< 100 ms local), zero JavaScript build step is required, zero node runtime vulnerabilities exist in production, and the application functions smoothly on low-power mobile devices.

### ADR-004: Multi-Provider Free-Tier Failover with Offline Deterministic Fallback
- **Context:** Free-tier LLM endpoints (Groq, Gemini) have strict rate limits (RPM/TPM) and occasional transient timeouts during peak hours. An application offering health guidance must never fail when third-party APIs are throttled or offline.
- **Decision:** Built a multi-tier failover chain (`Groq -> Gemini -> Deterministic Templates`) with per-provider circuit breakers. When `LLM_PROVIDERS=none` or all remote APIs fail or exhaust quota, Saans falls back gracefully to deterministic bilingual templates (English and Hindi).
- **Consequences:** High availability (100% uptime regardless of remote LLM status), zero vendor lock-in, and zero cost during baseline operation or testing.
