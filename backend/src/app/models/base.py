"""Declarative base shared by every ORM model, and the metadata Alembic diffs against."""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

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
