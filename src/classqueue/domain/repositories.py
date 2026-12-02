from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol
from uuid import UUID

from classqueue.domain.booking import BookingStatus
from classqueue.domain.entities import Booking, TrainingSession, User, UserCredentials
from classqueue.domain.tokens import RefreshSession


class UserRepository(Protocol):
    async def insert_user(
        self,
        *,
        email: str,
        password_hash: str,
    ) -> UUID | None: ...

    async def get_credentials_by_email(
        self,
        email: str,
    ) -> UserCredentials | None: ...

    async def get_by_id(self, user_id: UUID) -> User | None: ...


type OpenUserRepository = Callable[
    [],
    AbstractAsyncContextManager[UserRepository],
]


class RefreshSessionRepository(Protocol):
    async def add(
        self,
        *,
        session_id: UUID,
        user_id: UUID,
        family_id: UUID,
        token_digest: str,
        expires_at: datetime,
    ) -> None: ...

    async def get_locked(self, token_digest: str) -> RefreshSession | None: ...

    async def revoke_one(self, session_id: UUID, now: datetime) -> None: ...

    async def revoke_family(self, family_id: UUID, now: datetime) -> None: ...


type OpenRefreshSessions = Callable[
    [],
    AbstractAsyncContextManager[RefreshSessionRepository],
]


class TrainingRepository(Protocol):
    async def add(self, training: TrainingSession) -> None: ...

    async def list_upcoming(
        self, *, now: datetime, limit: int, offset: int
    ) -> list[TrainingSession]: ...

    async def get_locked(self, session_id: UUID) -> TrainingSession | None: ...


class BookingRepository(Protocol):
    async def has_active(self, *, session_id: UUID, user_id: UUID) -> bool: ...

    async def count_confirmed(self, session_id: UUID) -> int: ...

    async def add(
        self, *, session_id: UUID, user_id: UUID, status: BookingStatus
    ) -> Booking: ...

    async def list_for_user(
        self, *, user_id: UUID, limit: int, offset: int
    ) -> list[Booking]: ...

    async def get_owned(
        self, *, session_id: UUID, booking_id: int, user_id: UUID
    ) -> Booking | None: ...

    async def first_waitlisted_id(self, session_id: UUID) -> int | None: ...

    async def set_status(self, booking_id: int, status: BookingStatus) -> Booking: ...


@dataclass(frozen=True, slots=True)
class BookingRepositories:
    trainings: TrainingRepository
    bookings: BookingRepository


type OpenBookingRepositories = Callable[
    [], AbstractAsyncContextManager[BookingRepositories]
]
