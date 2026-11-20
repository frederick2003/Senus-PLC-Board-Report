"""structlog configuration: JSON lines in containers, readable console output locally."""

import logging

import structlog
from structlog.typing import Processor

from app.core.config import Settings


def build_processors(log_json: bool) -> list[Processor]:
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    if log_json:
        return [*shared, structlog.processors.dict_tracebacks, structlog.processors.JSONRenderer()]
    return [*shared, structlog.dev.ConsoleRenderer()]


def configure_logging(settings: Settings) -> None:
    """Configure structlog globally. Safe to call repeatedly (each test builds an app)."""
    structlog.configure(
        processors=build_processors(settings.log_json),
        wrapper_class=structlog.make_filtering_bound_logger(
            logging.getLevelNamesMapping()[settings.log_level]
        ),
        logger_factory=structlog.PrintLoggerFactory(),
        # Caching would pin the first configuration, breaking reconfiguration and log capture.
        cache_logger_on_first_use=False,
    )
