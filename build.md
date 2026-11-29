# build.md — Saans: a clean-air planner for smog season

> You are an AI coding agent. Read this whole file, then build the project phase by phase.
> Do not ask questions. If something is ambiguous, pick the simpler option and record the choice in `docs/DECISIONS.md`.
> Commit after every phase (conventional commits). Do not start a phase until the quality gates of the previous one pass.

## 0. The brief

**Problem statement (reproduce verbatim in the README):**
Create a GenAI-powered assistant that helps families and communities navigate severe winter smog and urban air pollution. The application should suggest low-emission daily routines, indoor air quality hacks, and sustainable alternatives tailored to their location and lifestyle, while clearly explaining the direct impact of their choices.

**Product:** *Saans* (Hindi for "breath"). A web app. A family enters a city and a few lifestyle details. They get a plan for today: the best and worst hours to be outside or ventilate, ranked actions for routines, indoor air and cleaner alternatives, and for every action a plain statement of what it changes (exposure in µg/m³, cigarette-equivalent, kg CO₂e).

**Primary users:** families in North Indian cities in winter (Delhi-NCR first), including parents of young children, elders, and people with asthma. Many use a mid-range Android phone on a slow connection, and many read Hindi more comfortably than English.

**How this will be judged** (AI review of the public GitHub repo, plus a demo video). Every item below is a hard requirement:

| Metric | What the reviewer will look for |
|---|---|
| **Problem statement alignment** (high impact) | Each phrase of the statement maps to a visible feature, a code path and a test. See §9 traceability table. |
| **Code quality** (high impact) | Layered architecture, typed code, small functions, no dead code, no TODOs, consistent naming, clear README, lint and type checks clean. |
| Security | No secrets in repo, strict input validation, rate limiting, security headers, safe LLM handling, no personal data stored. |
| Efficiency | Caching, one LLM call per plan, small payloads, fast pages, graceful behaviour under free-tier limits. |
| Testing | Unit, API and security tests, coverage gates, CI that runs them. |
| Accessibility | WCAG 2.2 AA, keyboard and screen-reader use, Hindi, no colour-only meaning. |

**Hard constraints**
- Everything runs on free tiers with no credit card. Deployable by `git push` to a Hugging Face Space (Docker) in under 10 minutes.
- Repo under **10 MB** total (no models, images, `node_modules`, datasets). Public repo, so no secrets ever.
- Python 3.12, FastAPI. **No frontend build step**: plain HTML, CSS and ES modules served by the same app. No CDN, no external fonts or scripts at runtime.
- No database, no accounts. Nothing about a user is stored on the server.
- Free-tier limits and model names change. Read them from environment variables. Never hardcode model IDs or quotas in code.

---

## 1. Core design principle: code calculates, the LLM narrates

All numbers (AQI, categories, best windows, exposure, cigarette-equivalent, emissions) come from a deterministic engine in `domain/`. The LLM receives the engine's structured result and the profile (enums and numbers only), and writes short plain-language wording in English or Hindi. It **cannot** add actions or numbers.

Consequences you must implement:
1. A **number guard** rejects any LLM output containing a number that the engine did not supply.
2. A **template fallback** (English and Hindi) produces complete, correct wording when every LLM provider fails. The app must be fully usable with `LLM_PROVIDERS=none`.
3. The UI states this honestly in the footer: "Numbers are calculated from public air-quality data. Wording may be written by an AI model."

---

## 2. Architecture

```
Browser (static HTML/CSS/JS, i18n en/hi)
   │  JSON over HTTPS (same origin)
FastAPI app (src/saans)
   ├── api/        routes, schemas, security middleware, error handlers
   ├── domain/     pure functions, no I/O: aqi, forecast, exposure, impact, recommend, grap
   ├── adapters/   Open-Meteo air quality + geocoding (httpx, TTL cache); optional OpenAQ
   └── llm/        provider chain, narrator, number guard, templates
Data (YAML in src/saans/data): aqi_breakpoints, assumptions, interventions, grap
```

Rules: `domain/` imports nothing from `api/`, `adapters/` or `llm/`. Adapters are accessed through `typing.Protocol` interfaces so tests inject fakes. One settings object (`pydantic-settings`) is the only reader of environment variables.

