# PROGRESS.md — Saans handoff ledger

> Single source of truth for what is done. Any agent can resume from this file.
> Update it after every task and commit it with every commit.
> If this file and the code disagree, **the code and tests win**. Fix this file.

**Last updated:** 2026-11-29T06:51:00Z by Gemini 4 Hydrogen
**Overall:** 0% complete | **Status:** IN_PROGRESS
(Status values: NOT_STARTED, IN_PROGRESS, BLOCKED, COMPLETE)

---

## Resume here (keep this accurate at all times)

| Field | Value |
|---|---|
| Current phase | 0 |
| Last completed step | Scaffolded directory layout, pyproject.toml, settings, logging, main.py (/healthz), Makefile, CI skeleton, README |
| In progress (exact file or function) | Phase 0: resolving pinned requirements.txt / requirements-dev.txt and creating Python 3.12 .venv |
| **Next action (one concrete step)** | Phase 0: install pinned deps into .venv, run ruff/mypy/pytest verification, and tick Phase 0 |
| Branch and last commit | main, pending wip commit |
| Uncommitted work | requirements*.txt generating in background |
| Remote `origin` configured and pushed | yes (`https://github.com/jeevanL16/air-planner-for-smog-season.git`) |
| Blockers | none |

---

## How the percentage is computed

`overall % = sum over phases of (weight x ticked_tasks / total_tasks_in_phase)`

| # | Phase | Weight | Tasks done / total | Status | Gate command | Gate result | Last commit |
|---|---|---|---|---|---|---|---|
| 0 | Scaffold | 5 | 0 / 11 | not started | `make check` | not run | - |
| 1 | Domain engine and data | 20 | 0 / 14 | not started | `make check`, domain coverage >= 95% | not run | - |
| 2 | Adapters and cache | 10 | 0 / 8 | not started | `make check` | not run | - |
| 3 | LLM chain, guard, templates | 15 | 0 / 10 | not started | `make check`, plan works with `LLM_PROVIDERS=none` | not run | - |
| 4 | API and security | 15 | 0 / 9 | not started | `make check`, security tests pass | not run | - |
| 5 | Frontend, UX, accessibility | 20 | 0 / 17 | not started | manual checks below, contrast test | not run | - |
| 6 | Docs, Docker, CI, deploy | 10 | 0 / 11 | not started | `docker build`, `docker run`, CI green | not run | - |
| 7 | Final audit and cleanup | 5 | 0 / 8 | not started | audit checklist | not run | - |

---

## Task checklist

Tick an item only when it is committed and verified. If an item is half done, leave it unticked and note what is missing in "Resume here".

### Phase 0: Scaffold (build.md section 10, step 0)
- [ ] Repo layout created (build.md section 2)
- [ ] `pyproject.toml` with ruff, mypy strict, pytest and coverage config
- [ ] `requirements.txt` and `requirements-dev.txt` pinned to exact versions
- [ ] `settings.py` (pydantic-settings, the only reader of environment variables)
- [ ] `logging_config.py` (structured JSON logs, no personal data)
- [ ] `main.py` app factory with `/healthz`
- [ ] `Makefile` (`install`, `dev`, `lint`, `typecheck`, `test`, `check`, `docker`)
- [ ] `.gitignore`, `.env.example`, `LICENSE` (MIT)
- [ ] CI skeleton in `.github/workflows/ci.yml`
- [ ] README skeleton with the problem statement verbatim
- [ ] First commit; `make check` passes

### Phase 1: Domain engine and data
- [ ] `domain/models.py` (typed domain models)
- [ ] `data/aqi_breakpoints.yaml` verified against the CPCB table (source URL and date recorded)
- [ ] `domain/aqi.py` (sub-index interpolation, max rule, categories, missing-data handling)
- [ ] Rolling 24 h mean and CO unit conversion
- [ ] `domain/forecast.py` (hourly categories, ranked windows, worst window)
- [ ] `data/assumptions.yaml` (value, range, unit, source_url, confidence, note for every entry)
- [ ] `domain/exposure.py` (steady-state model per build.md 3.3)
- [ ] `domain/impact.py` (scenarios, cigarette equivalent, kg CO2e)
- [ ] `data/interventions.yaml` (at least 20 entries across all categories)
- [ ] `domain/recommend.py` (filter, rank, top 6 plus community items)
- [ ] `data/grap.yaml` and `domain/grap.py` (bands, NCR bounding box, wording rule)
- [ ] Unit tests for every domain module (boundaries, monotonicity, ranking)
- [ ] Data schema tests (confidence rule, source rule)
- [ ] Domain coverage >= 95%

### Phase 2: Adapters and cache
- [ ] `adapters/protocols.py` (AirQualitySource, Geocoder)
- [ ] `adapters/cache.py` (TTL cache with stale reads)
- [ ] `adapters/open_meteo.py` air quality (confirm parameter names in the docs)
- [ ] Geocoding adapter
- [ ] Timeouts, retries with backoff on 5xx, never retry 4xx
- [ ] Stale-cache fallback and 503 path
- [ ] `respx` tests including upstream failure
- [ ] (Stretch, P2) `adapters/openaq.py` behind `OPENAQ_API_KEY`

