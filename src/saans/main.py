"""FastAPI application factory for Saans."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from saans.logging_config import configure_logging
from saans.settings import Settings, get_settings

logger = logging.getLogger("saans.app")


def _warn_unconfigured_providers(settings: Settings) -> None:
    """Log warnings when a configured LLM provider lacks a key or model (never logs secrets)."""
    for provider in settings.provider_order():
        if provider == "none":
            continue
        if provider not in {"groq", "gemini"}:
            logger.warning("Unknown LLM provider configured", extra={"provider": provider})
            continue
        if not settings.has_provider_credentials(provider):
            logger.warning(
                "LLM provider enabled without key or model; falling back when needed",
                extra={"provider": provider},
            )


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        configure_logging(resolved_settings.log_level)
        _warn_unconfigured_providers(resolved_settings)
        yield

    application = FastAPI(
        title="Saans",
        version=resolved_settings.app_version,
        docs_url=None if resolved_settings.app_env == "prod" else "/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    application.state.settings = resolved_settings

    @application.get("/healthz", tags=["system"])
    def healthz() -> dict[str, str]:
        """Return liveness status with no external dependencies."""
        return {"status": "ok"}

    return application


app = create_app()
