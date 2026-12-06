"""The `ingest` stage: verify each catalogued file, store the original and register it (AC-1, AC-2).

Every file is read and verified before anything is stored or written, so a single hash
mismatch leaves the database and the document store exactly as they were.
"""

import asyncio
import hashlib
from dataclasses import dataclass, field
from pathlib import Path

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import SourceFileMissing, SourceHashMismatch, UnsupportedFormat
from app.models import Document
from app.repositories.document_repository import UpsertOutcome, upsert_catalogued_document
from app.repositories.reference_repository import upsert_entity, upsert_period
from app.services.extraction.catalog import Catalog, CatalogDocument
from app.services.extraction.storage import PDF_MEDIA_TYPE, DocumentStore, build_storage_key

logger = structlog.get_logger(__name__)

PDF_MAGIC = b"%PDF-"


@dataclass(frozen=True)
class VerifiedSource:
    """A catalogued file whose bytes matched the catalogue's SHA-256 and sniffed as a PDF."""

    document: CatalogDocument
    content: bytes
    media_type: str


@dataclass
class IngestReport:
    registered: list[str] = field(default_factory=list)
    updated: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    skipped_duplicates: list[str] = field(default_factory=list)
    files_stored: int = 0

    def record(self, catalog_id: str, outcome: UpsertOutcome) -> None:
        outcomes = {
            UpsertOutcome.REGISTERED: self.registered,
            UpsertOutcome.UPDATED: self.updated,
            UpsertOutcome.UNCHANGED: self.unchanged,
        }
        outcomes[outcome].append(catalog_id)


def detect_media_type(content: bytes) -> str:
    """Decide the format from the file's bytes, never its name (AC-2).

    Raises:
        UnsupportedFormat: for anything that isn't a PDF, including a real DOCX (a ZIP).
    """
    if content.startswith(PDF_MAGIC):
        return PDF_MEDIA_TYPE
    raise UnsupportedFormat("only PDF documents are supported (the file does not start %PDF-)")


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def resolve_source_path(source_dir: Path, relative_path: str) -> Path:
    path = (source_dir / relative_path).resolve()
    if not path.is_relative_to(source_dir.resolve()):
        raise SourceFileMissing(f"{relative_path}: path escapes the source folder")
    return path


async def read_source_file(source_dir: Path, relative_path: str) -> bytes | None:
    """The file's bytes, or None if it doesn't exist."""
    path = resolve_source_path(source_dir, relative_path)
    if not await asyncio.to_thread(path.is_file):
        return None
    return await asyncio.to_thread(path.read_bytes)


def require_matching_hash(relative_path: str, content: bytes, expected_sha256: str) -> None:
    actual_sha256 = compute_sha256(content)
    if actual_sha256 != expected_sha256:
        raise SourceHashMismatch(
            f"{relative_path}: SHA-256 {actual_sha256} does not match the catalogue's "
            f"{expected_sha256}"
        )


async def verify_document(source_dir: Path, document: CatalogDocument) -> VerifiedSource:
    content = await read_source_file(source_dir, document.path)
    if content is None:
        raise SourceFileMissing(f"{document.path}: file not found in the source folder")
    require_matching_hash(document.path, content, document.sha256)
    try:
        media_type = detect_media_type(content)
    except UnsupportedFormat as error:
        raise UnsupportedFormat(f"{document.path}: {error.detail}") from error
    if media_type != document.media_type:
        raise UnsupportedFormat(
            f"{document.path}: sniffed as {media_type}, catalogued as {document.media_type}"
        )
    return VerifiedSource(document=document, content=content, media_type=media_type)


async def verify_duplicate(source_dir: Path, document: CatalogDocument, path: str) -> None:
    """A listed duplicate is skipped (precedence rule 1), but only if it really is a copy."""
    content = await read_source_file(source_dir, path)
    if content is None:
        logger.info("duplicate_absent", catalog_id=document.id, path=path)
        return
    require_matching_hash(path, content, document.sha256)


async def verify_corpus(
    catalog: Catalog, source_dir: Path, report: IngestReport
) -> list[VerifiedSource]:
    """Read and check every catalogued file. The corpus is about 25 MB, so it is held in memory
    between verifying and storing, rather than read twice (which would allow a file to change
    in between)."""
    verified_sources = []
    for document in catalog.documents:
        verified_sources.append(await verify_document(source_dir, document))
        for duplicate_path in document.duplicates:
            await verify_duplicate(source_dir, document, duplicate_path)
            report.skipped_duplicates.append(duplicate_path)
    return verified_sources


async def seed_reference_data(session: AsyncSession, catalog: Catalog) -> None:
    for entity in catalog.entities:
        await upsert_entity(session, entity.id, entity.legal_name, entity.registered_number)
    for period in catalog.periods:
        await upsert_period(session, period.id, period.start, period.end)
    # The models declare no relationships, so flush parents before documents reference them.
    await session.flush()


def build_document_row(source: VerifiedSource, storage_key: str) -> Document:
    document = source.document
    return Document(
        catalog_id=document.id,
        sha256=document.sha256,
        media_type=source.media_type,
        pages=document.pages,
        text_layer=document.text_layer,
        doc_type=document.doc_type,
        entity_id=document.entity,
        basis=document.basis,
        period_id=document.period,
        unit=document.unit,
        audited=document.audited,
        status=document.status,
        financial_data=document.financial_data,
        storage_key=storage_key,
    )


async def store_original(store: DocumentStore, source: VerifiedSource) -> bool:
    """Store the file under its content key unless it is already there. Returns whether stored."""
    storage_key = build_storage_key(source.document.sha256)
    if await store.contains(storage_key):
        return False
    await store.put(storage_key, source.content)
    return True


async def register_document(
    session: AsyncSession, store: DocumentStore, source: VerifiedSource, report: IngestReport
) -> None:
    if await store_original(store, source):
        report.files_stored += 1
    storage_key = build_storage_key(source.document.sha256)
    outcome = await upsert_catalogued_document(session, build_document_row(source, storage_key))
    report.record(source.document.id, outcome)
    logger.info("document_ingested", catalog_id=source.document.id, outcome=outcome.value)


async def ingest_catalog(
    session: AsyncSession, store: DocumentStore, catalog: Catalog, source_dir: Path
) -> IngestReport:
    """Register every catalogued document, idempotently.

    Verifies every file first (SHA-256, then format from the bytes), so nothing is stored or
    registered if any file fails. Listed duplicates are checked and skipped. Entities, periods
    and documents are written in one transaction.

    Raises:
        SourceFileMissing: a catalogued file is not in `source_dir`.
        SourceHashMismatch: a file's bytes differ from the catalogue; the message names it.
        UnsupportedFormat: a file is not a PDF.
    """
    report = IngestReport()
    verified_sources = await verify_corpus(catalog, source_dir, report)
    async with session.begin():
        await seed_reference_data(session, catalog)
        for source in verified_sources:
            await register_document(session, store, source, report)
    return report
