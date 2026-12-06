"""The `python -m app.cli ingest` command's exit codes and messages (AC-1)."""

from pathlib import Path

import pytest
from source_corpus import (
    ANNUAL_REPORT_PATH,
    build_source_corpus,
    render_catalog_yaml,
    write_source_file,
)

from app.cli import EXIT_DOMAIN_ERROR, main
from app.core.config import load_settings

# Unreachable on purpose: the hash check fails before ingest opens a connection.
UNREACHABLE_DATABASE_URL = "postgresql+asyncpg://test:test@127.0.0.1:1/unreachable"


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    load_settings.cache_clear()
    monkeypatch.chdir(tmp_path)  # no .env file to pick up
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DATABASE_URL", UNREACHABLE_DATABASE_URL)
    monkeypatch.setenv("LOG_JSON", "false")
    monkeypatch.setenv("DOCUMENT_STORE", "local")
    monkeypatch.setenv("DOCUMENT_STORE_PATH", str(tmp_path / "store"))


def write_catalog(tmp_path: Path) -> Path:
    catalog_path = tmp_path / "data-catalog.yaml"
    catalog_path.write_text(render_catalog_yaml(), encoding="utf-8")
    return catalog_path


def test_cli_ingest_exits_non_zero_naming_mismatched_file(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    corpus = build_source_corpus(tmp_path)
    write_source_file(corpus.source_dir, ANNUAL_REPORT_PATH, b"%PDF-1.7\n% tampered\n")

    exit_code = main(
        ["ingest", "--catalog", str(write_catalog(tmp_path)), "--source", str(corpus.source_dir)]
    )

    assert exit_code == EXIT_DOMAIN_ERROR
    output = capsys.readouterr().out
    assert "source_hash_mismatch" in output
    assert ANNUAL_REPORT_PATH in output


def test_cli_ingest_exits_non_zero_on_invalid_catalog(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    catalog_path = tmp_path / "data-catalog.yaml"
    catalog_path.write_text("schema_version: 2\n", encoding="utf-8")

    exit_code = main(["ingest", "--catalog", str(catalog_path), "--source", str(tmp_path)])

    assert exit_code == EXIT_DOMAIN_ERROR
    assert "catalog_invalid" in capsys.readouterr().out


def test_cli_requires_a_command() -> None:
    with pytest.raises(SystemExit) as raised:
        main([])

    assert raised.value.code == 2
