from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import cast

from fastapi import FastAPI

from classqueue.api.error_handlers import register_exception_handlers
from classqueue.api.v1.router import router as api_v1_router
from classqueue.bootstrap import build_container
from classqueue.core.config import Settings
from classqueue.db.session import build_database


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None]:
    settings = cast(Settings, app.state.settings)
    database = build_database(settings.database_url.get_secret_value())

    try:
        app.state.database = database
        app.state.container = build_container(database, settings)
        yield
    finally:
        await database.engine.dispose()


def create_app(settings: Settings | None = None) -> FastAPI:
    app = FastAPI(title="ClassQueue", version="0.1.0", lifespan=lifespan)
    app.state.settings = settings if settings is not None else Settings()

    register_exception_handlers(app)
    app.include_router(api_v1_router)
    return app
