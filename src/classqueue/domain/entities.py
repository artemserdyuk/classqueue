from dataclasses import dataclass, field
from datetime import datetime
from uuid import UUID

from classqueue.domain.booking import BookingStatus


@dataclass(frozen=True, slots=True, kw_only=True)
class User:
    id: UUID
    email: str


@dataclass(frozen=True, slots=True, kw_only=True)
class UserCredentials:
    user_id: UUID
    password_hash: str = field(repr=False)


@dataclass(frozen=True, slots=True, kw_only=True)
class TrainingSession:
    id: UUID
    creator_id: UUID
    title: str
    starts_at: datetime
    capacity: int


@dataclass(frozen=True, slots=True, kw_only=True)
class Booking:
    id: int
    user_id: UUID
    training_session_id: UUID
    status: BookingStatus
