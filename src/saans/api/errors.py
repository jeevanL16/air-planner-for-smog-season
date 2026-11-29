"""Problem-JSON error handlers (never emit stack traces or secrets)."""

import logging

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from saans.adapters.protocols import UpstreamServiceError
from saans.api.schemas import ProblemDetail

logger = logging.getLogger("saans.api")


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "unknown"))


def _problem_response(
    status_code: int,
    problem_type: str,
    title: str,
    detail: str,
    request_id: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    body = ProblemDetail(
        type=problem_type,
        title=title,
        detail=detail,
        request_id=request_id,
    ).model_dump()
    return JSONResponse(
        status_code=status_code,
        content=body,
        media_type="application/problem+json",
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register uniform problem-JSON handlers on the FastAPI app."""

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        errors = exc.errors()
        summary = "; ".join(
            f"{'.'.join(str(p) for p in err.get('loc', ()))}: {err.get('msg', 'invalid')}"
            for err in errors[:3]
        )
        return _problem_response(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "https://saans.invalid/errors/validation",
            "Invalid request input",
            summary or "Request validation failed.",
            _request_id(request),
        )

    @app.exception_handler(UpstreamServiceError)
    async def handle_upstream_error(request: Request, exc: UpstreamServiceError) -> JSONResponse:
        return _problem_response(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "https://saans.invalid/errors/upstream-unavailable",
            "Air-quality data temporarily unavailable",
            str(exc) or "Could not reach the air-quality service. Please try again shortly.",
            _request_id(request),
        )

    @app.exception_handler(HTTPException)
    async def handle_http_exception(request: Request, exc: HTTPException) -> JSONResponse:
        return _problem_response(
            exc.status_code,
            "https://saans.invalid/errors/http",
            "Request failed",
            str(exc.detail) if exc.detail else "Request could not be processed.",
            _request_id(request),
            headers=dict(exc.headers) if exc.headers else None,
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, _exc: Exception) -> JSONResponse:
        req_id = _request_id(request)
        logger.error("Unhandled internal error", extra={"request_id": req_id})
        return _problem_response(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "https://saans.invalid/errors/internal",
            "Internal server error",
            "An unexpected error occurred. Please retry.",
            req_id,
        )
