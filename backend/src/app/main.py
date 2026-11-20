"""Application factory. Run with: uvicorn --factory app.main:create_app"""

from fastapi import FastAPI

from app.api.router import api_router
from app.core.config import Settings, load_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import RequestContextMiddleware

API_TITLE = "Senus Board Report API"
API_VERSION = "0.1.0"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app.

    Args:
        settings: Explicit settings (used by tests). Defaults to the environment,
            which raises immediately if a required variable is missing.
    """
    resolved_settings = settings or load_settings()
    configure_logging(resolved_settings)
    app = FastAPI(title=API_TITLE, version=API_VERSION)
    app.state.settings = resolved_settings
    register_exception_handlers(app)
    app.add_middleware(RequestContextMiddleware)
    app.include_router(api_router)
    return app
