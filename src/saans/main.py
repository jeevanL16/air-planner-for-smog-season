"""FastAPI application factory for Saans."""

import logging
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from saans.adapters.open_meteo import OpenMeteoAirQualityClient, OpenMeteoGeocoder
from saans.adapters.protocols import AirQualitySource, Geocoder
from saans.api.errors import register_exception_handlers
from saans.api.routes import router as v1_router
from saans.api.security import SecurityMiddleware, TokenBucketRateLimiter
from saans.llm.narrator import PlanNarrator, build_provider_chain
from saans.logging_config import configure_logging
from saans.settings import Settings, get_settings

logger = logging.getLogger("saans.app")
_STATIC_DIR = Path(__file__).resolve().parent / "static"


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


def _make_lifespan(
    resolved_settings: Settings,
    air_quality_source: AirQualitySource | None,
    geocoder: Geocoder | None,
    narrator: PlanNarrator | None,
) -> Callable[[FastAPI], AbstractAsyncContextManager[None]]:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        configure_logging(resolved_settings.log_level)
        _warn_unconfigured_providers(resolved_settings)
        async with httpx.AsyncClient() as http_client:
            application.state.http_client = http_client
            application.state.air_quality_source = air_quality_source or OpenMeteoAirQualityClient(
                http_client, timeout_seconds=resolved_settings.http_timeout_seconds
            )
            application.state.geocoder = geocoder or OpenMeteoGeocoder(
                http_client, timeout_seconds=resolved_settings.http_timeout_seconds
            )
            application.state.narrator = narrator or PlanNarrator(
                build_provider_chain(resolved_settings, http_client)
            )
            yield

    return lifespan


def _register_static_routes(application: FastAPI) -> None:
    @application.get("/healthz", tags=["system"])
    def healthz() -> dict[str, str]:
        """Return liveness status with no external dependencies."""
        return {"status": "ok"}

    @application.get("/favicon.ico", include_in_schema=False)
    def favicon() -> Response:
        """Return empty 204 response so browsers do not log 404 console errors."""
        return Response(status_code=204)

    @application.get("/", include_in_schema=False, response_model=None)
    def serve_index() -> Response:
        index_path = _STATIC_DIR / "index.html"
        if index_path.is_file():
            return FileResponse(index_path, media_type="text/html; charset=utf-8")
        return JSONResponse({"status": "ok", "message": "Saans API ready"}, status_code=200)

    if _STATIC_DIR.is_dir():
        application.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")


def create_app(
    settings: Settings | None = None,
    air_quality_source: AirQualitySource | None = None,
    geocoder: Geocoder | None = None,
    narrator: PlanNarrator | None = None,
) -> FastAPI:
    """Create and configure the FastAPI application instance."""
    resolved_settings = settings or get_settings()
    application = FastAPI(
        title="Saans",
        version=resolved_settings.app_version,
        docs_url=None if resolved_settings.app_env == "prod" else "/docs",
        redoc_url=None,
        lifespan=_make_lifespan(resolved_settings, air_quality_source, geocoder, narrator),
    )
    application.state.settings = resolved_settings
    application.add_middleware(GZipMiddleware, minimum_size=500)
    application.add_middleware(
        SecurityMiddleware,
        settings=resolved_settings,
        limiter=TokenBucketRateLimiter(),
    )
    register_exception_handlers(application)
    application.include_router(v1_router)
    _register_static_routes(application)
    return application


app = create_app()