### Phase 3: LLM chain, number guard, templates
- [ ] `llm/providers.py` (OpenAI-compatible client over httpx, env-driven)
- [ ] `llm/chain.py` (ordered failover, per-provider circuit breaker)
- [ ] `prompts/narrator.md` (schema, rules, reading level)
- [ ] `llm/narrator.py` (prompt build, JSON schema validation)
- [ ] `llm/number_guard.py` (including Devanagari digits)
- [ ] `llm/templates.py` English for every intervention and the day summary
- [ ] `llm/templates.py` Hindi for every intervention and the day summary (flag for human review)
- [ ] Narration cache keyed by profile hash, AQI bucket, window signature, language
- [ ] LLM chain tests (success, 429, timeout, malformed JSON, guard rejection, all fail, breaker)
- [ ] A full plan is produced with `LLM_PROVIDERS=none`

### Phase 4: API and security
- [ ] `api/schemas.py` (extra="forbid", bounded types)
- [ ] Routes: `/healthz`, `/api/v1/meta`, `/api/v1/geocode`, `/api/v1/plan`, `/api/v1/whatif`
- [ ] `api/security.py` headers and CSP (FRAME_ANCESTORS from env)
- [ ] Rate limiting (token bucket, `Retry-After`, TRUST_PROXY option)
- [ ] Body size limit (10 KB)
- [ ] `api/errors.py` (problem-JSON, no stack traces, request id)
- [ ] GZip middleware; static files mounted; cache headers
- [ ] API tests (happy paths, stale, upstream down, no-LLM mode)
- [ ] Security tests (unknown fields, bad lat/lon, oversize, bad lang, 429, headers, no secrets in logs)

### Phase 5: Frontend, UX, accessibility
- [ ] CSS tokens (colours, type scale, two radii) in `app.css`
- [ ] Fonts self-hosted with licence (or documented system-font fallback)
- [ ] `index.html` landmarks, one h1, skip link, lang attribute
- [ ] Onboarding form (fieldset/legend, defaults, location search and pick)
- [ ] Headline sentence from the engine
- [ ] Day ribbon with keyboard navigation and accessible names
- [ ] Table equivalent of the ribbon
- [ ] Plan list with impact statements
- [ ] What-if panel (calls `/whatif`, polite live region)
- [ ] i18n `en.json` and `hi.json` with identical keys, language toggle
- [ ] localStorage profile with "Forget my details"
- [ ] States: first visit, loading, error, stale data, basic mode, no data
- [ ] Print stylesheet (one-page A4)
- [ ] Share-with-your-building message and copy button
- [ ] Contrast test from the token file passes
- [ ] Size budgets met (JS <= 30 KB, CSS <= 20 KB)
- [ ] Manual checks done: 320 px width, 200% zoom, keyboard only, no CSP errors in the console, none of the build.md 7.3 patterns present

### Phase 6: Docs, Docker, CI, deploy
- [ ] `Dockerfile` (non-root, port 7860, HEALTHCHECK) and `.dockerignore`
- [ ] README: pitch, problem statement, traceability table with real paths and test names
- [ ] README: Mermaid architecture, quick start, config table, deploy to Hugging Face, limitations
- [ ] README: Space front matter, CAMS and Open-Meteo attribution, badges
- [ ] `docs/ARCHITECTURE.md`
- [ ] `docs/ASSUMPTIONS.md` (every coefficient, source or "estimate", limits of the model)
- [ ] `SECURITY.md` (threat model, data flow, reporting)
- [ ] `docs/DECISIONS.md` (include "Hindi strings need human review")
- [ ] `docs/DEMO_SCRIPT.md` (90-second script from build.md section 10)
- [ ] CI complete (ruff, format, mypy, pytest with coverage gate, pip-audit, docker build, size check)
- [ ] `docker build` and `docker run -p 7860:7860` verified

### Phase 7: Final audit and cleanup
- [ ] `make check` passes (record numbers below)
- [ ] Works with `LLM_PROVIDERS=none` and with a real provider key
- [ ] Secret scan clean; repo under 10 MB
- [ ] Every assumptions and interventions entry has `confidence`; no invented citations
- [ ] Attribution visible in the UI footer and README
- [ ] No inline scripts or styles; no external browser requests
- [ ] Traceability table verified against real files
- [ ] Moved `build.md` to `docs/BUILD_SPEC.md`; moved `PROGRESS.md` and `MASTER_PROMPT.md` to `docs/`; status set to COMPLETE

---

## Verified state (real outputs only; update at every gate)

| Check | Result | Date |
|---|---|---|
| Tests passed / total | - | - |
| Coverage overall / domain | - / - | - |
| ruff check and format | - | - |
| mypy --strict | - | - |
| pip-audit | - | - |
| docker build and run | - | - |
| Repo size (MB) | - | - |
| Lighthouse (accessibility / performance) if measured | - | - |

---

## Decisions made (full list in `docs/DECISIONS.md`; put the important ones here)

- (none yet)

## Known issues and deferred work

- (none yet)

## Environment notes

- Python version: -
- Commands that work: -
- Secrets set locally (names only, never values): -
- Remote: -

---

## Handoff log (append only, newest at the bottom)

| UTC time | Agent / model | What was done | Overall % | Next action |
|---|---|---|---|---|
| - | - | Project started from template | 0% | Phase 0 |
