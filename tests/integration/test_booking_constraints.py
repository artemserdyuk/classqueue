import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from classqueue.db.models import Base, BookingRow, TrainingSessionRow, UserRow
from classqueue.domain.booking import BookingStatus


@pytest.fixture(
    params=[
        pytest.param("sqlite", marks=pytest.mark.sqlite, id="sqlite"),
        pytest.param("postgres", marks=pytest.mark.postgres, id="postgres"),
    ],
)
async def db_session(request: pytest.FixtureRequest) -> AsyncIterator[AsyncSession]:
    if request.param == "sqlite":
        url = "sqlite+aiosqlite:///:memory:"
    else:
        url = os.environ["TEST_POSTGRES_URL"]

    engine = create_async_engine(url)
    try:
        async with engine.begin() as connection:
            if request.param == "sqlite":
                await connection.run_sync(Base.metadata.create_all)

        async with AsyncSession(engine, expire_on_commit=False) as session:
            yield session
    finally:
        await engine.dispose()


async def test_user_can_book_again_only_after_cancellation(
    db_session: AsyncSession,
) -> None:
    user = UserRow(email="anna@example.com", password_hash="fixture-hash")
    db_session.add(user)
    await db_session.flush()

    training = TrainingSessionRow(
        creator_id=user.id,
        title="Evening training",
        starts_at=datetime(2030, 1, 1, tzinfo=UTC),
        capacity=1,
    )
    db_session.add(training)
    await db_session.flush()

    first = BookingRow(
        user_id=user.id,
        training_session_id=training.id,
        status=BookingStatus.CONFIRMED,
    )
    db_session.add(first)
    await db_session.flush()

    # A waitlisted booking also counts as active.
    with pytest.raises(IntegrityError):
        async with db_session.begin_nested():
            db_session.add(
                BookingRow(
                    user_id=user.id,
                    training_session_id=training.id,
                    status=BookingStatus.WAITLISTED,
                ),
            )
            await db_session.flush()

    first.status = BookingStatus.CANCELLED
    await db_session.flush()

    second = BookingRow(
        user_id=user.id,
        training_session_id=training.id,
        status=BookingStatus.CONFIRMED,
    )
    db_session.add(second)
    await db_session.flush()

    assert second.id != first.id