### Repository layout

```
saans/
├── README.md                  # with Hugging Face Space front matter (see §8)
├── SECURITY.md  LICENSE(MIT)  .env.example  .gitignore  .dockerignore
├── Dockerfile  Makefile  pyproject.toml  requirements.txt  requirements-dev.txt
├── .github/workflows/ci.yml
├── docs/ ARCHITECTURE.md  ASSUMPTIONS.md  DECISIONS.md  DEMO_SCRIPT.md
├── prompts/narrator.md        # versioned LLM prompt
├── src/saans/
│   ├── main.py  settings.py  logging_config.py
│   ├── api/        routes.py  schemas.py  security.py  errors.py
│   ├── domain/     models.py  aqi.py  forecast.py  exposure.py  impact.py  recommend.py  grap.py
│   ├── adapters/   protocols.py  open_meteo.py  openaq.py(optional)  cache.py
│   ├── llm/        chain.py  providers.py  narrator.py  number_guard.py  templates.py
│   ├── data/       aqi_breakpoints.yaml  assumptions.yaml  interventions.yaml  grap.yaml
│   └── static/     index.html  app.css  app.js  i18n/{en,hi}.json  fonts/
└── tests/          unit/  api/  security/  data/  conftest.py
```

---

## 3. Domain specification (`src/saans/domain`)

### 3.1 AQI (`aqi.py`) — India's CPCB National AQI
- Categories: Good 0–50, Satisfactory 51–100, Moderate 101–200, Poor 201–300, Very Poor 301–400, Severe 401–500.
- Sub-index by linear interpolation: `I = (I_hi − I_lo) / (BP_hi − BP_lo) × (C − BP_lo) + I_lo`. Overall AQI is the **maximum** sub-index.
- Put breakpoints in `data/aqi_breakpoints.yaml` and verify them against the CPCB National AQI table before finishing. Expected PM2.5 (24 h, µg/m³): 0–30, 31–60, 61–90, 91–120, 121–250, 250+. PM10: 0–50, 51–100, 101–250, 251–350, 351–430, 430+. Also include NO₂, O₃ (8 h), CO (8 h, mg/m³), SO₂, NH₃. The YAML must carry `source_url` and `retrieved_on`.
- Open-Meteo supplies hourly instantaneous values, not 24 h means. Compute a **rolling 24 h mean** per pollutant (use `past_days=1`; confirm the parameter in the Open-Meteo docs). Convert CO from µg/m³ to mg/m³. Label the result in the UI as "estimated Indian AQI (from modelled data)".
- Hours with missing pollutants must not crash. Require PM2.5 or PM10 to compute an AQI; otherwise return `None` and let the API report "not enough data".

### 3.2 Forecast windows (`forecast.py`)
- Input: 24–48 hourly PM2.5 values. Output: per-hour category, and ranked contiguous windows (≥ 2 h, between 06:00 and 21:00 local) for `ventilate`, `exercise`, `commute`, and the worst window to avoid.
- Pure and deterministic. Ties break by earlier time.

### 3.3 Exposure model (`exposure.py`) — transparent, steady-state, documented
For each hour `h` of the day, the PM2.5 a person breathes depends on where they are:
```
C_outdoor(h)  = forecast PM2.5
C_commute(h)  = C_outdoor(h) × commute_mode_factor × (1 − mask_efficiency)
C_indoor(h)   = C_outdoor(h) × infiltration(ventilation, cooling)
                × (1 − purifier_efficiency × purifier_runtime_fraction) + indoor_source_increment
average_breathed = Σ(C × inhalation_multiplier × hours) / Σ(inhalation_multiplier × hours)
```
- Time budget per profile: commute minutes (morning and evening bands), exercise minutes in its chosen time band, other outdoor hours (assumption), the rest indoors.
- `inhalation_multiplier`: rest 1.0, walking, running (from assumptions).
- Every coefficient lives in `data/assumptions.yaml` with `value`, `range`, `unit`, `source_url` (nullable), `confidence` (`high|medium|low`), `note`. **Never invent a citation.** If you cannot verify a source, set `source_url: null` and `confidence: low`. A test enforces that `high` or `medium` requires a `source_url`.
- Suggested starting values (all must be marked as estimates, editable, and explained in `docs/ASSUMPTIONS.md`): windows open ≈ 0.9 of outdoor, windows closed no AC ≈ 0.6, closed with AC ≈ 0.5; purifier removal ≈ 0.5–0.9 for a correctly sized HEPA unit (default 0.6), DIY filter box ≈ 0.4–0.7 (default 0.5); well-fitted N95 in real use ≈ 0.5, surgical/cloth ≈ 0.2; indoor increment for biomass cooking, incense, mosquito coils or smoking indoors.
- Document the model's limits in `docs/ASSUMPTIONS.md`: steady-state (no time lag), modelled outdoor data about 45 km resolution, no kitchen/roadside hotspots.

