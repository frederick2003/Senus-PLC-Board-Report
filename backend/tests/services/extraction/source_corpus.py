"""Builders for small generated source files and a matching catalogue.

The real corpus never enters tests (CLAUDE.md §6). This is a plain module, not a conftest, so
test modules import the builders and declare their own fixtures.
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path

from app.services.extraction.catalog import Catalog, parse_catalog

FIXTURE_PDF_BYTES = b"%PDF-1.7\n% fixture: annual report\n%%EOF\n"
FIXTURE_DOCX_NAMED_PDF_BYTES = b"%PDF-1.4\n% fixture: a press release saved as .docx\n%%EOF\n"
# A real .docx is a ZIP archive.
FIXTURE_REAL_DOCX_BYTES = b"PK\x03\x04\x14\x00\x06\x00fixture docx"

ANNUAL_REPORT_PATH = "Results/annual-report.pdf"
PRESS_RELEASE_PATH = "Regulatory-News/press-release.docx"
DUPLICATE_PATH = "Copies/annual-report-copy.pdf"

CATALOG_TEMPLATE = """
schema_version: 1
catalogued_on: 2026-12-01
entities:
  - id: senus-plc
    legal_name: Senus PLC
    registered_number: "605800"
    former_names:
      - name: ADF Farm Solutions Limited
        until: 2025-12-10
  - id: loamin
    legal_name: Loamin Ltd
periods:
  - {{id: FY2025, start: 2024-07-01, end: 2025-06-30}}
  - {{id: FY2026, start: 2025-07-01, end: 2026-06-30}}
doc_types:
  annual_report: annual report
  press_release: press release
documents:
  - id: annual-report
    path: {annual_report_path}
    sha256: {annual_report_sha256}
    bytes: {annual_report_bytes}
    duplicates:
      - {duplicate_path}
    media_type: application/pdf
    pages: 3
    text_layer: true
    doc_type: annual_report
    title: Annual Report FY2026
    issued: 2026-10-28
    entity: senus-plc
    basis: mixed
    statements:
      - {{name: Consolidated Balance Sheet, page: 2, basis: consolidated}}
    period: FY2026
    unit: EUR
    audited: true
    status: final
    financial_data: primary
  - id: press-release
    path: {press_release_path}
    sha256: {press_release_sha256}
    bytes: {press_release_bytes}
    media_type: application/pdf
    pages: 1
    text_layer: true
    doc_type: press_release
    subtype: results_notification
    title: Notification of Results
    issued: 2026-09-25
    entity: senus-plc
    period: FY2026
    unit: null
    status: final
    financial_data: none
precedence:
  - rule: 1
    title: Exact duplicates are ingested once.
    detail: The copy is skipped.
"""


@dataclass(frozen=True)
class SourceCorpus:
    source_dir: Path
    catalog: Catalog


def sha256_of(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def render_catalog_yaml() -> str:
    return CATALOG_TEMPLATE.format(
        annual_report_path=ANNUAL_REPORT_PATH,
        annual_report_sha256=sha256_of(FIXTURE_PDF_BYTES),
        annual_report_bytes=len(FIXTURE_PDF_BYTES),
        duplicate_path=DUPLICATE_PATH,
        press_release_path=PRESS_RELEASE_PATH,
        press_release_sha256=sha256_of(FIXTURE_DOCX_NAMED_PDF_BYTES),
        press_release_bytes=len(FIXTURE_DOCX_NAMED_PDF_BYTES),
    )


def write_source_file(source_dir: Path, relative_path: str, content: bytes) -> None:
    path = source_dir / relative_path
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def build_source_corpus(root: Path) -> SourceCorpus:
    """Two catalogued files (one a PDF named .docx) and a byte-identical duplicate."""
    source_dir = root / "data"
    write_source_file(source_dir, ANNUAL_REPORT_PATH, FIXTURE_PDF_BYTES)
    write_source_file(source_dir, DUPLICATE_PATH, FIXTURE_PDF_BYTES)
    write_source_file(source_dir, PRESS_RELEASE_PATH, FIXTURE_DOCX_NAMED_PDF_BYTES)
    return SourceCorpus(source_dir=source_dir, catalog=parse_catalog(render_catalog_yaml()))
