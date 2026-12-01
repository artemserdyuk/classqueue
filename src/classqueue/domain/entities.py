from dataclasses import dataclass, field
from uuid import UUID


@dataclass(frozen=True, slots=True, kw_only=True)
class User:
    id: UUID
    email: str


@dataclass(frozen=True, slots=True, kw_only=True)
class UserCredentials:
    user_id: UUID
    password_hash: str = field(repr=False)