### 3.4 Impact of choices (`impact.py`)
- `scenario(profile, forecast, change) → ImpactResult` recomputes `average_breathed` with one change applied (for example, mask on, purifier running, exercise moved to best window, windows closed at peak, swap to metro).
- `ImpactResult`: `baseline`, `after`, `delta`, `delta_pct`, `cigarette_equiv_before/after`, `co2e_kg_per_day_delta` (commute swaps only), `confidence` (lowest confidence among assumptions used).
- **Cigarette equivalent** = µg/m³ ÷ 22 per day (Berkeley Earth rule of thumb). Always label "roughly" and link the caveat: it is based on long-term mortality risk and is approximate. Never present it as medical fact.
- **Emissions**: `kg CO₂e/day = distance_km × emission_factor(mode)`; distance = commute minutes × average speed(mode). Put factors and speeds in `assumptions.yaml`. Illustrative starting factors (verify against a published Indian source and set confidence honestly): two-wheeler ≈ 0.04, petrol car ≈ 0.17, bus ≈ 0.05 per passenger, metro ≈ 0.03 per passenger, walk or cycle 0 (kg CO₂e per km).

### 3.5 Recommendations (`recommend.py`) and `data/interventions.yaml`
Each intervention: `id`, `category` (`routine | indoor | sustainable | community | health`), `title_key`, `applies_when` (profile predicates), `change` (what the impact engine applies, or `null` for qualitative), `effort` (`none|low|medium|high`), `cost` (`free|low|medium|high`), `evidence_note`, `source_url` (nullable), `confidence`.

Selection: filter by `applies_when` and AQI band, compute `ImpactResult` for each, rank by `delta` per effort, return the top 6 plus up to 2 `community` items. Seed list (write bilingual title and body keys for each):
- Indoor: keep windows closed at peak hours; open them only in the best window; run the purifier continuously in the room people use most; build a DIY filter box if no purifier; use a chimney or exhaust while cooking; stop incense, mosquito coils and indoor smoking; wet-mop instead of sweeping; seal door gaps; make one "clean room" for infants and elders.
- Routine: move exercise to the best window or indoors; N95 outdoors at Poor or worse; limit outdoor time for children under 5 and elders when Very Poor or Severe; shift school or errand timing.
- Sustainable: metro or bus instead of two-wheeler or car; carpool; induction or LPG instead of biomass; no idling; keep the vehicle's PUC (pollution check) valid; inverter instead of a diesel genset.
- Community: a ready-to-send message for a housing society or school group (no waste or leaf burning, genset discipline, dust control, shared purifier in common rooms). Plain template text, copy to clipboard.
- Health: a fixed, non-diagnostic note: symptoms to watch for and "talk to a doctor". This is not medical advice.

### 3.6 GRAP (`grap.py`, `data/grap.yaml`)
Delhi-NCR's Graded Response Action Plan thresholds and measures have been revised repeatedly (most recently in a November 2025 CAQM schedule). So:
- Store only stage names, AQI bands (Stage I Poor 201–300, II Very Poor 301–400, III Severe 401–450, IV Severe+ above 450), `version`, `effective_date`, `source_url` (CAQM), and a link. **Do not paraphrase the detailed measure lists.**
- Show only for locations inside the NCR bounding box. Wording: "At this reading, GRAP Stage X is typically invoked. Check CAQM for orders currently in force." Never claim a stage is actually in force.

---

## 4. Adapters and LLM

