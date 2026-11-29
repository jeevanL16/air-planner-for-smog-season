"""Environment-backed application configuration (single reader of env vars)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed runtime settings loaded from environment variables or .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: Literal["dev", "prod", "test"] = "dev"
    app_version: str = "0.1.0"
    assumptions_version: str = "0.1.0"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    trust_proxy: bool = False
    frame_ancestors: str = "'self' https://huggingface.co"

    rate_limit_plan_per_min: int = Field(default=20, ge=1, le=600)
    rate_limit_geocode_per_min: int = Field(default=40, ge=1, le=600)
    http_timeout_seconds: float = Field(default=5.0, gt=0.5, le=30.0)
    llm_timeout_seconds: float = Field(default=8.0, gt=0.5, le=30.0)

    llm_providers: str = "none"
    groq_api_key: SecretStr | None = None
    groq_model: str = ""
    groq_base_url: str = "https://api.groq.com/openai/v1"

    gemini_api_key: SecretStr | None = None
    gemini_model: str = ""
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta/openai"

    openaq_api_key: SecretStr | None = None

    def provider_order(self) -> list[str]:
        """Return the configured ordered list of LLM provider names."""
        return [item.strip().lower() for item in self.llm_providers.split(",") if item.strip()]

    def has_provider_credentials(self, provider: str) -> bool:
        """Return True if the named provider has both an API key and a model configured."""
        if provider == "groq":
            return bool(
                self.groq_api_key and self.groq_api_key.get_secret_value() and self.groq_model
            )
        if provider == "gemini":
            return bool(
                self.gemini_api_key and self.gemini_api_key.get_secret_value() and self.gemini_model
            )
        return False


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached Settings instance."""
    return Settings()
