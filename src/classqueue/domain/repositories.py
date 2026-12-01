from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol
from uuid import UUID

from classqueue.domain.entities import User, UserCredentials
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
