"""Typed view of `data-catalog.yaml`, the committed list of source documents (CLAUDE.md §6).

The catalogue is reviewed by hand, so the models forbid unknown keys: a typo in a field name
fails loudly instead of being ignored. Cross-references (a document's entity and period,
`supersedes`) are checked when the catalogue loads.
"""

from collections.abc import Hashable
from datetime import date
from pathlib import Path
from typing import Annotated, Self

import yaml
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.core.exceptions import CatalogInvalid
from app.models.enums import Basis, DocumentStatus, FinancialData

Sha256Hex = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
SUPPORTED_SCHEMA_VERSION = 1


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class CatalogFormerName(StrictModel):
    name: str
    # `from` is a Python keyword, so the field reads the YAML key through an alias.
    from_date: date | None = Field(default=None, alias="from")
    until: date | None = None


class CatalogEntity(StrictModel):
    """An entity, with descriptive history that ingest validates but doesn't store."""

    id: str
    legal_name: str
    registered_number: str | None = None
    jurisdiction: str | None = None
    role: str | None = None
    incorporated: date | None = None
    former_names: tuple[CatalogFormerName, ...] = ()
    notes: str | None = None


class CatalogPeriod(StrictModel):
    id: str
    start: date
    end: date

    @model_validator(mode="after")
    def require_start_before_end(self) -> Self:
        if self.start >= self.end:
            raise ValueError(f"period {self.id} must start before it ends")
        return self


class CatalogStatement(StrictModel):
    name: str
    page: int | None = Field(default=None, gt=0)
    basis: Basis


class CatalogDocument(StrictModel):
    id: str
    path: str
    sha256: Sha256Hex
    bytes: int = Field(gt=0)
    duplicates: tuple[str, ...] = ()
    media_type: str
    pages: int = Field(gt=0)
    text_layer: bool
    doc_type: str
    subtype: str | None = None
    title: str
    issued: date | None = None
    entity: str
    name_on_document: str | None = None
    basis: Basis | None = None
    statements: tuple[CatalogStatement, ...] = ()
    period: str | None = None
    as_at: date | None = None
    unit: str | None = None
    audited: bool | None = None
    status: DocumentStatus
    superseded_by: str | None = None
    supersedes: str | None = None
    financial_data: FinancialData
    notes: str | None = None


class CatalogExclusion(StrictModel):
    path: str
    sha256: Sha256Hex | None = None
    reason: str


class PrecedenceRule(StrictModel):
    rule: int = Field(gt=0)
    title: str
    detail: str


class Catalog(StrictModel):
    schema_version: int
    catalogued_on: date
    entities: tuple[CatalogEntity, ...]
    periods: tuple[CatalogPeriod, ...]
    doc_types: dict[str, str]
    documents: tuple[CatalogDocument, ...]
    excluded: tuple[CatalogExclusion, ...] = ()
    precedence: tuple[PrecedenceRule, ...]

    @model_validator(mode="after")
    def require_known_schema_version(self) -> Self:
        if self.schema_version != SUPPORTED_SCHEMA_VERSION:
            raise ValueError(f"unsupported catalogue schema_version {self.schema_version}")
        return self

    @model_validator(mode="after")
    def require_unique_ids(self) -> Self:
        for kind, ids in (
            ("entity", [entity.id for entity in self.entities]),
            ("period", [period.id for period in self.periods]),
            ("document", [document.id for document in self.documents]),
        ):
            duplicate_ids = sorted({item for item in ids if ids.count(item) > 1})
            if duplicate_ids:
                raise ValueError(f"duplicate {kind} ids: {', '.join(duplicate_ids)}")
        return self

    @model_validator(mode="after")
    def require_known_references(self) -> Self:
        entity_ids = {entity.id for entity in self.entities}
        period_ids = {period.id for period in self.periods}
        document_ids = {document.id for document in self.documents}
        for document in self.documents:
            if document.entity not in entity_ids:
                raise ValueError(f"document {document.id}: unknown entity {document.entity}")
            if document.period is not None and document.period not in period_ids:
                raise ValueError(f"document {document.id}: unknown period {document.period}")
            if document.doc_type not in self.doc_types:
                raise ValueError(f"document {document.id}: unknown doc_type {document.doc_type}")
            for linked_id in (document.superseded_by, document.supersedes):
                if linked_id is not None and linked_id not in document_ids:
                    raise ValueError(f"document {document.id}: unknown document {linked_id}")
        return self

    @model_validator(mode="after")
    def require_each_path_listed_once(self) -> Self:
        # A path that is both a document and a duplicate would be ingested and skipped at once.
        paths = [document.path for document in self.documents]
        paths += [path for document in self.documents for path in document.duplicates]
        repeated_paths = sorted({path for path in paths if paths.count(path) > 1})
        if repeated_paths:
            raise ValueError(f"paths listed more than once: {', '.join(repeated_paths)}")
        return self


