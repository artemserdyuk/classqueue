from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID

from classqueue.domain.entities import User, UserCredentials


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
