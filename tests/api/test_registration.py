import os
from uuid import UUID, uuid4

import pytest
from httpx import AsyncClient
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import create_async_engine

from classqueue.db.models import UserRow

pytestmark = pytest.mark.postgres

REGISTER_URL = "/api/v1/auth/register"


async def test_registration_commits_user_and_returns_public_fields(
    client: AsyncClient,
) -> None:
    email = f"Anna-{uuid4().hex}@example.com"
    password = "training-pass-2026"

    response = await client.post(
        REGISTER_URL,
        json={"email": email, "password": password},
    )

    assert response.status_code == 201
    body = response.json()
    user_id = UUID(body["id"])
    assert body == {"id": str(user_id), "email": email.lower()}

    # An independent connection must see the row after the HTTP response.
    engine = create_async_engine(os.environ["TEST_POSTGRES_URL"])
    try:
        async with engine.connect() as connection:
            result = await connection.execute(
                select(UserRow.password_hash).where(UserRow.id == user_id),
            )
            stored_hash = result.scalar_one()
    finally:
        await engine.dispose()

    assert stored_hash != password
    assert PasswordHash.recommended().verify(password, stored_hash)


async def test_registration_rejects_duplicate_email(client: AsyncClient) -> None:
    email = f"Anna-{uuid4().hex}@example.com"
    password = "training-pass-2026"

    first = await client.post(
        REGISTER_URL,
        json={"email": email, "password": password},
    )
    duplicate = await client.post(
        REGISTER_URL,
        json={"email": email.lower(), "password": password},
    )

    assert first.status_code == 201
    assert duplicate.status_code == 409
    assert duplicate.json() == {
        "error": {"code": "CONFLICT", "message": "Email already registered."},
    }


async def test_registration_rejects_short_password(client: AsyncClient) -> None:
    password = "short-123"

    response = await client.post(
        REGISTER_URL,
        json={"email": "anna@example.com", "password": password},
    )

    assert response.status_code == 422
    assert response.json() == {
        "error": {
            "code": "VALIDATION_ERROR",
            "message": "Request validation failed.",
        },
    }
    assert password not in response.text
