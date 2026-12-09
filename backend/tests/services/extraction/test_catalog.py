"""The catalogue loader: the committed data-catalog.yaml parses, and bad catalogues fail loudly."""

from pathlib import Path

import pytest
from source_corpus import render_catalog_yaml

from app.core.exceptions import CatalogInvalid
from app.models.enums import Basis, DocumentStatus, FinancialData
from app.services.extraction.catalog import load_catalog, parse_catalog

REPO_CATALOG_PATH = Path(__file__).resolve().parents[4] / "data-catalog.yaml"


def test_repo_catalog_loads_the_whole_corpus() -> None:
    catalog = load_catalog(REPO_CATALOG_PATH)

    assert len(catalog.documents) == 18
    assert sum(document.pages for document in catalog.documents) == 253
    assert [period.id for period in catalog.periods] == [
        "FY2024",
        "H1 FY2025",
        "FY2025",
        "H1 FY2026",
        "FY2026",
    ]
    assert {entity.id for entity in catalog.entities} == {
        "senus-plc",
        "adf-farm-solutions-uk",
        "loamin",
    }
    assert [rule.rule for rule in catalog.precedence] == [1, 2, 3, 4]


def test_repo_catalog_lists_the_h1_duplicate_and_the_superseded_notice() -> None:
    catalog = load_catalog(REPO_CATALOG_PATH)
    documents = {document.id: document for document in catalog.documents}

    assert documents["h1-fy2026-results-pr"].duplicates == (
        "Results/Senus_HalfYearResultsDec2025_PR_V19032026-FINAL-clean.pdf",
    )
    superseded = documents["fy2026-results-notification-pr-2026-09-10"]
    assert superseded.status is DocumentStatus.SUPERSEDED
    assert superseded.superseded_by == "fy2026-results-notification-pr-2026-09-25"


def test_repo_catalog_keeps_statement_basis_for_mixed_documents() -> None:
    catalog = load_catalog(REPO_CATALOG_PATH)
    annual_report = next(d for d in catalog.documents if d.id == "fy2026-annual-report")

    assert annual_report.basis is Basis.MIXED
    assert annual_report.financial_data is FinancialData.PRIMARY
    assert annual_report.text_layer is False
    company_pages = [s.page for s in annual_report.statements if s.basis is Basis.COMPANY]
    assert company_pages == [14, 16]


def test_parse_catalog_rejects_unknown_document_field() -> None:
    catalog_yaml = render_catalog_yaml().replace("    pages: 1\n", "    pages: 1\n    pgaes: 1\n")

    with pytest.raises(CatalogInvalid, match="pgaes"):
        parse_catalog(catalog_yaml)


def test_parse_catalog_rejects_unknown_entity_field() -> None:
    catalog_yaml = render_catalog_yaml().replace(
        "    legal_name: Loamin Ltd\n", "    legal_name: Loamin Ltd\n    registred_number: SC1\n"
    )

    with pytest.raises(CatalogInvalid, match="registred_number"):
        parse_catalog(catalog_yaml)


def test_parse_catalog_rejects_unknown_former_name_field() -> None:
    catalog_yaml = render_catalog_yaml().replace(
        "        until: 2025-12-10\n", "        untill: 2025-12-10\n"
    )

    with pytest.raises(CatalogInvalid, match="untill"):
        parse_catalog(catalog_yaml)


def test_parse_catalog_rejects_duplicate_mapping_key() -> None:
    # Plain YAML would keep the second hash and pass validation.
    catalog_yaml = render_catalog_yaml().replace(
        "    sha256: ", f"    sha256: {'0' * 64}\n    sha256: ", 1
    )

    with pytest.raises(CatalogInvalid, match="duplicate key 'sha256'"):
        parse_catalog(catalog_yaml)


def test_parse_catalog_rejects_unknown_entity_reference() -> None:
    catalog_yaml = render_catalog_yaml().replace("entity: senus-plc", "entity: senus-ltd", 1)

    with pytest.raises(CatalogInvalid, match="unknown entity senus-ltd"):
        parse_catalog(catalog_yaml)


def test_parse_catalog_rejects_malformed_sha256() -> None:
    catalog_yaml = render_catalog_yaml().replace("sha256: ", "sha256: XYZ", 1)

    with pytest.raises(CatalogInvalid, match="sha256"):
        parse_catalog(catalog_yaml)


