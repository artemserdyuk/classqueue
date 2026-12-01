import os
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import create_async_engine

from classqueue.db.models import RefreshSessionRow

pytestmark = pytest.mark.postgres


async def test_stored_digest_and_expired_session(client: AsyncClient) -> None:
    credentials = {
        "email": f"expiry-{uuid4().hex}@example.com",
        "password": "training-pass-2026",
    }
    created = await client.post("/api/v1/auth/register", json=credentials)
    assert created.status_code == 201

    logged_in = await client.post("/api/v1/auth/login", json=credentials)
    assert logged_in.status_code == 200
    raw = logged_in.json()["refresh_token"]
    digest = sha256(raw.encode()).hexdigest()

    engine = create_async_engine(os.environ["TEST_POSTGRES_URL"])
    try:
        async with engine.begin() as connection:
            stored = await connection.scalar(
                select(RefreshSessionRow.token_digest).where(
                    RefreshSessionRow.token_digest == digest,
                ),
            )
            assert stored == digest
            assert stored != raw

            await connection.execute(
                update(RefreshSessionRow)
                .where(RefreshSessionRow.token_digest == digest)
                .values(expires_at=datetime.now(UTC) - timedelta(seconds=1)),
            )
    finally:
        await engine.dispose()

    expired = await client.post("/api/v1/auth/refresh", json={"refresh_token": raw})
    assert expired.status_code == 401
