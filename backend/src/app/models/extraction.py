"""Extraction runs and what they produce: facts with provenance, and validation findings."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal, get_args

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, EnumText, sql_in_list
from app.models.enums import (
    UNMAPPED_LINE_ITEM,
    Basis,
    FactUnit,
    FindingSeverity,
    FindingStatus,
    RunStatus,
    RunTrigger,
    enum_values,
)

# Whole euro to four decimal places covers every printed amount and percentage exactly.
FACT_VALUE_TYPE = Numeric(20, 4)
COST_USD_TYPE = Numeric(12, 6)
CONFIDENCE_TYPE = Numeric(5, 4)

JsonObject = dict[str, object]

# A fact is for the group or the company alone, never `mixed`: a mixed document's statements
# each carry their own basis. The preferred-fact index keys on this, so it must be exact.
type FactBasis = Literal[Basis.CONSOLIDATED, Basis.COMPANY]
FACT_BASES: tuple[str, ...] = tuple(basis.value for basis in get_args(FactBasis.__value__))


class ExtractionRun(Base):
    """One extraction of one document, with what's needed to reproduce it (ADR-0005)."""

    __tablename__ = "extraction_runs"
    __table_args__ = (
        CheckConstraint(f"status IN {sql_in_list(enum_values(RunStatus))}", name="status"),
        CheckConstraint(f"trigger IN {sql_in_list(enum_values(RunTrigger))}", name="trigger"),
        CheckConstraint("input_tokens >= 0 AND output_tokens >= 0", name="tokens_non_negative"),
        # The target of the facts' and findings' composite keys: a row's run must be a run of
        # the same document.
        UniqueConstraint("id", "document_id", name="uq_extraction_runs_id_document_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id"), index=True)
    status: Mapped[RunStatus] = mapped_column(EnumText(RunStatus), index=True)
    trigger: Mapped[RunTrigger] = mapped_column(EnumText(RunTrigger))
    # `<hostname>:<pid>` of the process running it: the load fence checks it (ADR-0005).
    owner: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    input_sha256: Mapped[str] = mapped_column(Text)
    prompt_versions: Mapped[JsonObject] = mapped_column(JSONB, server_default=text("'{}'"))
    schema_version: Mapped[str | None] = mapped_column(Text)
    models_used: Mapped[JsonObject] = mapped_column(JSONB, server_default=text("'{}'"))
    input_tokens: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    output_tokens: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    cost_usd: Mapped[Decimal] = mapped_column(COST_USD_TYPE, server_default=text("0"))
    # A message only, never document text (ADR-0005).
    error: Mapped[str | None] = mapped_column(Text)


class Fact(Base):
    """One extracted figure, with its provenance (CLAUDE.md §2.1, spec 004 AC-5 to AC-7)."""

    __tablename__ = "facts"
    __table_args__ = (
        CheckConstraint(f"line_item <> '{UNMAPPED_LINE_ITEM}'", name="line_item_not_other"),
        CheckConstraint(f"unit IN {sql_in_list(enum_values(FactUnit))}", name="unit"),
        CheckConstraint(f"basis IN {sql_in_list(FACT_BASES)}", name="basis"),
        CheckConstraint("confidence >= 0 AND confidence <= 1", name="confidence_range"),
        CheckConstraint("page_no > 0", name="page_no_positive"),
        # Exactly one preferred fact per key (AC-9); the others stay for cross-checks.
        Index(
            "uq_facts_preferred_key",
            "line_item",
            "period_id",
            "entity_id",
            "basis",
            unique=True,
            postgresql_where=text("is_preferred"),
        ),
        # Provenance (CLAUDE.md §2.1): the cited page exists in the same document, and the run
        # that produced the fact extracted that document.
        ForeignKeyConstraint(
            ["document_id", "page_no"],
            ["document_pages.document_id", "document_pages.page_no"],
            name="fk_facts_document_page_document_pages",
        ),
        ForeignKeyConstraint(
            ["run_id", "document_id"],
            ["extraction_runs.id", "extraction_runs.document_id"],
            name="fk_facts_run_document_extraction_runs",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id"), index=True)
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    line_item: Mapped[str] = mapped_column(Text)
    label_as_printed: Mapped[str] = mapped_column(Text)
    period_as_printed: Mapped[str] = mapped_column(Text)
    period_id: Mapped[str] = mapped_column(ForeignKey("periods.id"))
    entity_id: Mapped[str] = mapped_column(ForeignKey("entities.id"))
    basis: Mapped[FactBasis] = mapped_column(EnumText(Basis))
    value: Mapped[Decimal] = mapped_column(FACT_VALUE_TYPE)
    unit: Mapped[FactUnit] = mapped_column(EnumText(FactUnit))
    value_as_printed: Mapped[str] = mapped_column(Text)
    unit_as_printed: Mapped[str] = mapped_column(Text)
    page_no: Mapped[int] = mapped_column(Integer)
    # False where the row structure was lost and the column check couldn't run (AC-7, check 6).
    column_checked: Mapped[bool] = mapped_column(Boolean)
    snippet: Mapped[str] = mapped_column(Text)
    confidence: Mapped[Decimal] = mapped_column(CONFIDENCE_TYPE)
    model_id: Mapped[str] = mapped_column(Text)
    is_preferred: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))


class Finding(Base):
    """The outcome of one check: passed, failed or not run (CLAUDE.md §2.3, AC-7 to AC-9)."""

    __tablename__ = "findings"
    __table_args__ = (
        CheckConstraint(f"status IN {sql_in_list(enum_values(FindingStatus))}", name="status"),
        CheckConstraint(
            f"severity IN {sql_in_list(enum_values(FindingSeverity))}", name="severity"
        ),
        ForeignKeyConstraint(
            ["run_id", "document_id"],
            ["extraction_runs.id", "extraction_runs.document_id"],
            name="fk_findings_run_document_extraction_runs",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    run_id: Mapped[uuid.UUID] = mapped_column(Uuid, index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id"), index=True)
    check_code: Mapped[str] = mapped_column(Text)
    severity: Mapped[FindingSeverity] = mapped_column(EnumText(FindingSeverity))
    status: Mapped[FindingStatus] = mapped_column(EnumText(FindingStatus))
    period_id: Mapped[str | None] = mapped_column(ForeignKey("periods.id"))
    message: Mapped[str] = mapped_column(Text)
    # Fact IDs and expected and actual values, all as strings, so no amount passes through float.
    details: Mapped[JsonObject] = mapped_column(JSONB, server_default=text("'{}'"))
