from unittest.mock import Mock

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from classqueue.api.health import router


@pytest.mark.parametrize(
    "error",
    [
        SQLAlchemyError(),
        TimeoutError(),
        OSError(),
    ],
)
async def test_database_failure_affects_only_readiness(
    error: Exception,
) -> None:
    app = FastAPI()
    app.include_router(router)

    engine = Mock(spec=AsyncEngine)

    engine.connect.side_effect = error

    database = Mock()
    database.engine = engine

    app.state.database = database

    transport = ASGITransport(app=app)

    async with AsyncClient(transport=transport, base_url="http://test") as client:
        ready = await client.get("/health/ready")
        live = await client.get("/health/live")

    assert ready.status_code == 503
    assert ready.json() == {"status": "unavailable"}

    assert live.status_code == 200
    assert live.json() == {"status": "ok"}

    engine.connect.assert_called_once()