### 4.1 Open-Meteo (`adapters/open_meteo.py`)
- Air quality: `https://air-quality-api.open-meteo.com/v1/air-quality` with hourly `pm10, pm2_5, nitrogen_dioxide, ozone, sulphur_dioxide, carbon_monoxide`, `timezone=auto`, `forecast_days=2`, `past_days=1`. Geocoding: `https://geocoding-api.open-meteo.com/v1/search`. No key. Confirm parameter names in the docs.
- **Attribution is mandatory** in the footer and README: CAMS ENSEMBLE data provider and Open-Meteo, with links. Free for non-commercial use.
- `httpx.AsyncClient` singleton (lifespan-managed), 5 s timeout, 2 retries with backoff on 5xx and timeouts, never on 4xx.
- TTL cache (`cachetools`): air quality keyed by lat/lon rounded to 0.1°, 30 min; geocoding 24 h. On upstream failure, serve a stale cached value marked `stale: true`; otherwise return a 503 with a clear message.
- The adapter returns domain models, never raw JSON.

### 4.2 Optional: OpenAQ (stretch, only if all earlier phases are done)
Behind `OPENAQ_API_KEY`. Nearest PM2.5 station within 25 km overrides the modelled "now" reading. It must be called server-side only and cached, because the free key allows about 60 requests per minute. Implement via the same `AirQualitySource` protocol. If absent, behaviour is unchanged.

### 4.3 LLM chain (`llm/`)
- `providers.py`: one OpenAI-compatible HTTP client over `httpx` (no vendor SDKs). Providers configured by env: `LLM_PROVIDERS=groq,gemini,none` (ordered), plus `GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_BASE_URL=https://api.groq.com/openai/v1`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GEMINI_BASE_URL` (Google's OpenAI-compatible endpoint; confirm in their docs). Do not hardcode default model IDs beyond a commented example in `.env.example`.
- `chain.py`: try providers in order. On 429, 5xx, timeout (8 s) or invalid output, go to the next, then fall back to `templates.py`. A short per-provider circuit breaker (skip a provider for 60 s after repeated failures). Never retry the same provider in a loop.
- `narrator.py`: builds the prompt from `prompts/narrator.md` and the structured plan, requests JSON output (`temperature ≤ 0.3`, `max_tokens` capped), validates against a Pydantic schema.
- `number_guard.py`: extract all numbers from the output (normalise Devanagari digits, thousands separators and decimals), and accept only those present in the engine result. A failing item is replaced by its template.
- `templates.py`: complete wording for every intervention and the day summary in `en` and `hi`.
- Cache narrated plans by `(profile_hash, aqi_bucket, window_signature, lang)` for 1 hour.
- **No free-text input goes to the LLM.** Profile fields are enums and bounded integers, and location comes from a server-validated geocoding choice. This removes the prompt-injection surface by design. Document it in `SECURITY.md`.

`prompts/narrator.md` must state: audience and reading level (grade 6–8), language, the exact JSON schema, "use only these numbers", "do not add or remove actions", "no medical diagnosis or dosing", "no emoji", maximum lengths.

---

## 5. API (`src/saans/api`)

All models use Pydantic v2 with `extra="forbid"` and bounded types.

| Method and path | Purpose |
|---|---|
| `GET /healthz` | liveness, no dependencies |
| `GET /api/v1/meta` | app version, assumptions version, attribution, LLM mode in use (`llm` or `basic`) |
| `GET /api/v1/geocode?q=` | 2–80 chars, letters, spaces, hyphens, apostrophes and Devanagari only; max 8 candidates (`id, name, admin1, country, lat, lon`) |
| `POST /api/v1/plan` | `{lat, lon, lang: "en"|"hi", profile}` returns day summary, hourly ribbon, windows, ranked actions with impact, GRAP note, `stale`, `narration_mode` |
| `POST /api/v1/whatif` | `{lat, lon, profile, changes: [intervention_id]}` returns combined `ImpactResult`. Engine only, no LLM |

**Profile** (all enums and ints): `household` counts (`child_under_5`, `child_5_17`, `adult`, `elder_65_plus`), `conditions` (`asthma_or_lung`, `heart`, `pregnancy` booleans), `home` (`ventilation`: open or closed; `cooling`: none, fan, ac; `purifier`: none, hepa, diy_box; `purifier_hours`; `cooking_fuel`: lpg, induction, biomass; `indoor_smoke` bool), `mobility` (`commute_mode`, `commute_minutes` 0–240, `exercise`: none, walk, run_or_sport; `exercise_minutes` 0–180; `exercise_time`: early_morning, morning, afternoon, evening), `mask`: none, cloth, n95.

Errors use a consistent problem-JSON shape (`type`, `title`, `detail`, `request_id`). Never return stack traces.

---

## 6. Security requirements (implement all, test all)

- Secrets only via environment. `.env` is git-ignored, `.env.example` has placeholders. Startup warns (never prints) if a configured provider has no key. Run a secret scan over the repo before finishing.
- Reject unknown fields, out-of-range lat/lon, oversize bodies (limit 10 KB), unsupported `lang`.
- In-memory token-bucket rate limit per client IP: `/plan` and `/whatif` 20/min, `/geocode` 40/min. Return 429 with `Retry-After`. Use `X-Forwarded-For` only when `TRUST_PROXY=1`.
- Security headers on every response: `Content-Security-Policy` (`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors` from env `FRAME_ANCESTORS`, default `'self' https://huggingface.co` so a Hugging Face Space can embed it), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, `Permissions-Policy` (deny geolocation, camera, microphone). That means **no inline scripts or styles anywhere**.
- No CORS (same origin only).
- Logs are structured JSON with request id, route, status and latency only. Never log profiles, coordinates beyond one-decimal rounding, or keys.
- Dependencies pinned in `requirements.txt`; CI runs `pip-audit` and ruff's bandit rules (`S`). Container runs as a non-root user.
- `SECURITY.md`: threat model in one page, data flow (what goes to Open-Meteo, what goes to the LLM: enums and numbers only, never coordinates or names), and how to report issues.

