from unittest.mock import Mock

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncEngine

from classqueue.api.health import router


def test_database_failure_affects_only_readiness() -> None:
    app = FastAPI()
    app.include_router(router)

    engine = Mock(spec=AsyncEngine)

    engine.connect.side_effect = SQLAlchemyError("Simulated database outage")

    database = Mock()
    database.engine = engine

    app.state.database = database

    with TestClient(app) as client:
        ready = client.get("/health/ready")
        live = client.get("/health/live")

    assert ready.status_code == 503
    assert ready.json() == {"status": "unavailable"}

    assert live.status_code == 200
    assert live.json() == {"status": "ok"}

    engine.connect.assert_called_once()
