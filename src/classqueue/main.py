from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import cast

from fastapi import FastAPI

from classqueue.api.error_handlers import register_exception_handlers
from classqueue.api.health import router as health_router
from classqueue.api.request_logging import ClassQueueAPI
from classqueue.api.v1.router import router as api_v1_router
from classqueue.bootstrap import build_container
from classqueue.core.config import Settings
from classqueue.core.logging import configure_logging
from classqueue.db.session import build_database


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    """Manage application resources throughout the application lifecycle."""

    settings = cast(Settings, app.state.settings)

    database = build_database(settings.database_url.get_secret_value())

    try:
        app.state.database = database
        app.state.container = build_container(database, settings)

        yield

    finally:
        await database.engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the ClassQueue application."""

    resolved_settings = settings if settings is not None else Settings()

    configure_logging(resolved_settings.log_level)

    app = ClassQueueAPI(
        title="ClassQueue",
        version="0.1.0",
        description="A REST API for training session bookings and FIFO waitlists.",
        debug=False,
        lifespan=lifespan,
    )

    app.state.settings = resolved_settings

    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(api_v1_router)

    return app
