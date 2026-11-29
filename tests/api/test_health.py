"""Health endpoint and startup configuration tests."""

import json
import logging

import pytest
from fastapi.testclient import TestClient

from saans.logging_config import JsonFormatter
from saans.main import create_app
from saans.settings import Settings, get_settings


def test_healthz_returns_ok(client: TestClient) -> None:
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_settings_parses_provider_order_and_credentials() -> None:
    get_settings.cache_clear()
    settings = Settings(
        _env_file=None,
        llm_providers="groq, gemini, none",
        groq_api_key="test-secret-do-not-log",
        groq_model="llama-test",
    )
    assert settings.provider_order() == ["groq", "gemini", "none"]
    assert settings.has_provider_credentials("groq") is True
    assert settings.has_provider_credentials("gemini") is False
    assert settings.has_provider_credentials("unknown") is False


def test_startup_warns_without_leaking_secrets(
    caplog: pytest.LogCaptureFixture,
    capsys: pytest.CaptureFixture[str],
) -> None:
    secret_marker = "sk-super-secret-value-12345"  # noqa: S105 - dummy test value
    settings = Settings(
        app_env="test",
        llm_providers="groq,gemini,unknown,none",
        groq_api_key=secret_marker,
        groq_model="",
        gemini_api_key=secret_marker,
        gemini_model="gemini-test",
    )
    with caplog.at_level(logging.WARNING, logger="saans.app"), TestClient(create_app(settings)):
        pass

    messages = " ".join(record.getMessage() for record in caplog.records)
    stderr_out = capsys.readouterr().err
    assert "LLM provider enabled without key or model" in messages
    assert "Unknown LLM provider configured" in messages
    assert secret_marker not in messages
    assert secret_marker not in stderr_out


def test_json_formatter_outputs_safe_fields() -> None:
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="saans.test",
        level=logging.INFO,
        pathname="test.py",
        lineno=1,
        msg="request handled",
        args=(),
        exc_info=None,
    )
    record.request_id = "req-1"
    record.status_code = 200
    parsed = json.loads(formatter.format(record))
    assert parsed["level"] == "INFO"
    assert parsed["message"] == "request handled"
    assert parsed["request_id"] == "req-1"
    assert parsed["status_code"] == 200
