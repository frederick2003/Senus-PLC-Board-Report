"""AC-1: ingest verifies hashes, skips duplicates, stores originals and is idempotent."""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from source_corpus import (
    ANNUAL_REPORT_PATH,
    DUPLICATE_PATH,
    FIXTURE_DOCX_NAMED_PDF_BYTES,
    FIXTURE_PDF_BYTES,
    PRESS_RELEASE_PATH,
    SourceCorpus,
    build_source_corpus,
    sha256_of,
    write_source_file,
)
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.exceptions import SourceFileMissing, SourceHashMismatch
from app.models import Document, Entity, Period
from app.services.extraction.ingest import ingest_catalog
from app.services.extraction.storage import LocalDocumentStore, build_storage_key

pytestmark = pytest.mark.integration


@pytest.fixture
async def session_factory(
    empty_database_url: str, empty_database_alembic_config: Config
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """A fresh database per test, so ingest runs start from nothing and never share rows."""
    await asyncio.to_thread(command.upgrade, empty_database_alembic_config, "head")
    engine = create_async_engine(empty_database_url, poolclass=NullPool)
    try:
        yield async_sessionmaker(engine, expire_on_commit=False)
    finally:
        await engine.dispose()


@pytest.fixture
def source_corpus(tmp_path: Path) -> SourceCorpus:
    return build_source_corpus(tmp_path)


@pytest.fixture
def store(tmp_path: Path) -> LocalDocumentStore:
    return LocalDocumentStore(tmp_path / "store")


async def run_ingest(
    session_factory: async_sessionmaker[AsyncSession],
    store: LocalDocumentStore,
    source_corpus: SourceCorpus,
) -> object:
    async with session_factory() as session:
        return await ingest_catalog(session, store, source_corpus.catalog, source_corpus.source_dir)


async def fetch_documents(session_factory: async_sessionmaker[AsyncSession]) -> list[Document]:
    async with session_factory() as session:
        return list(await session.scalars(select(Document).order_by(Document.catalog_id)))


async def count_rows(
    session_factory: async_sessionmaker[AsyncSession], model: type[Entity] | type[Period]
) -> int:
    async with session_factory() as session:
        return int(await session.scalar(select(func.count()).select_from(model)) or 0)


def list_stored_files(store: LocalDocumentStore) -> list[Path]:
    if not store.root.exists():
        return []
    return [path for path in store.root.rglob("*") if path.is_file()]


async def test_ingest_registers_documents_and_seeds_reference_data(
    session_factory: async_sessionmaker[AsyncSession],
    store: LocalDocumentStore,
    source_corpus: SourceCorpus,
) -> None:
    async with session_factory() as session:
        report = await ingest_catalog(
            session, store, source_corpus.catalog, source_corpus.source_dir
        )

    assert sorted(report.registered) == ["annual-report", "press-release"]
    assert report.files_stored == 2
    documents = await fetch_documents(session_factory)
    assert [document.catalog_id for document in documents] == ["annual-report", "press-release"]
    annual_report = documents[0]
    assert annual_report.sha256 == sha256_of(FIXTURE_PDF_BYTES)
    assert annual_report.storage_key == build_storage_key(annual_report.sha256)
    assert (annual_report.entity_id, annual_report.period_id) == ("senus-plc", "FY2026")
    assert (annual_report.basis, annual_report.audited) == ("mixed", True)
    assert await store.read(annual_report.storage_key) == FIXTURE_PDF_BYTES
    assert await count_rows(session_factory, Entity) == 2
    assert await count_rows(session_factory, Period) == 2


async def test_ingest_registers_docx_named_pdf_as_pdf(
    session_factory: async_sessionmaker[AsyncSession],
    store: LocalDocumentStore,
    source_corpus: SourceCorpus,
) -> None:
    await run_ingest(session_factory, store, source_corpus)

    press_release = (await fetch_documents(session_factory))[1]
    assert press_release.media_type == "application/pdf"
    assert press_release.sha256 == sha256_of(FIXTURE_DOCX_NAMED_PDF_BYTES)
    assert (press_release.basis, press_release.unit, press_release.audited) == (None, None, None)


async def test_ingest_skips_listed_duplicate(
    session_factory: async_sessionmaker[AsyncSession],
    store: LocalDocumentStore,
    source_corpus: SourceCorpus,
) -> None:
    async with session_factory() as session:
        report = await ingest_catalog(
            session, store, source_corpus.catalog, source_corpus.source_dir
        )

    assert report.skipped_duplicates == [DUPLICATE_PATH]
    documents = await fetch_documents(session_factory)
    assert len(documents) == 2
    assert len({document.sha256 for document in documents}) == 2


async def test_ingest_rejects_duplicate_that_is_not_identical(
    session_factory: async_sessionmaker[AsyncSession],
    store: LocalDocumentStore,
    source_corpus: SourceCorpus,
) -> None:
    write_source_file(source_corpus.source_dir, DUPLICATE_PATH, b"%PDF-1.7\n% edited copy\n")

    with pytest.raises(SourceHashMismatch, match=DUPLICATE_PATH):
        await run_ingest(session_factory, store, source_corpus)

    assert await fetch_documents(session_factory) == []


async def test_ingest_rerun_changes_nothing(
    session_factory: async_sessionmaker[AsyncSession],
    store: LocalDocumentStore,
    source_corpus: SourceCorpus,
) -> None:
    await run_ingest(session_factory, store, source_corpus)
    first_rows = {
        document.catalog_id: (document.id, document.created_at)
        for document in await fetch_documents(session_factory)
    }

    async with session_factory() as session:
        report = await ingest_catalog(
            session, store, source_corpus.catalog, source_corpus.source_dir
        )

    assert report.registered == []
    assert report.updated == []
    assert sorted(report.unchanged) == ["annual-report", "press-release"]
    assert report.files_stored == 0
    second_rows = {
        document.catalog_id: (document.id, document.created_at)
        for document in await fetch_documents(session_factory)
    }
    assert second_rows == first_rows
    assert await count_rows(session_factory, Entity) == 2
    assert await count_rows(session_factory, Period) == 2


async def test_ingest_hash_mismatch_names_file_and_registers_nothing(
    session_factory: async_sessionmaker[AsyncSession],
    store: LocalDocumentStore,
    source_corpus: SourceCorpus,
) -> None:
    # The press release is catalogued after the annual report, so a stage that stored each file
    # as it verified it would already have written the annual report when this mismatch is found.
    write_source_file(source_corpus.source_dir, PRESS_RELEASE_PATH, b"%PDF-1.7\n% tampered\n")

    with pytest.raises(SourceHashMismatch, match=PRESS_RELEASE_PATH):
        await run_ingest(session_factory, store, source_corpus)

    assert await fetch_documents(session_factory) == []
    assert await count_rows(session_factory, Entity) == 0
    assert await count_rows(session_factory, Period) == 0
    assert list_stored_files(store) == []


async def test_ingest_missing_file_names_it(
    session_factory: async_sessionmaker[AsyncSession],
    store: LocalDocumentStore,
    source_corpus: SourceCorpus,
) -> None:
    (source_corpus.source_dir / ANNUAL_REPORT_PATH).unlink()

    with pytest.raises(SourceFileMissing, match=ANNUAL_REPORT_PATH):
        await run_ingest(session_factory, store, source_corpus)
