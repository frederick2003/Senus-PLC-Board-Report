from pathlib import Path

import pytest
from pydantic import PostgresDsn, SecretStr, ValidationError

from app.core.config import Settings, load_settings
from app.main import create_app

VALID_DATABASE_URL = "postgresql+asyncpg://u:p@localhost:5432/db"
VALID_DSN = PostgresDsn(VALID_DATABASE_URL)


# Variables the LLM and document-store tests assert defaults for; a developer's shell may set them.
LLM_AND_STORE_VARIABLES = (
    "ANTHROPIC_API_KEY",
    "LLM_EXTRACTION_MODEL",
    "LLM_REASONING_MODEL",
    "LLM_TIMEOUT_SECONDS",
    "LLM_EXTRACTION_EFFORT",
    "DOCUMENT_STORE",
    "DOCUMENT_STORE_PATH",
    "S3_BUCKET",
)


@pytest.fixture(autouse=True)
def clear_settings_cache() -> None:
    load_settings.cache_clear()


@pytest.fixture(autouse=True)
def clear_llm_and_store_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for variable in LLM_AND_STORE_VARIABLES:
        monkeypatch.delenv(variable, raising=False)


def test_settings_rejects_missing_database_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)

    with pytest.raises(ValidationError, match="database_url"):
        Settings(app_env="test", _env_file=None)


def test_settings_rejects_sync_postgres_driver() -> None:
    with pytest.raises(ValidationError, match="postgresql\\+asyncpg"):
        Settings(
            app_env="test",
            database_url=PostgresDsn("postgresql://u:p@localhost/db"),
            _env_file=None,
        )


def test_create_app_fails_fast_when_environment_is_incomplete(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("APP_ENV", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)  # no .env file to fall back on

    with pytest.raises(ValidationError):
        create_app()


def test_settings_reads_values_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("DATABASE_URL", VALID_DATABASE_URL)
    monkeypatch.setenv("LOG_LEVEL", "DEBUG")

    settings = Settings(_env_file=None)

    assert settings.app_env == "local"
    assert settings.log_level == "DEBUG"
    assert str(settings.database_url) == VALID_DATABASE_URL


def test_settings_llm_and_document_store_defaults() -> None:
    settings = Settings(app_env="test", database_url=VALID_DSN, _env_file=None)

    assert settings.anthropic_api_key is None
    assert settings.llm_extraction_model == "claude-sonnet-5-5"
    assert settings.llm_reasoning_model == "claude-opus-5-5"
    assert settings.llm_extraction_effort == "medium"
    assert settings.document_store == "local"
    assert settings.s3_bucket is None


def test_settings_reads_llm_and_store_values_from_environment(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setenv("APP_ENV", "local")
    monkeypatch.setenv("DATABASE_URL", VALID_DATABASE_URL)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-test-not-a-real-key")
    monkeypatch.setenv("LLM_EXTRACTION_MODEL", "claude-test-extraction")
    monkeypatch.setenv("LLM_EXTRACTION_EFFORT", "high")
    monkeypatch.setenv("DOCUMENT_STORE", "s3")
    monkeypatch.setenv("S3_BUCKET", "senus-documents-test")
    monkeypatch.setenv("DOCUMENT_STORE_PATH", str(tmp_path))

    settings = Settings(_env_file=None)

    assert settings.anthropic_api_key is not None
    assert settings.anthropic_api_key.get_secret_value() == "sk-ant-test-not-a-real-key"
    assert settings.llm_extraction_model == "claude-test-extraction"
    assert settings.llm_extraction_effort == "high"
    assert settings.document_store == "s3"
    assert settings.s3_bucket == "senus-documents-test"
    assert settings.document_store_path == tmp_path


def test_settings_never_reveal_the_api_key_in_repr() -> None:
    settings = Settings(
        app_env="test",
        database_url=VALID_DSN,
        anthropic_api_key=SecretStr("sk-ant-test-not-a-real-key"),
        _env_file=None,
    )

    assert "sk-ant-test-not-a-real-key" not in repr(settings)
    assert "sk-ant-test-not-a-real-key" not in str(settings.model_dump())


def test_settings_treat_empty_api_key_and_bucket_as_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setenv("S3_BUCKET", "")

    settings = Settings(app_env="test", database_url=VALID_DSN, _env_file=None)

    assert settings.anthropic_api_key is None
    assert settings.s3_bucket is None


def test_settings_reject_s3_store_without_bucket() -> None:
    with pytest.raises(ValidationError, match="S3_BUCKET must be set"):
        Settings(app_env="test", database_url=VALID_DSN, document_store="s3", _env_file=None)


def test_settings_reject_unknown_document_store() -> None:
    with pytest.raises(ValidationError, match="document_store"):
        Settings(
            app_env="test",
            database_url=VALID_DSN,
            document_store="ftp",  # type: ignore[arg-type]
            _env_file=None,
        )
