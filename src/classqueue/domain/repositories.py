from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from typing import Protocol
from uuid import UUID


class UserRepository(Protocol):
    async def insert_user(
        self,
        *,
        email: str,
        password_hash: str,
    ) -> UUID | None: ...


type OpenUserRepository = Callable[
    [],
    AbstractAsyncContextManager[UserRepository],
]
