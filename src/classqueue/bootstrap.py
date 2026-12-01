from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import timedelta

from classqueue.core.config import Settings
from classqueue.db.session import Database
from classqueue.domain.repositories import RefreshSessionRepository, UserRepository
from classqueue.repositories.sql_refresh_sessions import SqlRefreshSessionRepository
from classqueue.repositories.sql_users import SqlUserRepository
from classqueue.security.passwords import Argon2PasswordHasher
from classqueue.security.refresh_tokens import OpaqueRefreshTokenCodec
from classqueue.security.tokens import JWTAccessTokenCodec
from classqueue.services.auth import AuthService


@dataclass(frozen=True, slots=True)
class Container:
    auth: AuthService


def build_container(database: Database, settings: Settings) -> Container:
    @asynccontextmanager
    async def open_users() -> AsyncGenerator[UserRepository]:
        async with database.sessions.begin() as session:
            yield SqlUserRepository(session)

    @asynccontextmanager
    async def open_refresh_sessions() -> AsyncGenerator[RefreshSessionRepository]:
        async with database.sessions.begin() as session:
            yield SqlRefreshSessionRepository(session)

    auth = AuthService(
        open_users=open_users,
        password_hasher=Argon2PasswordHasher(),
        access_tokens=JWTAccessTokenCodec(
            secret=settings.jwt_secret.get_secret_value(),
            issuer=settings.jwt_issuer,
            audience=settings.jwt_audience,
            lifetime=timedelta(minutes=settings.access_token_minutes),
        ),
        open_refresh_sessions=open_refresh_sessions,
        refresh_tokens=OpaqueRefreshTokenCodec(),
        refresh_lifetime=timedelta(days=settings.refresh_token_days),
    )
    return Container(auth=auth)
