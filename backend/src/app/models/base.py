"""Declarative base shared by every ORM model, and the metadata Alembic diffs against."""

from enum import StrEnum

from sqlalchemy import Dialect, MetaData, Text
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy.types import TypeDecorator

# Fixed constraint names, so migrations name them the same way autogenerate would and a
# downgrade can drop them by name.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def sql_in_list(values: tuple[str, ...]) -> str:
    """Render `('a', 'b')` for a CHECK constraint from a fixed, code-owned tuple of values."""
    return "(" + ", ".join(f"'{value}'" for value in values) + ")"


class EnumText[E: StrEnum](TypeDecorator[E]):
    """A `TEXT` column read back as a `StrEnum` member, so mypy checks what callers assign.

    Writes are passed through unchanged: the table's CHECK constraint stays the one place a
    value is rejected, whatever code writes to the table.
    """

    impl = Text
    cache_ok = True

    def __init__(self, enum_type: type[E]) -> None:
        super().__init__()
        self.enum_type = enum_type

    def process_bind_param(self, value: E | None, dialect: Dialect) -> str | None:
        return None if value is None else str(value)

    def process_result_value(self, value: str | None, dialect: Dialect) -> E | None:
        return None if value is None else self.enum_type(value)
