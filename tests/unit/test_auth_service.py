from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from datetime import timedelta
from unittest.mock import AsyncMock, Mock
from uuid import uuid4

import pytest

from classqueue.domain.errors import ConflictError
from classqueue.domain.repositories import UserRepository
from classqueue.domain.security import (
    AccessTokenCodec,
    PasswordHasher,
    RefreshTokenCodec,
)
from classqueue.services.auth import AuthService


def build_service(users: AsyncMock, hasher: AsyncMock) -> AuthService:
    @asynccontextmanager
    async def open_users() -> AsyncGenerator[UserRepository]:
        yield users

    return AuthService(
        open_users=open_users,
        password_hasher=hasher,
        access_tokens=Mock(spec=AccessTokenCodec),
        open_refresh_sessions=Mock(),
        refresh_tokens=Mock(spec=RefreshTokenCodec),
        refresh_lifetime=timedelta(days=7),
    )


async def test_register_normalizes_email_and_persists_hash() -> None:
    user_id = uuid4()
    users = AsyncMock(spec=UserRepository)
    users.insert_user.return_value = user_id

    hasher = AsyncMock(spec=PasswordHasher)
    hasher.hash.return_value = "encoded-hash"

    service = build_service(users, hasher)
    user = await service.register(email="Anna@example.com", password="test-password")

    assert user.id == user_id
    assert user.email == "anna@example.com"
    hasher.hash.assert_awaited_once_with("test-password")
    users.insert_user.assert_awaited_once_with(
        email="anna@example.com",
        password_hash="encoded-hash",
    )


async def test_register_raises_conflict_when_email_is_taken() -> None:
    users = AsyncMock(spec=UserRepository)
    users.insert_user.return_value = None

    hasher = AsyncMock(spec=PasswordHasher)
    hasher.hash.return_value = "encoded-hash"

    service = build_service(users, hasher)

    with pytest.raises(ConflictError, match="Email already registered"):
        await service.register(email="anna@example.com", password="test-password")
