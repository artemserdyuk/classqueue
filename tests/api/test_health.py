import asyncio
from uuid import UUID

import pytest
from httpx import AsyncClient

pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.postgres,
]


async def test_liveness_returns_ok(
    client: AsyncClient,
) -> None:
    response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_readiness_returns_ok(
    client: AsyncClient,
) -> None:
    response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_each_request_has_unique_correlation_id(
    client: AsyncClient,
) -> None:
    first, second = await asyncio.gather(
        client.get("/health/live"),
        client.get("/health/live"),
    )

    assert first.status_code == second.status_code == 200

    first_id = UUID(first.headers["X-Correlation-ID"])
    second_id = UUID(second.headers["X-Correlation-ID"])

    assert first_id.version == 4
    assert second_id.version == 4
    assert first_id != second_id


async def test_unknown_route_has_correlation_id(
    client: AsyncClient,
) -> None:
    response = await client.get("/unknown-route")

    assert response.status_code == 404

    correlation_id = UUID(response.headers["X-Correlation-ID"])

    assert correlation_id.version == 4
