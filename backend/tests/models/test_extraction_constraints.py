"""The database itself enforces the spec 004 Design §2 rules, whatever code writes to it."""

import hashlib
from collections.abc import AsyncIterator
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.pool import NullPool

from app.models import Document, DocumentPage, Entity, ExtractionRun, Fact, Finding, Period
from app.models.enums import (
    UNMAPPED_LINE_ITEM,
    Basis,
    DocumentStatus,
    FactUnit,
    FinancialData,
    FindingSeverity,
    FindingStatus,
    RunStatus,
    RunTrigger,
    TextSource,
)

pytestmark = pytest.mark.integration

ENTITY_ID = "senus-plc"
PERIOD_ID = "FY2025"


@pytest.fixture
async def session(migrated_database_url: str) -> AsyncIterator[AsyncSession]:
    """A session inside one outer transaction that is rolled back, so tests leave no rows."""
    engine = create_async_engine(migrated_database_url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            transaction = await connection.begin()
            # Flushes inside the test become savepoints, so an expected IntegrityError
            # rolls back only that flush.
            async with AsyncSession(
                bind=connection, join_transaction_mode="create_savepoint"
            ) as session:
                yield session
            await transaction.rollback()
    finally:
        await engine.dispose()


async def add_document_with_run(session: AsyncSession, catalog_id: str) -> ExtractionRun:
    """A document with one text-layer page and one run. The models declare no relationships,
    so each parent is flushed before its children."""
    document = Document(
        catalog_id=catalog_id,
        sha256=hashlib.sha256(catalog_id.encode()).hexdigest(),
        media_type="application/pdf",
        pages=3,
        text_layer=True,
        doc_type="annual_report",
        entity_id=ENTITY_ID,
        basis=Basis.CONSOLIDATED,
        period_id=PERIOD_ID,
        unit="EUR",
        audited=True,
        status=DocumentStatus.FINAL,
        financial_data=FinancialData.PRIMARY,
        storage_key="documents/test.pdf",
    )
    session.add(document)
    await session.flush()
    session.add(
        DocumentPage(
            document_id=document.id,
            page_no=1,
            text="Turnover 836,991",
            text_source=TextSource.TEXT_LAYER,
        )
    )
    extraction_run = ExtractionRun(
        document_id=document.id,
        status=RunStatus.RUNNING,
        trigger=RunTrigger.CLI,
        input_sha256=document.sha256,
    )
    session.add(extraction_run)
    await session.flush()
    return extraction_run


@pytest.fixture
async def run(session: AsyncSession) -> ExtractionRun:
    session.add(Entity(id=ENTITY_ID, legal_name="Senus PLC", registered_number="605800"))
    session.add(Period(id=PERIOD_ID, start_date=date(2024, 7, 1), end_date=date(2025, 6, 30)))
    await session.flush()
    return await add_document_with_run(session, "test-document")


@pytest.fixture
async def other_run(session: AsyncSession, run: ExtractionRun) -> ExtractionRun:
    """A run of a second document, to prove rows can't mix one document with another's run."""
    return await add_document_with_run(session, "other-document")


def build_fact(run: ExtractionRun, *, line_item: str = "turnover", is_preferred: bool) -> Fact:
    return Fact(
        document_id=run.document_id,
        run_id=run.id,
        line_item=line_item,
        label_as_printed="Turnover",
        period_as_printed="30 June 2025",
        period_id=PERIOD_ID,
        entity_id=ENTITY_ID,
        basis=Basis.CONSOLIDATED,
        value=Decimal("836991"),
        unit=FactUnit.EUR,
        value_as_printed="836,991",
        unit_as_printed="€",
        page_no=1,
        column_checked=True,
        snippet="Turnover 836,991",
        confidence=Decimal("0.95"),
        model_id="fake-model",
        is_preferred=is_preferred,
    )


async def test_fact_value_round_trips_as_exact_decimal(
    session: AsyncSession, run: ExtractionRun
) -> None:
    fact = build_fact(run, is_preferred=True)
    fact.value = Decimal("-124837.5")
    session.add(fact)
    await session.flush()

    # A column select reads the stored value from Postgres, not the identity map.
    stored_value = await session.scalar(select(Fact.value).where(Fact.id == fact.id))

    assert stored_value == Decimal("-124837.5000")
    assert isinstance(stored_value, Decimal)


async def test_fact_rejects_other_line_item(session: AsyncSession, run: ExtractionRun) -> None:
    session.add(build_fact(run, line_item=UNMAPPED_LINE_ITEM, is_preferred=False))

    with pytest.raises(IntegrityError, match="ck_facts_line_item_not_other"):
        await session.flush()


async def test_fact_rejects_unknown_unit(session: AsyncSession, run: ExtractionRun) -> None:
    fact = build_fact(run, is_preferred=False)
    fact.unit = "GBP"  # type: ignore[assignment]  # the CHECK must reject what mypy would
    session.add(fact)

    with pytest.raises(IntegrityError, match="ck_facts_unit"):
        await session.flush()


async def test_only_one_preferred_fact_per_key(session: AsyncSession, run: ExtractionRun) -> None:
    session.add(build_fact(run, is_preferred=True))
    await session.flush()
    session.add(build_fact(run, is_preferred=True))

    with pytest.raises(IntegrityError, match="uq_facts_preferred_key"):
        await session.flush()


async def test_non_preferred_facts_may_share_a_key(
    session: AsyncSession, run: ExtractionRun
) -> None:
    session.add_all(
        [
            build_fact(run, is_preferred=True),
            build_fact(run, is_preferred=False),
            build_fact(run, is_preferred=False),
        ]
    )

    await session.flush()


async def test_run_rejects_unknown_status(session: AsyncSession, run: ExtractionRun) -> None:
    run.status = "paused"  # type: ignore[assignment]  # the CHECK must reject what mypy would

    with pytest.raises(IntegrityError, match="ck_extraction_runs_status"):
        await session.flush()


async def test_finding_rejects_unknown_severity(session: AsyncSession, run: ExtractionRun) -> None:
    session.add(
        Finding(
            run_id=run.id,
            document_id=run.document_id,
            check_code="balance_sheet_balances",
            severity="fatal",
            status=FindingStatus.FAILED,
            message="test",
        )
    )

    with pytest.raises(IntegrityError, match="ck_findings_severity"):
        await session.flush()


async def test_finding_accepts_known_values_and_string_details(
    session: AsyncSession, run: ExtractionRun
) -> None:
    finding = Finding(
        run_id=run.id,
        document_id=run.document_id,
        check_code="balance_sheet_balances",
        severity=FindingSeverity.ERROR,
        status=FindingStatus.FAILED,
        period_id=PERIOD_ID,
        message="Net assets do not equal equity",
        details={"expected": "-15575", "actual": "-15574", "fact_ids": []},
    )
    session.add(finding)

    await session.flush()

    assert finding.id is not None


async def test_fact_rejects_mixed_basis(session: AsyncSession, run: ExtractionRun) -> None:
    fact = build_fact(run, is_preferred=False)
    fact.basis = Basis.MIXED  # type: ignore[assignment]  # the CHECK must reject what mypy would
    session.add(fact)

    with pytest.raises(IntegrityError, match="ck_facts_basis"):
        await session.flush()


async def test_fact_rejects_page_missing_from_its_document(
    session: AsyncSession, run: ExtractionRun
) -> None:
    fact = build_fact(run, is_preferred=False)
    fact.page_no = 2
    session.add(fact)

    with pytest.raises(IntegrityError, match="fk_facts_document_page_document_pages"):
        await session.flush()


async def test_fact_rejects_run_of_another_document(
    session: AsyncSession, run: ExtractionRun, other_run: ExtractionRun
) -> None:
    fact = build_fact(run, is_preferred=False)
    fact.run_id = other_run.id
    session.add(fact)

    with pytest.raises(IntegrityError, match="fk_facts_run_document_extraction_runs"):
        await session.flush()


async def test_finding_rejects_run_of_another_document(
    session: AsyncSession, run: ExtractionRun, other_run: ExtractionRun
) -> None:
    session.add(
        Finding(
            run_id=other_run.id,
            document_id=run.document_id,
            check_code="balance_sheet_balances",
            severity=FindingSeverity.ERROR,
            status=FindingStatus.FAILED,
            message="test",
        )
    )

    with pytest.raises(IntegrityError, match="fk_findings_run_document_extraction_runs"):
        await session.flush()


def build_ocr_page(run: ExtractionRun) -> DocumentPage:
    return DocumentPage(
        document_id=run.document_id,
        page_no=2,
        text="Turnover 836,991",
        text_source=TextSource.VISION_OCR,
        ocr_run_id=run.id,
        ocr_model="fake-model",
        ocr_prompt_version="ocr-v1",
    )


async def test_ocr_page_accepts_its_run_model_and_prompt_version(
    session: AsyncSession, run: ExtractionRun
) -> None:
    session.add(build_ocr_page(run))

    await session.flush()


@pytest.mark.parametrize("ocr_field", ["ocr_run_id", "ocr_model", "ocr_prompt_version"])
async def test_ocr_page_rejects_missing_provenance(
    session: AsyncSession, run: ExtractionRun, ocr_field: str
) -> None:
    page = build_ocr_page(run)
    setattr(page, ocr_field, None)
    session.add(page)

    with pytest.raises(IntegrityError, match="ck_document_pages_ocr_provenance"):
        await session.flush()


@pytest.mark.parametrize("ocr_field", ["ocr_run_id", "ocr_model", "ocr_prompt_version"])
async def test_text_layer_page_rejects_ocr_fields(
    session: AsyncSession, run: ExtractionRun, ocr_field: str
) -> None:
    ocr_page = build_ocr_page(run)
    page = DocumentPage(
        document_id=run.document_id,
        page_no=2,
        text="Turnover 836,991",
        text_source=TextSource.TEXT_LAYER,
    )
    setattr(page, ocr_field, getattr(ocr_page, ocr_field))
    session.add(page)

    with pytest.raises(IntegrityError, match="ck_document_pages_ocr_provenance"):
        await session.flush()


async def test_ocr_page_rejects_run_of_another_document(
    session: AsyncSession, run: ExtractionRun, other_run: ExtractionRun
) -> None:
    page = build_ocr_page(run)
    page.ocr_run_id = other_run.id
    session.add(page)

    with pytest.raises(IntegrityError, match="fk_document_pages_ocr_run_document_extraction_runs"):
        await session.flush()


async def test_closed_value_columns_read_back_as_enum_members(
    session: AsyncSession, run: ExtractionRun
) -> None:
    session.add(build_fact(run, is_preferred=True))
    await session.flush()

    # Column selects read from Postgres, not the identity map.
    stored_run_status = await session.scalar(
        select(ExtractionRun.status).where(ExtractionRun.id == run.id)
    )
    stored_unit = await session.scalar(select(Fact.unit).where(Fact.run_id == run.id))
    stored_text_source = await session.scalar(
        select(DocumentPage.text_source).where(DocumentPage.document_id == run.document_id)
    )

    assert stored_run_status is RunStatus.RUNNING
    assert stored_unit is FactUnit.EUR
    assert stored_text_source is TextSource.TEXT_LAYER
