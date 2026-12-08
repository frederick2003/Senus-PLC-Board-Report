"""Typed application settings, loaded once from the environment."""

from functools import lru_cache
from pathlib import Path
from typing import Literal, Self

from fastapi import Request
from pydantic import Field, PostgresDsn, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

AppEnv = Literal["local", "test", "prod"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]
DocumentStoreKind = Literal["local", "s3"]
LlmEffort = Literal["low", "medium", "high", "xhigh", "max"]

ASYNC_POSTGRES_SCHEME = "postgresql+asyncpg"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    app_env: AppEnv
    database_url: PostgresDsn
    log_level: LogLevel = "INFO"
    log_json: bool = True
    db_ready_timeout_seconds: float = Field(default=2.0, gt=0)

    # LLM provider: the Anthropic API (ADR-0010). Model IDs live here, never in code.
    # The key is optional so the app and the tests start without one; only LLM calls need it.
    anthropic_api_key: SecretStr | None = None
    llm_extraction_model: str = Field(default="claude-sonnet-5-5", min_length=1)
    llm_reasoning_model: str = Field(default="claude-opus-5-5", min_length=1)
    llm_timeout_seconds: float = Field(default=300.0, gt=0)
    llm_extraction_effort: LlmEffort = "medium"

    # Where original source documents are kept (spec 004 AC-1): a local folder in dev and
    # tests, S3 in prod.
    document_store: DocumentStoreKind = "local"
    document_store_path: Path = Path("var/documents")
    s3_bucket: str | None = None

    @field_validator("anthropic_api_key", "s3_bucket", mode="before")
    @classmethod
    def treat_empty_as_unset(cls, value: object) -> object:
        # Compose passes `VAR=` for an unset optional variable; that means "not configured".
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def require_bucket_for_s3_store(self) -> Self:
        if self.document_store == "s3" and self.s3_bucket is None:
            raise ValueError("S3_BUCKET must be set when DOCUMENT_STORE is s3")
        return self

    @field_validator("database_url")
    @classmethod
    def require_async_driver(cls, database_url: PostgresDsn) -> PostgresDsn:
        # The app uses async SQLAlchemy throughout; a sync DSN would only fail at first query.
        if database_url.scheme != ASYNC_POSTGRES_SCHEME:
            raise ValueError(f"DATABASE_URL must use the {ASYNC_POSTGRES_SCHEME} scheme")
        return database_url


@lru_cache
def load_settings() -> Settings:
    """Read settings from the environment once per process.

    Raises:
        pydantic.ValidationError: if a required variable is missing or invalid,
            so the process fails fast at startup instead of on first use.
    """
    return Settings()


def get_settings(request: Request) -> Settings:
    """Dependency: the settings the running app was built with."""
    settings: Settings = request.app.state.settings
    return settings
