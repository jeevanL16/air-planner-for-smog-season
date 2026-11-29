"""Security headers, request-size limits, token-bucket rate limiter, and safe access logs."""

import logging
import math
import time
import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from saans.api.schemas import ProblemDetail
from saans.settings import Settings

logger = logging.getLogger("saans.access")
_MAX_BODY_BYTES = 10 * 1024  # 10 KB hard cap


@dataclass
class _Bucket:
    tokens: float
    last_refill: float


class TokenBucketRateLimiter:
    """In-memory per-IP token-bucket rate limiter."""

    def __init__(self, clock: Callable[[], float] | None = None) -> None:
        self._clock = clock or time.monotonic
        self._buckets: dict[tuple[str, str], _Bucket] = {}

    def check(self, key: str, ip: str, limit_per_min: int) -> int | None:
        """Consume one token; return None if allowed or retry-after seconds if limited."""
        now = self._clock()
        rate_per_sec = limit_per_min / 60.0
        bucket_key = (key, ip)
        bucket = self._buckets.get(bucket_key)
        if bucket is None:
            bucket = _Bucket(tokens=float(limit_per_min), last_refill=now)
            self._buckets[bucket_key] = bucket
        else:
            elapsed = max(0.0, now - bucket.last_refill)
            bucket.tokens = min(float(limit_per_min), bucket.tokens + elapsed * rate_per_sec)
            bucket.last_refill = now

        if bucket.tokens >= 1.0:
            bucket.tokens -= 1.0
            return None

        needed = 1.0 - bucket.tokens
        retry_after = max(1, math.ceil(needed / rate_per_sec))
        return retry_after


def resolve_client_ip(request: Request, trust_proxy: bool) -> str:
    """Extract client IP, consulting X-Forwarded-For only when TRUST_PROXY=1."""
    if trust_proxy:
        xff = request.headers.get("x-forwarded-for", "")
        if xff.strip():
            return xff.split(",")[0].strip()
    if request.client is not None and request.client.host:
        return request.client.host
    return "unknown"


def apply_security_headers(response: Response, settings: Settings, path: str) -> None:
    """Attach mandatory CSP, security, and cache-control headers to every response."""
    csp = (
        "default-src 'self'; "
        "script-src 'self'; "
        "style-src 'self'; "
        "img-src 'self' data:; "
        "connect-src 'self'; "
        "base-uri 'none'; "
        "form-action 'self'; "
        f"frame-ancestors {settings.frame_ancestors}"
    )
    response.headers["Content-Security-Policy"] = csp
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), camera=(), microphone=()"
    if path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    elif path in {"/", "/index.html"}:
        response.headers["Cache-Control"] = "no-cache"
    elif path.startswith("/static/"):
        response.headers["Cache-Control"] = "public, max-age=86400"


def _rate_limit_for_path(path: str, settings: Settings) -> tuple[str, int] | None:
    if path in {"/api/v1/plan", "/api/v1/whatif"}:
        return ("plan_whatif", settings.rate_limit_plan_per_min)
    if path == "/api/v1/geocode":
        return ("geocode", settings.rate_limit_geocode_per_min)
    return None


def _limit_problem(
    status_code: int,
    problem_type: str,
    title: str,
    detail: str,
    request_id: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content=ProblemDetail(
            type=problem_type,
            title=title,
            detail=detail,
            request_id=request_id,
        ).model_dump(),
        media_type="application/problem+json",
        headers=headers,
    )


class SecurityMiddleware(BaseHTTPMiddleware):
    """Enforce body size cap, rate limits, security headers, and safe access logging."""

    def __init__(
        self,
        app: ASGIApp,
        settings: Settings,
        limiter: TokenBucketRateLimiter | None = None,
    ) -> None:
        super().__init__(app)
        self._settings = settings
        self._limiter = limiter or TokenBucketRateLimiter()

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        """Process request through security checks and attach headers on the way out."""
        start = time.perf_counter()
        req_id = request.headers.get("x-request-id") or uuid.uuid4().hex[:12]
        request.state.request_id = req_id
        path = request.url.path

        response = await self._check_limits(request, req_id, path)
        if response is None:
            response = await call_next(request)

        apply_security_headers(response, self._settings, path)
        response.headers["X-Request-Id"] = req_id

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        logger.info(
            "request completed",
            extra={
                "request_id": req_id,
                "route": path,
                "status_code": response.status_code,
                "latency_ms": latency_ms,
            },
        )
        return response

    async def _check_limits(self, request: Request, req_id: str, path: str) -> Response | None:
        content_length = request.headers.get("content-length")
        if (
            content_length is not None
            and content_length.isdigit()
            and int(content_length) > _MAX_BODY_BYTES
        ):
            return _limit_problem(
                status.HTTP_413_CONTENT_TOO_LARGE,
                "https://saans.invalid/errors/payload-too-large",
                "Request body too large",
                "Request payload exceeds the 10 KB limit.",
                req_id,
            )

        if request.method in {"POST", "PUT", "PATCH"}:
            body = await request.body()
            if len(body) > _MAX_BODY_BYTES:
                return _limit_problem(
                    status.HTTP_413_CONTENT_TOO_LARGE,
                    "https://saans.invalid/errors/payload-too-large",
                    "Request body too large",
                    "Request payload exceeds the 10 KB limit.",
                    req_id,
                )

        bucket_spec = _rate_limit_for_path(path, self._settings)
        if bucket_spec is not None:
            bucket_name, limit = bucket_spec
            client_ip = resolve_client_ip(request, self._settings.trust_proxy)
            retry_after = self._limiter.check(bucket_name, client_ip, limit)
            if retry_after is not None:
                return _limit_problem(
                    status.HTTP_429_TOO_MANY_REQUESTS,
                    "https://saans.invalid/errors/rate-limited",
                    "Too many requests",
                    "Rate limit exceeded. Please wait before trying again.",
                    req_id,
                    headers={"Retry-After": str(retry_after)},
                )
        return None
