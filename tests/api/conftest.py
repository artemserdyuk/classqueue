import os
from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from pydantic import SecretStr

from classqueue.core.config import Settings
from classqueue.main import create_app


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    live_url = os.environ.get("CLASSQUEUE_E2E_BASE_URL")
    if live_url:
        async with AsyncClient(base_url=live_url, timeout=15.0) as http:
            yield http
        return

    settings = Settings(
        database_url=SecretStr(os.environ["TEST_POSTGRES_URL"]),
        jwt_secret=SecretStr("classqueue-test-signing-key-only-1234567890"),
    )
    app = create_app(settings)

    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as http:
            yield http
