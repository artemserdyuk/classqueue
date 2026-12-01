from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass

from classqueue.db.session import Database
from classqueue.domain.repositories import UserRepository
from classqueue.repositories.sql_users import SqlUserRepository
from classqueue.security.passwords import Argon2PasswordHasher
from classqueue.services.auth import AuthService


@dataclass(frozen=True, slots=True)
class Container:
    auth: AuthService


def build_container(database: Database) -> Container:
    @asynccontextmanager
    async def open_users() -> AsyncGenerator[UserRepository]:
        async with database.sessions.begin() as session:
            yield SqlUserRepository(session)

    auth = AuthService(
        open_users=open_users,
        password_hasher=Argon2PasswordHasher(),
    )
    return Container(auth=auth)
