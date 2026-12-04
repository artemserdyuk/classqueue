from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock
from uuid import UUID, uuid4

import pytest
import structlog
from httpx import ASGITransport, AsyncClient
from sqlalchemy.exc import SQLAlchemyError

from classqueue.api.request_logging import ClassQueueAPI
from classqueue.domain.repositories import (
    BookingRepositories,
    BookingRepository,
    TrainingRepository,
)
from classqueue.services.trainings import TrainingService


async def test_server_error_keeps_the_request_id() -> None:
    app = ClassQueueAPI()

    @app.get("/fail")
    async def fail() -> None:
        raise RuntimeError("Simulated application failure")

    with structlog.testing.capture_logs(
        processors=[structlog.contextvars.merge_contextvars]
    ) as events:
        transport = ASGITransport(
            app=app,
            raise_app_exceptions=False,
        )

        async with AsyncClient(
            transport=transport,
            base_url="http://test",
        ) as client:
            response = await client.get("/fail")

    assert response.status_code == 500

    request_id = response.headers["X-Correlation-ID"]

    assert UUID(request_id).version == 4

    request_events = [
        event for event in events if event.get("correlation_id") == request_id
    ]

    assert [event["event"] for event in request_events] == [
        "http_request_failed",
        "http_request_completed",
    ]

    assert request_events[0]["error_type"] == "RuntimeError"
    assert request_events[1]["status_code"] == 500


async def test_failed_commit_does_not_log_training_created() -> None:
    trainings = AsyncMock(spec=TrainingRepository)

    @asynccontextmanager
    async def fail_on_commit() -> AsyncGenerator[BookingRepositories]:
        yield BookingRepositories(
            trainings=trainings,
            bookings=AsyncMock(spec=BookingRepository),
        )

        raise SQLAlchemyError("Simulated commit failure")

    service = TrainingService(fail_on_commit)

    with structlog.testing.capture_logs() as events:
        with pytest.raises(SQLAlchemyError, match="commit failure"):
            await service.create(
                creator_id=uuid4(),
                title="Mobility",
                starts_at=datetime.now(UTC) + timedelta(days=1),
                capacity=1,
            )

    trainings.add.assert_awaited_once()

    assert all(event["event"] != "training.created" for event in events)
