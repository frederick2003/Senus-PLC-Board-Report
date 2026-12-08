"""Reference data seeded from `data-catalog.yaml` by the ingest stage, never by a migration."""

from datetime import date

from sqlalchemy import CheckConstraint, Date, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Entity(Base):
    """A legal entity. One company under three names is one row (CLAUDE.md §3)."""

    __tablename__ = "entities"

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    legal_name: Mapped[str] = mapped_column(Text)
    # The UK subsidiaries have no Irish registration number in the catalogue.
    registered_number: Mapped[str | None] = mapped_column(Text)


class Period(Base):
    """A reporting period, e.g. `FY2025` (to 30 Jun 2025) or `H1 FY2026` (to 31 Dec 2025)."""

    __tablename__ = "periods"
    __table_args__ = (CheckConstraint("start_date < end_date", name="start_before_end"),)

    id: Mapped[str] = mapped_column(Text, primary_key=True)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