YAML_MERGE_TAG = "tag:yaml.org,2002:merge"


class UniqueKeySafeLoader(yaml.SafeLoader):
    """`SafeLoader` that rejects a mapping key given twice.

    Plain YAML keeps the last value of a repeated key, so a second `sha256:` line in a
    hand-edited entry would silently replace the hash that ingest verifies against.
    Merge keys (`<<:`) are left to `SafeLoader`, which flattens them; an explicit key that
    overrides a merged one is normal YAML, so only explicit keys are checked against each other.

    The check runs in `flatten_mapping`, which `SafeLoader` calls on every mapping (and on each
    merge source) before flattening it. Flattening rewrites a node in place, so an anchored merge
    source reused through an alias would otherwise be checked again with its inherited keys
    counted as explicit. Each node is therefore checked once, on its original keys.
    """

    def __init__(self, stream: str) -> None:
        super().__init__(stream)
        self._checked_node_ids: set[int] = set()

    def flatten_mapping(self, node: yaml.MappingNode) -> None:
        if id(node) not in self._checked_node_ids:
            self._checked_node_ids.add(id(node))
            self._reject_duplicate_explicit_keys(node)
        super().flatten_mapping(node)

    def _reject_duplicate_explicit_keys(self, node: yaml.MappingNode) -> None:
        seen_keys: set[Hashable] = set()
        for key_node, _ in node.value:
            if key_node.tag == YAML_MERGE_TAG:
                continue
            key = self.construct_object(key_node)
            # An unhashable key is left for SafeLoader to reject with its own error.
            if not isinstance(key, Hashable):
                continue
            if key in seen_keys:
                raise yaml.constructor.ConstructorError(
                    "while constructing a mapping",
                    node.start_mark,
                    f"found duplicate key {key!r}",
                    key_node.start_mark,
                )
            seen_keys.add(key)


def parse_catalog(catalog_yaml: str) -> Catalog:
    """Parse catalogue YAML text into a validated `Catalog`.

    Raises:
        CatalogInvalid: if the YAML is malformed or doesn't match the catalogue schema.
    """
    try:
        # A SafeLoader builds plain data only; the catalogue never needs arbitrary Python objects.
        raw_catalog = yaml.load(catalog_yaml, Loader=UniqueKeySafeLoader)  # noqa: S506 (a SafeLoader)
        return Catalog.model_validate(raw_catalog)
    # PyYAML's constructors raise ValueError (an impossible date such as 2026-02-30, or `!!map`
    # on a scalar) and TypeError (`!!map` on a sequence), not only YAMLError. ValidationError is a
    # ValueError too. All of them mean the catalogue is invalid, so none may escape as a traceback.
    except (yaml.YAMLError, ValueError, TypeError) as error:
        raise CatalogInvalid(f"data catalogue is invalid: {error}") from error


def load_catalog(catalog_path: Path) -> Catalog:
    """Read and validate the catalogue file (small, so read synchronously at CLI start-up).

    Raises:
        CatalogInvalid: if the file can't be read, or its content is invalid.
    """
    try:
        catalog_yaml = catalog_path.read_text(encoding="utf-8")
    except OSError as error:
        raise CatalogInvalid(f"{catalog_path}: cannot read the data catalogue") from error
    except UnicodeError as error:
        raise CatalogInvalid(f"{catalog_path}: the data catalogue is not valid UTF-8") from error
    return parse_catalog(catalog_yaml)