def test_parse_catalog_rejects_python_object_tags() -> None:
    # The SafeLoader subclass still refuses tags that would construct arbitrary Python objects.
    catalog_yaml = "schema_version: !!python/object/apply:os.system ['echo unsafe']\n"

    with pytest.raises(CatalogInvalid):
        parse_catalog(catalog_yaml)


def test_parse_catalog_rejects_a_path_listed_twice() -> None:
    catalog_yaml = render_catalog_yaml().replace(
        "Copies/annual-report-copy.pdf", "Regulatory-News/press-release.docx"
    )

    with pytest.raises(CatalogInvalid, match="paths listed more than once"):
        parse_catalog(catalog_yaml)


def test_load_catalog_reports_missing_file_as_invalid(tmp_path: Path) -> None:
    with pytest.raises(CatalogInvalid, match="cannot read"):
        load_catalog(tmp_path / "missing.yaml")


def test_parse_catalog_accepts_yaml_merge_keys() -> None:
    catalog_yaml = render_catalog_yaml().replace(
        "  - {id: FY2026, start: 2025-07-01, end: 2026-06-30}",
        "  - {<<: {id: FY2026, start: 2025-07-01, end: 2026-06-30}}",
    )

    catalog = parse_catalog(catalog_yaml)

    assert "FY2026" in {period.id for period in catalog.periods}


def test_parse_catalog_lets_an_explicit_key_override_a_merged_one() -> None:
    catalog_yaml = render_catalog_yaml().replace(
        "  - {id: FY2026, start: 2025-07-01, end: 2026-06-30}",
        "  - {<<: {id: FY2026, start: 2025-07-01, end: 2026-06-29}, end: 2026-06-30}",
    )

    catalog = parse_catalog(catalog_yaml)

    fy2026 = next(period for period in catalog.periods if period.id == "FY2026")
    assert fy2026.end.isoformat() == "2026-06-30"


def test_parse_catalog_accepts_a_merge_source_reused_through_an_alias() -> None:
    # Flattening the first period rewrites the anchored node in place; the alias must not then
    # count its inherited `end` and its explicit `end` as a duplicate.
    catalog_yaml = (
        render_catalog_yaml()
        .replace(
            "  - {id: FY2025, start: 2024-07-01, end: 2025-06-30}",
            "  - {<<: &fy2026 {<<: {id: FY2026, start: 2025-07-01, end: 2026-06-29},"
            " end: 2026-06-30}, id: FY2025, start: 2024-07-01, end: 2025-06-30}",
        )
        .replace("  - {id: FY2026, start: 2025-07-01, end: 2026-06-30}", "  - *fy2026")
    )

    catalog = parse_catalog(catalog_yaml)

    periods = {period.id: period for period in catalog.periods}
    assert periods["FY2025"].end.isoformat() == "2025-06-30"
    assert periods["FY2026"].end.isoformat() == "2026-06-30"


def test_parse_catalog_rejects_a_duplicate_key_inside_a_merge_source() -> None:
    catalog_yaml = render_catalog_yaml().replace(
        "  - {id: FY2026, start: 2025-07-01, end: 2026-06-30}",
        "  - {<<: {id: FY2026, start: 2025-07-01, end: 2026-06-30, end: 2026-06-29}}",
    )

    with pytest.raises(CatalogInvalid, match="duplicate key 'end'"):
        parse_catalog(catalog_yaml)


@pytest.mark.parametrize(
    ("original", "replacement"),
    [
        ("catalogued_on: 2026-12-01", "catalogued_on: 2026-02-30"),
        ("catalogued_on: 2026-12-01", "catalogued_on: !!map a"),
        ("catalogued_on: 2026-12-01", "catalogued_on: !!map [a]"),
    ],
    ids=["impossible-date", "map-tag-on-scalar", "map-tag-on-sequence"],
)
def test_parse_catalog_reports_constructor_errors_as_invalid(
    original: str, replacement: str
) -> None:
    catalog_yaml = render_catalog_yaml().replace(original, replacement)

    with pytest.raises(CatalogInvalid, match="data catalogue is invalid"):
        parse_catalog(catalog_yaml)


def test_load_catalog_reports_invalid_utf8_as_invalid(tmp_path: Path) -> None:
    catalog_path = tmp_path / "catalog.yaml"
    catalog_path.write_bytes(b"schema_version: 1\ntitle: \xff\xfe\n")

    with pytest.raises(CatalogInvalid, match="not valid UTF-8"):
        load_catalog(catalog_path)
