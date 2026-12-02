from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from classqueue.db.models import BookingRow
from classqueue.domain.booking import BookingStatus
from classqueue.domain.entities import Booking


def to_booking(row: BookingRow) -> Booking:
    return Booking(
        id=row.id,
        user_id=row.user_id,
        training_session_id=row.training_session_id,
        status=BookingStatus(row.status),
    )


class SqlBookingRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def has_active(self, *, session_id: UUID, user_id: UUID) -> bool:
        query = select(BookingRow.id).where(
            BookingRow.training_session_id == session_id,
            BookingRow.user_id == user_id,
            BookingRow.status.in_(
                [BookingStatus.CONFIRMED, BookingStatus.WAITLISTED],
            ),
        )
        return await self._session.scalar(query) is not None

    async def count_confirmed(self, session_id: UUID) -> int:
        query = (
            select(func.count())
            .select_from(BookingRow)
            .where(
                BookingRow.training_session_id == session_id,
                BookingRow.status == BookingStatus.CONFIRMED,
            )
        )
        return (await self._session.execute(query)).scalar_one()

    async def add(
        self, *, session_id: UUID, user_id: UUID, status: BookingStatus
    ) -> Booking:
        row = BookingRow(
            user_id=user_id,
            training_session_id=session_id,
            status=status.value,
        )
        self._session.add(row)
        await self._session.flush()
        return to_booking(row)

    async def list_for_user(
        self, *, user_id: UUID, limit: int, offset: int
    ) -> list[Booking]:
        query = (
            select(BookingRow)
            .where(BookingRow.user_id == user_id)
            .order_by(BookingRow.id.desc())
            .limit(limit)
            .offset(offset)
        )
        rows = await self._session.scalars(query)
        return [to_booking(row) for row in rows]

    async def get_owned(
        self, *, session_id: UUID, booking_id: int, user_id: UUID
    ) -> Booking | None:
        query = select(BookingRow).where(
            BookingRow.id == booking_id,
            BookingRow.training_session_id == session_id,
            BookingRow.user_id == user_id,
        )
        row = (await self._session.scalars(query)).one_or_none()
        return to_booking(row) if row is not None else None

    async def first_waitlisted_id(self, session_id: UUID) -> int | None:
        query = (
            select(BookingRow.id)
            .where(
                BookingRow.training_session_id == session_id,
                BookingRow.status == BookingStatus.WAITLISTED,
            )
            .order_by(BookingRow.id)
            .limit(1)
        )
        result = await self._session.scalars(query)
        return result.one_or_none()

    async def set_status(self, booking_id: int, status: BookingStatus) -> Booking:
        query = (
            update(BookingRow)
            .where(BookingRow.id == booking_id)
            .values(status=status.value)
            .returning(BookingRow)
        )
        row = (await self._session.scalars(query)).one()
        return to_booking(row)
