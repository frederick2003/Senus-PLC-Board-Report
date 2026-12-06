"""Command-line entry point: `python -m app.cli <command>`.

    python -m app.cli ingest --catalog ../data-catalog.yaml --source ../data

Exit codes: 0 success; 1 a domain error (e.g. a hash mismatch, naming the file); 2 bad usage.
"""

import argparse
import asyncio
import sys
from collections.abc import Sequence
from pathlib import Path

import structlog
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.config import Settings, load_settings
from app.core.db import build_engine
from app.core.exceptions import DomainError
from app.core.logging import configure_logging
from app.services.extraction.catalog import load_catalog
from app.services.extraction.ingest import IngestReport, ingest_catalog
from app.services.extraction.storage import build_document_store

logger = structlog.get_logger(__name__)

EXIT_OK = 0
EXIT_DOMAIN_ERROR = 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    ingest = commands.add_parser(
        "ingest", help="verify, store and register every catalogued source document"
    )
    ingest.add_argument("--catalog", type=Path, required=True, help="path to data-catalog.yaml")
    ingest.add_argument("--source", type=Path, required=True, help="folder holding the files")
    return parser


async def run_ingest(settings: Settings, catalog_path: Path, source_dir: Path) -> IngestReport:
    catalog = load_catalog(catalog_path)
    engine = build_engine(settings)
    try:
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        async with session_factory() as session:
            return await ingest_catalog(
                session, build_document_store(settings), catalog, source_dir
            )
    finally:
        await engine.dispose()


def log_ingest_report(report: IngestReport) -> None:
    logger.info(
        "ingest_finished",
        registered=len(report.registered),
        updated=len(report.updated),
        unchanged=len(report.unchanged),
        skipped_duplicates=len(report.skipped_duplicates),
        files_stored=report.files_stored,
    )


def main(argv: Sequence[str] | None = None) -> int:
    arguments = build_parser().parse_args(argv)
    settings = load_settings()
    configure_logging(settings)
    try:
        report = asyncio.run(run_ingest(settings, arguments.catalog, arguments.source))
    except DomainError as error:
        logger.error("ingest_failed", code=error.code, detail=error.detail)
        return EXIT_DOMAIN_ERROR
    log_ingest_report(report)
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
