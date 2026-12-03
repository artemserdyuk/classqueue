from datetime import UTC, datetime
from uuid import UUID, uuid4

import structlog

from classqueue.domain.entities import TrainingSession
from classqueue.domain.errors import BusinessRuleError
from classqueue.domain.repositories import OpenBookingRepositories

logger = structlog.stdlib.get_logger(__name__)


class TrainingService:
    def __init__(self, open_repositories: OpenBookingRepositories) -> None:
        self._open_repositories = open_repositories

    async def create(
        self,
        *,
        creator_id: UUID,
        title: str,
        starts_at: datetime,
        capacity: int,
    ) -> TrainingSession:
        if starts_at.utcoffset() is None:
            raise BusinessRuleError("Training start time must include a timezone.")

        if starts_at <= datetime.now(UTC):
            raise BusinessRuleError("Training must start in the future.")

        training = TrainingSession(
            id=uuid4(),
            creator_id=creator_id,
            title=title,
            starts_at=starts_at.astimezone(UTC),
            capacity=capacity,
        )

        async with self._open_repositories() as repos:
            await repos.trainings.add(training)

        logger.info(
            "training.created",
            training_session_id=str(training.id),
        )

        return training

    async def list_upcoming(
        self,
        *,
        limit: int,
        offset: int,
    ) -> list[TrainingSession]:
        async with self._open_repositories() as repos:
            return await repos.trainings.list_upcoming(
                now=datetime.now(UTC),
                limit=limit,
                offset=offset,
            )
