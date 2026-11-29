# Architectural & Engineering Decisions

This log captures choices made when implementing the specification in `build.md`.

## 2026-11-29 — Phase 0: Scaffold & tooling

- **Specification filename**: The specification arrived in the workspace as `build (1).md`; we keep `build.md` as the canonical path referenced by `PROGRESS.md` and rename `build (1).md` to `build.md` during Phase 0 (and will move it to `docs/BUILD_SPEC.md` in Phase 7). `MASTER_PROMPT.md` was provided directly in the session prompt and not as a workspace file.
- **Virtual environment & Python 3.12**: Local development uses `uv venv --python 3.12 .venv` on Windows so local tooling matches the Python 3.12 runtime in `Dockerfile` and CI. `Makefile` targets follow GNU Make conventions for CI/Unix while local Windows verification invokes `.venv\Scripts\*` directly when `make` is unavailable.
- **Default `LLM_PROVIDERS`**: `Settings.llm_providers` defaults to `"none"` so local runs and tests work deterministically with zero API keys, while `.env.example` documents `LLM_PROVIDERS=groq,gemini,none` for deployments.
- **Secret protection in settings**: `GROQ_API_KEY`, `GEMINI_API_KEY`, and `OPENAQ_API_KEY` are modeled with `pydantic.SecretStr` so secrets cannot leak into logs, reprs, or serialized diagnostics.
