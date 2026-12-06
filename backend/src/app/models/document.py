"""Source documents and their page text."""

import uuid
from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Text,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, sql_in_list
from app.models.enums import Basis, DocumentStatus, FinancialData, TextSource, enum_values


class Document(Base):
    """One source file, registered by `ingest` with its catalogue metadata."""

    __tablename__ = "documents"
    __table_args__ = (
        CheckConstraint(f"basis IN {sql_in_list(enum_values(Basis))}", name="basis"),
        CheckConstraint(f"status IN {sql_in_list(enum_values(DocumentStatus))}", name="status"),
        CheckConstraint(
            f"financial_data IN {sql_in_list(enum_values(FinancialData))}", name="financial_data"
        ),
        CheckConstraint("pages > 0", name="pages_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Null for an uploaded document that isn't in the catalogue (spec 005).
    catalog_id: Mapped[str | None] = mapped_column(Text, unique=True)
    sha256: Mapped[str] = mapped_column(Text, unique=True)
    media_type: Mapped[str] = mapped_column(Text)
    pages: Mapped[int] = mapped_column(Integer)
    text_layer: Mapped[bool] = mapped_column(Boolean)
    doc_type: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[str] = mapped_column(ForeignKey("entities.id"), index=True)
    # Basis, period, unit and audit status are null for documents with no financial data.
    basis: Mapped[str | None] = mapped_column(Text)
    period_id: Mapped[str | None] = mapped_column(ForeignKey("periods.id"), index=True)
    unit: Mapped[str | None] = mapped_column(Text)
    audited: Mapped[bool | None] = mapped_column(Boolean)
    status: Mapped[str] = mapped_column(Text)
    financial_data: Mapped[str] = mapped_column(Text)
    storage_key: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DocumentPage(Base):
    """The text of one page, from the PDF's text layer or from Claude vision OCR (AC-3)."""

    __tablename__ = "document_pages"
    __table_args__ = (
        CheckConstraint(
            f"text_source IN {sql_in_list(enum_values(TextSource))}", name="text_source"
        ),
        CheckConstraint("page_no > 0", name="page_no_positive"),
    )

    document_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True
    )
    page_no: Mapped[int] = mapped_column(Integer, primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    text_source: Mapped[str] = mapped_column(Text)
    # The OCR fields are set only for `vision_ocr` pages.
    ocr_run_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("extraction_runs.id"), index=True
    )
    ocr_model: Mapped[str | None] = mapped_column(Text)
    ocr_prompt_version: Mapped[str | None] = mapped_column(Text)