---

## 7. Frontend, UI and UX

The product must look and feel designed by a person for this audience, **not generated**. Follow this section closely.

### 7.1 Design direction
- **Subject:** winter smog, families, a printed-notice-on-the-fridge kind of practicality. The mood is calm, clear, trustworthy, a little like a good public-health leaflet. It is not a tech dashboard.
- **Memorable element (spend all the boldness here):** the **day ribbon**, a 24-hour strip of cells showing the category per hour, with the best window marked. It is keyboard-navigable and has a table equivalent. Everything else stays quiet.
- **Headline is a sentence, not a number.** Example: "Poor air until about 11 am. Best time outside: 2 to 4 pm." Generated deterministically from the engine. The AQI number is secondary.
- **Layout:** one reading column (max about 40rem), left-aligned. On wide screens, a second column holds the interactive "What changes if…" panel, which is distinguished from the page by its tone because it is where the user acts, not by a card shadow. Sections are separated by spacing and headings, not by identical rounded cards.
- **Print stylesheet:** "Print today's plan" produces a clean one-page A4 sheet (black text, no colour reliance) for the fridge.

### 7.2 Tokens (define as CSS custom properties in `app.css`; adjust only to pass contrast)
- Color: page `#EEF2F3` (winter haze), ink `#14232C`, muted ink `#43545E`, action `#0F4C5C`, action-hover `#0A3844`, focus ring `#B35A00` on light / white on dark, plus one panel tone `#E1E8EA` for the interactive panel.
- Category colours (colour-blind-checked; **always paired with text and a distinct pattern or marker**): Good `#2F7D4F`, Satisfactory `#7DA03A`, Moderate `#D9B100`, Poor `#E07B00`, Very Poor `#C23B22`, Severe `#7A1F3D`. Choose text colour per cell for ≥ 4.5:1.
- Type: **Atkinson Hyperlegible** (Regular and Bold, `woff2`, Latin subset, self-hosted in `static/fonts/`, include its OFL licence). It was designed for legibility, which fits the audience. Devanagari uses system fonts (`"Noto Sans Devanagari", "Nirmala UI", "Kohinoor Devanagari", system-ui`). If you cannot obtain the font files, fall back to `system-ui` and note it in `DECISIONS.md`. Base size 18px, scale ×1.25, line-height 1.55, line length ≤ 70 characters.
- Radius: two values only (2px for ribbon cells, 6px for controls). No gradients, no glass, no decorative shadows.

