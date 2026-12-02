from datetime import UTC, datetime
from uuid import UUID

from classqueue.domain.booking import initial_booking_status
from classqueue.domain.entities import Booking
from classqueue.domain.errors import BusinessRuleError, ConflictError, NotFoundError
from classqueue.domain.repositories import OpenBookingRepositories


class BookingService:
    def __init__(self, open_repositories: OpenBookingRepositories) -> None:
        self._open_repositories = open_repositories

    async def book(self, *, session_id: UUID, user_id: UUID) -> Booking:
        async with self._open_repositories() as repos:
            training = await repos.trainings.get_locked(session_id)
            if training is None:
                raise NotFoundError("Training session not found.")

            # Check the time after any wait for the training lock.
            if training.starts_at <= datetime.now(UTC):
                raise BusinessRuleError("Booking is closed for this training.")

            if await repos.bookings.has_active(session_id=session_id, user_id=user_id):
                raise ConflictError("You already have an active booking.")

            confirmed_count = await repos.bookings.count_confirmed(session_id)
            status = initial_booking_status(
                capacity=training.capacity,
                confirmed_count=confirmed_count,
            )
            booking = await repos.bookings.add(
                session_id=session_id,
                user_id=user_id,
                status=status,
            )

        return booking

    async def list_mine(
        self, *, user_id: UUID, limit: int, offset: int
    ) -> list[Booking]:
        async with self._open_repositories() as repos:
            return await repos.bookings.list_for_user(
                user_id=user_id,
                limit=limit,
                offset=offset,
            )
