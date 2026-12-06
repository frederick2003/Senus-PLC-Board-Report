"""Closed value sets stored as text and enforced by CHECK constraints (spec 004 Design §2)."""

from enum import StrEnum


class Basis(StrEnum):
    """Whether figures cover the group or the parent company alone (`mixed`: per statement)."""

    CONSOLIDATED = "consolidated"
    COMPANY = "company"
    MIXED = "mixed"


class DocumentStatus(StrEnum):
    """Precedence rule 2: a superseded version never outranks its replacement."""

    FINAL = "final"
    SUPERSEDED = "superseded"


class FinancialData(StrEnum):
    PRIMARY = "primary"
    SUMMARY = "summary"
    NONE = "none"


class TextSource(StrEnum):
    TEXT_LAYER = "text_layer"
    VISION_OCR = "vision_ocr"


class RunStatus(StrEnum):
    """Lifecycle of an extraction run (ADR-0005)."""

    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    INTERRUPTED = "interrupted"


class RunTrigger(StrEnum):
    CLI = "cli"
    UPLOAD = "upload"


class FactUnit(StrEnum):
    EUR = "EUR"
    COUNT = "count"
    PERCENT = "percent"


class FindingStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    NOT_RUN = "not_run"


class FindingSeverity(StrEnum):
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


# A candidate the label table can't place stays inside its finding; it never becomes a fact.
UNMAPPED_LINE_ITEM = "other"


def enum_values(enum_type: type[StrEnum]) -> tuple[str, ...]:
    return tuple(member.value for member in enum_type)
