from datetime import UTC, datetime
from uuid import UUID

import structlog

from classqueue.domain.booking import BookingStatus, initial_booking_status
from classqueue.domain.entities import Booking
from classqueue.domain.errors import BusinessRuleError, ConflictError, NotFoundError
from classqueue.domain.repositories import OpenBookingRepositories

logger = structlog.stdlib.get_logger(__name__)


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
        event = (
            "booking.confirmed"
            if booking.status == BookingStatus.CONFIRMED
            else "booking.waitlisted"
        )

        logger.info(
            event,
            booking_id=booking.id,
            training_session_id=str(booking.training_session_id),
            status=booking.status.value,
        )

        return booking

    async def cancel(
        self, *, session_id: UUID, booking_id: int, user_id: UUID
    ) -> Booking:
        next_id: int | None = None
        async with self._open_repositories() as repos:
            training = await repos.trainings.get_locked(session_id)
            if training is None:
                raise NotFoundError("Booking not found.")

            booking = await repos.bookings.get_owned(
                session_id=session_id,
                booking_id=booking_id,
                user_id=user_id,
            )
            if booking is None:
                raise NotFoundError("Booking not found.")

            # A retry returns the existing result and cannot promote another person.
            if booking.status == BookingStatus.CANCELLED:
                return booking

            if training.starts_at <= datetime.now(UTC):
                raise BusinessRuleError("Cancellation is closed for this training.")

            cancelled = await repos.bookings.set_status(
                booking.id,
                BookingStatus.CANCELLED,
            )

            if booking.status == BookingStatus.CONFIRMED:
                next_id = await repos.bookings.first_waitlisted_id(session_id)
                if next_id is not None:
                    await repos.bookings.set_status(next_id, BookingStatus.CONFIRMED)

        logger.info(
            "booking.cancelled",
            booking_id=cancelled.id,
            training_session_id=str(session_id),
        )

        if next_id is not None:
            logger.info(
                "booking.promoted",
                booking_id=next_id,
                training_session_id=str(session_id),
            )

        return cancelled

    async def list_mine(
        self, *, user_id: UUID, limit: int, offset: int
    ) -> list[Booking]:
        async with self._open_repositories() as repos:
            return await repos.bookings.list_for_user(
                user_id=user_id,
                limit=limit,
                offset=offset,
            )