### 7.3 Things that make a page look generated. Do not do any of these
- No emoji or sparkle icons, and no "AI-powered" badges.
- No tracked-out ALL-CAPS eyebrow labels above headings; no "WORD — fragment" labels; no middle-dot meta strings; no "→" appended to buttons.
- No numbered 01/02/03 markers unless the content is a real sequence.
- No grid of identical rounded cards; no hover-lift on everything; no fade-up on every section.
- No accenting a single word of a headline.
- Motion: at most one. The ribbon cells fill in when data arrives. Respect `prefers-reduced-motion` by showing the final state instantly. User-triggered changes (opening a panel, updating the what-if numbers) may transition quickly.

### 7.4 Screens and wireframe
```
┌ Saans            Delhi, India · Change location      हिन्दी | English ┐
│ Poor air until about 11 am. Best time outside: 2 to 4 pm.            │
│ Estimated Indian AQI now: 276 (Poor)   Updated 14 min ago             │
│                                                                       │
│ Today, hour by hour                          [ View as table ]        │
│ [▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮▮]  best window marked                       │
│                                                                       │
│ What to do today                    │ What changes if…                │
│  1. Keep windows closed 6–11 am     │  [x] Wear an N95 outdoors       │
│     Lowers what you breathe by …    │  [ ] Run the purifier all day   │
│  2. …                               │  You breathe about 118 µg/m³    │
│                                     │  now; 74 with these changes     │
│ Cleaner ways to get around          │  Roughly 5 cigarettes a day →   │
│ Air inside your home                │  3 (approximate)                │
│ Share with your building            │                                 │
│ [ Print today's plan ]  [ Forget my details ]                         │
└ Data: CAMS/Open-Meteo · Method · Privacy · Wording may be AI-written ┘
```
(The "→" above is wireframe notation only. Do not use arrows in the UI text.)

States to design explicitly: first visit (no location: one short instruction and the search field), loading (ribbon cells outlined and empty with the text "Loading hourly readings"), error (what happened and what to do), stale data ("Showing readings from 40 minutes ago because the air-quality service is not responding"), basic mode ("Tips are shown in basic wording right now"), and no-data.

### 7.5 Copy rules (UI strings in `static/i18n/en.json` and `hi.json`)
Sentence case, plain verbs, active voice, no filler. Buttons say what they do: "Get today's plan", "Copy message for your building", "Print today's plan", "Forget my details". Errors never apologise vaguely: they say what happened and what to do. The same action keeps the same name everywhere. Write Hindi directly in natural Hindi, not as word-for-word translation, and add `docs/DECISIONS.md` note: "Hindi strings need human review."

### 7.6 Behaviour
- Onboarding is a single form with grouped `fieldset`/`legend`, sensible defaults, and a location search that returns a list the user picks from.
- Profile persists in `localStorage` only (never sent except as part of a request), with a visible "Forget my details" action that clears it.
- JS: ES modules, JSDoc types, no framework, no libraries, total JS ≤ 30 KB and CSS ≤ 20 KB uncompressed. All DOM text uses `textContent` (never `innerHTML` with API data).

### 7.7 Accessibility (WCAG 2.2 AA, treat as a checklist)
- Landmarks (`header`, `main`, `nav`, `footer`), one `h1`, ordered headings, a skip link, `lang` set and updated on language change.
- Every input has a visible label; errors are summarised, linked to fields and announced via `aria-live="polite"`.
- Visible focus on every control; target size ≥ 44×44 px on touch; full keyboard operation; no keyboard traps; logical tab order.
- Ribbon: each cell is focusable with an accessible name ("6 to 7 am, Poor, PM2.5 118"), arrow-key navigation, and an equivalent data table.
- Never use colour alone: every category has text and a pattern or marker; contrast ≥ 4.5:1 for text and ≥ 3:1 for UI components.
- Works at 200% zoom and 320 px width without horizontal scroll; respects `prefers-reduced-motion` and `prefers-color-scheme` is **not** required (one considered light theme is fine).
- Plan updates announce via a polite live region; the language toggle keeps focus position.
- Test: a Python test computes contrast ratios from the token file and fails below the thresholds above.

