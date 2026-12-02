import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from classqueue.db.models import TrainingSessionRow, UserRow
from classqueue.repositories.sql_trainings import SqlTrainingRepository

pytestmark = pytest.mark.postgres


async def test_get_locked_waits_for_other_transaction() -> None:
    engine = create_async_engine(os.environ["TEST_POSTGRES_URL"])
    sessions = async_sessionmaker(engine)
    user_id = uuid4()
    training_id = uuid4()

    try:
        # Commit the setup so both independent connections can see the row.
        async with sessions.begin() as setup:
            setup.add(
                UserRow(
                    id=user_id,
                    email=f"lock-{user_id.hex}@example.com",
                    password_hash="fixture",
                ),
            )
            await setup.flush()
            setup.add(
                TrainingSessionRow(
                    id=training_id,
                    creator_id=user_id,
                    title="Lock test",
                    starts_at=datetime.now(UTC) + timedelta(days=1),
                    capacity=1,
                ),
            )

        async with sessions.begin() as holder:
            first = await SqlTrainingRepository(holder).get_locked(training_id)
            assert first is not None

            # holder still owns the lock while the second transaction attempts it.
            with pytest.raises(DBAPIError) as caught:
                async with sessions.begin() as contender:
                    await contender.execute(text("SET LOCAL lock_timeout = '300ms'"))
                    await SqlTrainingRepository(contender).get_locked(training_id)

            assert getattr(caught.value.orig, "sqlstate", None) == "55P03"

        # Once the holder commits, a fresh transaction can acquire the same lock.
        async with sessions.begin() as after:
            assert (
                await SqlTrainingRepository(after).get_locked(training_id) is not None
            )
    finally:
        await engine.dispose()
