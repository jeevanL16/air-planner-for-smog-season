# Security Policy & Threat Model

Saans is a stateless public-health planning tool built to protect family privacy and operate safely on free-tier infrastructure.

## Data Flow & Privacy Boundaries

| Component | What enters | What leaves | Stored? |
|---|---|---|---|
| Browser (`localStorage`) | Household counts, home settings, commute/exercise habits, selected city | Sent only in user-triggered `POST /api/v1/plan` or `/whatif` JSON requests | Browser only (`saans_profile_v1`), cleared by **Forget my details** |
| FastAPI server | Validated coordinates, place label, `lang`, profile enums/integers | Structured plan JSON and problem-JSON errors | Never persisted; no database, no accounts, no cookies, no analytics |
| Open-Meteo APIs | Place search query (`q`) or `lat`/`lon` rounded to `0.1°` (air quality cache key) | Hourly pollutant forecast or up to 8 place candidates | In-memory TTL cache only (30 min AQ, 24 h geocoding) |
| LLM providers (Groq / Gemini) | **Profile boolean/enum flags, action IDs, and calculated engine numbers only** | Validated JSON narration strings | In-memory 1 h narration cache keyed by profile hash + AQI bucket |

**No free-text user input, coordinates, or location names are ever sent to any LLM provider.**

## Threat Model & Controls

1. **Prompt Injection:** Eliminated by design. User inputs are strictly typed enums and bounded integers (`extra="forbid"`). Only engine IDs, numbers, and boolean flags enter `prompts/narrator.md`.
2. **LLM Hallucinated Numbers & Unwanted Content:** `src/saans/llm/number_guard.py` normalizes ASCII and Devanagari digits (`०–९`) and rejects any LLM summary or action introducing numbers not calculated by `domain/`. Rejected items fall back deterministically to `src/saans/llm/templates.py`.
3. **XSS & Clickjacking:** The frontend uses zero `innerHTML` (strictly `textContent`) and zero inline `<script>` or `<style>` tags. Every response includes:
   - `Content-Security-Policy`: `default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors ...` (configurable via `FRAME_ANCESTORS` for Hugging Face Spaces).
   - `X-Content-Type-Options: nosniff`
   - `Referrer-Policy: no-referrer`
   - `Permissions-Policy: geolocation=(), camera=(), microphone=()`
   - Same-origin only (no `Access-Control-Allow-Origin`).
4. **Abuse & Resource Exhaustion:**
   - 10 KB request body size cap (`413` problem-JSON).
   - Per-IP token-bucket rate limiter: 20/min on `/api/v1/plan` and `/api/v1/whatif`, 40/min on `/api/v1/geocode` (`429` with `Retry-After`). `X-Forwarded-For` is trusted only when `TRUST_PROXY=1`.
   - Upstream HTTP timeout (`5 s`), LLM timeout (`8 s`), and per-provider circuit breaker (`60 s` cooldown).
5. **Secret Hygiene & Operational Logs:**
   - API keys are read solely via `pydantic-settings` into `SecretStr`.
   - Structured JSON access logs record only `request_id`, `route`, `status_code`, and `latency_ms` — never coordinates, profiles, queries, or secrets.
   - Dependencies are pinned in `requirements.txt` and audited in CI with `pip-audit` and Ruff Bandit (`S`) rules. Container runs as UID 1000 (`saans`).

## Reporting a Vulnerability

If you discover a security issue, please avoid opening a public issue with exploit details. Contact the repository maintainer via GitHub security advisories (`Security -> Advisories -> Report a vulnerability`) with steps to reproduce.
