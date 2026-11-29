"""Shared pytest fixtures for Saans tests."""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from saans.main import create_app
from saans.settings import Settings


@pytest.fixture
def test_settings() -> Settings:
    """Return deterministic test settings with LLMs disabled."""
    return Settings(app_env="test", log_level="WARNING", llm_providers="none")


@pytest.fixture
def client(test_settings: Settings) -> Iterator[TestClient]:
    """Return a FastAPI TestClient using deterministic test settings."""
    app = create_app(settings=test_settings)
    with TestClient(app) as test_client:
        yield test_client