---

## 8. Deployment (Hugging Face Spaces, Docker)

- `Dockerfile`: `python:3.12-slim`, create a non-root user (UID 1000), `pip install --no-cache-dir -r requirements.txt`, copy `src/`, run `uvicorn saans.main:app --host 0.0.0.0 --port 7860` (single worker). `EXPOSE 7860`. A `HEALTHCHECK` hitting `/healthz`.
- `README.md` starts with Space front matter:
  ```
  ---
  title: Saans
  emoji: 🌫️
  colorFrom: blue
  colorTo: gray
  sdk: docker
  app_port: 7860
  pinned: false
  ---
  ```
  (This front matter is configuration and the only place an emoji appears.)
- Secrets (`GROQ_API_KEY`, `GEMINI_API_KEY`) are added in the Space settings, never committed. Document these in the README's deploy section: create Space → add secrets → `git remote add space …` → `git push space main`. Mention that the same Dockerfile also runs on Render, Railway or Cloud Run.
- Free Spaces sleep when idle. State this in the README and recommend opening the app once before a demo.
- `.dockerignore` excludes `tests/`, `docs/`, `.git`, caches.
- `Makefile` targets: `install`, `dev` (uvicorn reload), `lint`, `typecheck`, `test`, `check` (all), `docker`.

### CI (`.github/workflows/ci.yml`)
On push and pull request: set up Python 3.12, install dev deps, `ruff check`, `ruff format --check`, `mypy --strict src`, `pytest --cov=src/saans --cov-fail-under=85`, `pip-audit -r requirements.txt`, `docker build .`, and a step that fails if tracked files exceed 10 MB. Add status badges to the README.

---

## 9. Engineering standards (applies to every file)

**Code quality**
- `pyproject.toml`: ruff (`select = ["E","F","I","B","UP","C90","S","SIM","RUF"]`, line length 100, `max-complexity = 10`, allow `S101` in tests), `mypy --strict` for `src`.
- Type hints everywhere, Pydantic models for all I/O, `Protocol` for adapters. Functions ≤ 40 lines, one responsibility, no globals except the settings object and the app factory.
- Docstrings on public functions (one line what, plus units and edge cases for domain functions). Comments explain why, not what.
- No dead code, no commented-out code, no `TODO`, no `print`. Meaningful names (`pm25_ugm3`, not `x`). Constants and thresholds in YAML, not scattered through code.
- Git history: one commit per logical step, conventional messages.

**Efficiency**
- Single pooled async HTTP client, `GZipMiddleware`, `Cache-Control` for static assets (1 day) and `no-cache` for HTML, one LLM call per plan, capped tokens.
- Budgets: plan response p95 under 800 ms without the LLM and under 3 s with it; no layout shift; static payload under 100 KB transferred excluding fonts.

**Testing** (`pytest`, `pytest-asyncio`, `pytest-cov`, `respx`; `hypothesis` optional)
- `tests/unit`: AQI interpolation and boundaries (PM2.5 30/31, 60/61, 250/251), max-of-sub-indices, missing pollutants, rolling mean, CO unit conversion, window ranking and tie-breaks, exposure model monotonicity (more purifier never increases exposure; mask never increases), scenario deltas, cigarette conversion, emission maths, recommendation filtering and ranking, GRAP band mapping and NCR bounding box, number guard (accept, reject, Devanagari digits), template completeness for every intervention in both languages.
- `tests/unit/test_llm_chain.py`: fake providers covering success, 429, timeout, malformed JSON, number-guard rejection, all-fail fallback, circuit breaker.
- `tests/api`: happy path for each route using `TestClient` with `respx`-mocked Open-Meteo; stale-cache path; upstream down; `LLM_PROVIDERS=none`.
- `tests/security`: unknown fields rejected, bad lat/lon, oversize body, bad `lang`, rate limit returns 429 with `Retry-After`, security headers present on all routes, no secret values appear in logs or error bodies.
- `tests/data`: every YAML entry validates against its schema; `high`/`medium` confidence requires `source_url`; every intervention has en and hi text; `en.json` and `hi.json` have identical keys; design-token contrast test; assumptions version matches `meta`.
- Coverage gate: ≥ 85% overall, ≥ 95% on `domain/`. Tests are named by behaviour (`test_closed_windows_lower_indoor_exposure`).
- Optional stretch: a Playwright smoke test with axe-core for accessibility, marked `e2e` and excluded from the default run.

