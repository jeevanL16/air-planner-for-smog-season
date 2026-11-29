"""Structured JSON logging configuration without personal data."""

import json
import logging
from datetime import UTC, datetime


class JsonFormatter(logging.Formatter):
    """Format log records as single-line JSON with safe operational fields only."""

    _ALLOWED_EXTRA_KEYS = ("request_id", "route", "status_code", "latency_ms", "provider")

    def format(self, record: logging.LogRecord) -> str:
        """Serialize a LogRecord into a JSON string."""
        payload: dict[str, object] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        for key in self._ALLOWED_EXTRA_KEYS:
            value = getattr(record, key, None)
            if value is not None:
                payload[key] = value
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger to emit structured JSON to stdout/stderr."""
    root = logging.getLogger()
    root.setLevel(level.upper())

    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    # Preserve pytest's LogCaptureHandler during test runs while avoiding duplicate stream handlers.
    preserved = [h for h in root.handlers if type(h).__name__ == "LogCaptureHandler"]
    root.handlers = [*preserved, handler]

    for noisy_logger in ("uvicorn.access", "httpx", "httpcore"):
        logging.getLogger(noisy_logger).setLevel(logging.WARNING)
