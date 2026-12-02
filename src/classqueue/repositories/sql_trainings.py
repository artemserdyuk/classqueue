from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from classqueue.db.models import TrainingSessionRow
from classqueue.domain.entities import TrainingSession


def to_training(row: TrainingSessionRow) -> TrainingSession:
    return TrainingSession(
        id=row.id,
        creator_id=row.creator_id,
        title=row.title,
        starts_at=row.starts_at,
        capacity=row.capacity,
    )


class SqlTrainingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, training: TrainingSession) -> None:
        self._session.add(
            TrainingSessionRow(
                id=training.id,
                creator_id=training.creator_id,
                title=training.title,
                starts_at=training.starts_at,
                capacity=training.capacity,
            ),
        )
        await self._session.flush()

    async def list_upcoming(
        self, *, now: datetime, limit: int, offset: int
    ) -> list[TrainingSession]:
        query = (
            select(TrainingSessionRow)
            .where(TrainingSessionRow.starts_at > now)
            .order_by(TrainingSessionRow.starts_at, TrainingSessionRow.id)
            .limit(limit)
            .offset(offset)
        )
        rows = await self._session.scalars(query)
        return [to_training(row) for row in rows]

    async def get_locked(self, session_id: UUID) -> TrainingSession | None:
        query = (
            select(TrainingSessionRow)
            .where(TrainingSessionRow.id == session_id)
            .with_for_update()
        )
        row = (await self._session.scalars(query)).one_or_none()
        return to_training(row) if row is not None else None