**README.md** must contain, in order: one-paragraph pitch; screenshot or short GIF placeholder instructions (small file, under 300 KB); the problem statement verbatim; **requirement traceability table**; architecture diagram (Mermaid); quick start (`make install && make dev`); configuration table of environment variables; deploy to Hugging Face; testing and CI; data sources with attribution; limitations and honest caveats (modelled data, estimates, not medical advice); licence.

**Traceability table (fill with real file paths and test names):**

| Problem statement phrase | Feature | Code | Test |
|---|---|---|---|
| helps families and communities | household profile; community message | `domain/recommend.py` | … |
| navigate severe winter smog and urban air pollution | live Indian AQI, hourly ribbon, best windows, GRAP note | `domain/aqi.py`, `forecast.py`, `grap.py` | … |
| low-emission daily routines | routine and commute actions | `data/interventions.yaml` | … |
| indoor air quality hacks | indoor actions ranked by effect | `domain/exposure.py` | … |
| sustainable alternatives | commute swaps, cooking fuel, kg CO₂e | `domain/impact.py` | … |
| tailored to location and lifestyle | geocoding plus lifestyle profile | `adapters/open_meteo.py` | … |
| clearly explaining the direct impact | before/after µg/m³, cigarette-equivalent, what-if panel | `domain/impact.py`, `static/app.js` | … |
| GenAI-powered | LLM narrator with failover, number guard | `llm/` | … |

---

## 10. Build order (quality gates between phases)

0. **Scaffold:** repo layout, `pyproject.toml`, settings, logging, Makefile, CI skeleton, `/healthz`. Gate: `make check` passes.
1. **Domain engine and data files** with their tests. Gate: domain coverage ≥ 95%.
2. **Adapters and cache** with `respx` tests. Gate: upstream failure paths covered.
3. **LLM chain, number guard, templates** with tests. Gate: app produces a complete plan with `LLM_PROVIDERS=none`.
4. **API and security middleware** with API and security tests. Gate: all security tests pass; headers present.
5. **Frontend:** tokens, ribbon, plan, what-if, i18n, print stylesheet, accessibility checklist, contrast test. Gate: works at 320 px and 200% zoom, fully keyboard-operable, no CSP violations in the browser console.
6. **Docs, Docker, CI, deploy files:** README, ARCHITECTURE, ASSUMPTIONS, SECURITY, DEMO_SCRIPT. Gate: `docker build` and `docker run -p 7860:7860` work; CI green.
7. **Final audit** (below). Fix everything before stopping.

**Final audit checklist**
- [ ] `make check` passes (ruff, format, mypy strict, tests, coverage gates).
- [ ] App works with `LLM_PROVIDERS=none` and with a provider key.
- [ ] No secrets, no `.env`, no large files; repo under 10 MB (`git ls-files | xargs du -ch | tail -1`).
- [ ] Every `assumptions.yaml` and `interventions.yaml` entry has `confidence`; no invented citations.
- [ ] Attribution to CAMS and Open-Meteo is visible in the UI footer and the README.
- [ ] No inline scripts or styles; no external requests from the browser other than the same origin.
- [ ] None of the generated-looking patterns in §7.3 appears in the UI; one motion only.
- [ ] Hindi strings present for every key; flagged for human review in `DECISIONS.md`.
- [ ] README traceability table filled with real paths; badges work.
- [ ] `docs/DEMO_SCRIPT.md` contains a 90-second video script: 1) problem and who it helps, 2) enter a Delhi location and profile, 3) read the headline and ribbon, 4) toggle what-if choices and read the impact, 5) switch to Hindi, 6) show the print sheet, 7) show the repo: tests passing, CI badge, traceability table.
- [ ] At the end, move this file to `docs/BUILD_SPEC.md`.

## 11. Out of scope (do not build)
Accounts or login, a database, maps, chart libraries, push notifications, WhatsApp or Telegram bots, payments, user-generated content, model fine-tuning, analytics or trackers.
