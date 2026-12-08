"""Extraction data model v1: entities, periods, documents, pages, runs, facts, findings.

Spec 004 Design §2. Entities and periods are seeded from data-catalog.yaml by `ingest`, not here.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-06
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "entities",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("legal_name", sa.Text(), nullable=False),
        sa.Column("registered_number", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_entities")),
    )
    op.create_table(
        "periods",
        sa.Column("id", sa.Text(), nullable=False),
        sa.Column("start_date", sa.Date(), nullable=False),
        sa.Column("end_date", sa.Date(), nullable=False),
        sa.CheckConstraint("start_date < end_date", name=op.f("ck_periods_start_before_end")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_periods")),
    )
    op.create_table(
        "documents",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("catalog_id", sa.Text(), nullable=True),
        sa.Column("sha256", sa.Text(), nullable=False),
        sa.Column("media_type", sa.Text(), nullable=False),
        sa.Column("pages", sa.Integer(), nullable=False),
        sa.Column("text_layer", sa.Boolean(), nullable=False),
        sa.Column("doc_type", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.Text(), nullable=False),
        sa.Column("basis", sa.Text(), nullable=True),
        sa.Column("period_id", sa.Text(), nullable=True),
        sa.Column("unit", sa.Text(), nullable=True),
        sa.Column("audited", sa.Boolean(), nullable=True),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("financial_data", sa.Text(), nullable=False),
        sa.Column("storage_key", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "basis IN ('consolidated', 'company', 'mixed')", name=op.f("ck_documents_basis")
        ),
        sa.CheckConstraint(
            "financial_data IN ('primary', 'summary', 'none')",
            name=op.f("ck_documents_financial_data"),
        ),
        sa.CheckConstraint("status IN ('final', 'superseded')", name=op.f("ck_documents_status")),
        sa.CheckConstraint("pages > 0", name=op.f("ck_documents_pages_positive")),
        sa.ForeignKeyConstraint(
            ["entity_id"], ["entities.id"], name=op.f("fk_documents_entity_id_entities")
        ),
        sa.ForeignKeyConstraint(
            ["period_id"], ["periods.id"], name=op.f("fk_documents_period_id_periods")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_documents")),
        sa.UniqueConstraint("catalog_id", name=op.f("uq_documents_catalog_id")),
        sa.UniqueConstraint("sha256", name=op.f("uq_documents_sha256")),
    )
    op.create_index(op.f("ix_documents_entity_id"), "documents", ["entity_id"], unique=False)
    op.create_index(op.f("ix_documents_period_id"), "documents", ["period_id"], unique=False)
    op.create_table(
        "extraction_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("trigger", sa.Text(), nullable=False),
        sa.Column("owner", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("input_sha256", sa.Text(), nullable=False),
        sa.Column(
            "prompt_versions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        sa.Column("schema_version", sa.Text(), nullable=True),
        sa.Column(
            "models_used",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        sa.Column("input_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("output_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column(
            "cost_usd",
            sa.Numeric(precision=12, scale=6),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column("error", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "status IN ('queued', 'running', 'succeeded', 'failed', 'interrupted')",
            name=op.f("ck_extraction_runs_status"),
        ),
        sa.CheckConstraint("trigger IN ('cli', 'upload')", name=op.f("ck_extraction_runs_trigger")),
        sa.CheckConstraint(
            "input_tokens >= 0 AND output_tokens >= 0",
            name=op.f("ck_extraction_runs_tokens_non_negative"),
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"], name=op.f("fk_extraction_runs_document_id_documents")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_extraction_runs")),
        sa.UniqueConstraint("id", "document_id", name="uq_extraction_runs_id_document_id"),
    )
    op.create_index(
        op.f("ix_extraction_runs_document_id"), "extraction_runs", ["document_id"], unique=False
    )
    op.create_index(op.f("ix_extraction_runs_status"), "extraction_runs", ["status"], unique=False)
    op.create_table(
        "document_pages",
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("text_source", sa.Text(), nullable=False),
        sa.Column("ocr_run_id", sa.Uuid(), nullable=True),
        sa.Column("ocr_model", sa.Text(), nullable=True),
        sa.Column("ocr_prompt_version", sa.Text(), nullable=True),
        sa.CheckConstraint(
            "text_source IN ('text_layer', 'vision_ocr')",
            name=op.f("ck_document_pages_text_source"),
        ),
        sa.CheckConstraint("page_no > 0", name=op.f("ck_document_pages_page_no_positive")),
        sa.CheckConstraint(
            "(text_source = 'vision_ocr' AND ocr_run_id IS NOT NULL AND ocr_model IS NOT NULL"
            " AND ocr_prompt_version IS NOT NULL) OR (text_source = 'text_layer'"
            " AND ocr_run_id IS NULL AND ocr_model IS NULL AND ocr_prompt_version IS NULL)",
            name=op.f("ck_document_pages_ocr_provenance"),
        ),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["documents.id"],
            name=op.f("fk_document_pages_document_id_documents"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["ocr_run_id", "document_id"],
            ["extraction_runs.id", "extraction_runs.document_id"],
            name="fk_document_pages_ocr_run_document_extraction_runs",
        ),
        sa.PrimaryKeyConstraint("document_id", "page_no", name=op.f("pk_document_pages")),
    )
    op.create_index(
        op.f("ix_document_pages_ocr_run_id"), "document_pages", ["ocr_run_id"], unique=False
    )
    op.create_table(
        "findings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("check_code", sa.Text(), nullable=False),
        sa.Column("severity", sa.Text(), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("period_id", sa.Text(), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column(
            "details",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "severity IN ('error', 'warning', 'info')", name=op.f("ck_findings_severity")
        ),
        sa.CheckConstraint(
            "status IN ('passed', 'failed', 'not_run')", name=op.f("ck_findings_status")
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"], name=op.f("fk_findings_document_id_documents")
        ),
        sa.ForeignKeyConstraint(
            ["period_id"], ["periods.id"], name=op.f("fk_findings_period_id_periods")
        ),
        sa.ForeignKeyConstraint(
            ["run_id", "document_id"],
            ["extraction_runs.id", "extraction_runs.document_id"],
            name="fk_findings_run_document_extraction_runs",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_findings")),
    )
    op.create_index(op.f("ix_findings_document_id"), "findings", ["document_id"], unique=False)
    op.create_index(op.f("ix_findings_run_id"), "findings", ["run_id"], unique=False)
    op.create_table(
        "facts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("line_item", sa.Text(), nullable=False),
        sa.Column("label_as_printed", sa.Text(), nullable=False),
        sa.Column("period_as_printed", sa.Text(), nullable=False),
        sa.Column("period_id", sa.Text(), nullable=False),
        sa.Column("entity_id", sa.Text(), nullable=False),
        sa.Column("basis", sa.Text(), nullable=False),
        sa.Column("value", sa.Numeric(precision=20, scale=4), nullable=False),
        sa.Column("unit", sa.Text(), nullable=False),
        sa.Column("value_as_printed", sa.Text(), nullable=False),
        sa.Column("unit_as_printed", sa.Text(), nullable=False),
        sa.Column("page_no", sa.Integer(), nullable=False),
        sa.Column("column_checked", sa.Boolean(), nullable=False),
        sa.Column("snippet", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Numeric(precision=5, scale=4), nullable=False),
        sa.Column("model_id", sa.Text(), nullable=False),
        sa.Column("is_preferred", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.CheckConstraint("basis IN ('consolidated', 'company')", name=op.f("ck_facts_basis")),
        sa.CheckConstraint("line_item <> 'other'", name=op.f("ck_facts_line_item_not_other")),
        sa.CheckConstraint("unit IN ('EUR', 'count', 'percent')", name=op.f("ck_facts_unit")),
        sa.CheckConstraint(
            "confidence >= 0 AND confidence <= 1", name=op.f("ck_facts_confidence_range")
        ),
        sa.CheckConstraint("page_no > 0", name=op.f("ck_facts_page_no_positive")),
        sa.ForeignKeyConstraint(
            ["document_id", "page_no"],
            ["document_pages.document_id", "document_pages.page_no"],
            name="fk_facts_document_page_document_pages",
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], ["documents.id"], name=op.f("fk_facts_document_id_documents")
        ),
        sa.ForeignKeyConstraint(
            ["entity_id"], ["entities.id"], name=op.f("fk_facts_entity_id_entities")
        ),
        sa.ForeignKeyConstraint(
            ["period_id"], ["periods.id"], name=op.f("fk_facts_period_id_periods")
        ),
        sa.ForeignKeyConstraint(
            ["run_id", "document_id"],
            ["extraction_runs.id", "extraction_runs.document_id"],
            name="fk_facts_run_document_extraction_runs",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_facts")),
    )
    op.create_index(op.f("ix_facts_document_id"), "facts", ["document_id"], unique=False)
    op.create_index(op.f("ix_facts_run_id"), "facts", ["run_id"], unique=False)
    op.create_index(
        "uq_facts_preferred_key",
        "facts",
        ["line_item", "period_id", "entity_id", "basis"],
        unique=True,
        postgresql_where=sa.text("is_preferred"),
    )


def downgrade() -> None:
    op.drop_index(
        "uq_facts_preferred_key", table_name="facts", postgresql_where=sa.text("is_preferred")
    )
    op.drop_index(op.f("ix_facts_run_id"), table_name="facts")
    op.drop_index(op.f("ix_facts_document_id"), table_name="facts")
    op.drop_table("facts")
    op.drop_index(op.f("ix_findings_run_id"), table_name="findings")
    op.drop_index(op.f("ix_findings_document_id"), table_name="findings")
    op.drop_table("findings")
    op.drop_index(op.f("ix_document_pages_ocr_run_id"), table_name="document_pages")
    op.drop_table("document_pages")
    op.drop_index(op.f("ix_extraction_runs_status"), table_name="extraction_runs")
    op.drop_index(op.f("ix_extraction_runs_document_id"), table_name="extraction_runs")
    op.drop_table("extraction_runs")
    op.drop_index(op.f("ix_documents_period_id"), table_name="documents")
    op.drop_index(op.f("ix_documents_entity_id"), table_name="documents")
    op.drop_table("documents")
    op.drop_table("periods")
    op.drop_table("entities")
