"""Database access for source documents."""

from enum import StrEnum

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Document

# The columns ingest owns: everything the catalogue decides about a document.
CATALOG_COLUMNS = (
    "sha256",
    "media_type",
    "pages",
    "text_layer",
    "doc_type",
    "entity_id",
    "basis",
    "period_id",
    "unit",
    "audited",
    "status",
    "financial_data",
    "storage_key",
)


class UpsertOutcome(StrEnum):
    REGISTERED = "registered"
    UPDATED = "updated"
    UNCHANGED = "unchanged"


async def fetch_document_by_catalog_id(session: AsyncSession, catalog_id: str) -> Document | None:
    return await session.scalar(select(Document).where(Document.catalog_id == catalog_id))


async def upsert_catalogued_document(session: AsyncSession, candidate: Document) -> UpsertOutcome:
    """Register `candidate`, or bring the stored row in line with it, keyed by `catalog_id`.

    An unchanged document is left untouched, so re-running ingest writes nothing.
    """
    if candidate.catalog_id is None:
        raise ValueError("a catalogued document needs a catalog_id")
    existing = await fetch_document_by_catalog_id(session, candidate.catalog_id)
    if existing is None:
        session.add(candidate)
        await session.flush()
        return UpsertOutcome.REGISTERED
    changed_columns = [
        column
        for column in CATALOG_COLUMNS
        if getattr(existing, column) != getattr(candidate, column)
    ]
    if not changed_columns:
        return UpsertOutcome.UNCHANGED
    for column in changed_columns:
        setattr(existing, column, getattr(candidate, column))
    await session.flush()
    return UpsertOutcome.UPDATED
