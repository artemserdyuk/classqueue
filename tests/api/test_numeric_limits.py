from uuid import uuid4

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.postgres


async def test_numeric_limits(client: AsyncClient) -> None:
    credentials = {
        "email": f"{uuid4().hex}@example.com",
        "password": "training-pass-2026",
    }
    created = await client.post("/api/v1/auth/register", json=credentials)
    assert created.status_code == 201
    login = await client.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    trainings = "/api/v1/training-sessions"
    for url in (trainings, "/api/v1/bookings/me"):
        page = await client.get(url, headers=headers, params={"offset": 2**63 - 1})
        assert page.status_code == 200
        assert page.json() == []

        invalid = await client.get(url, headers=headers, params={"offset": 2**63})
        assert invalid.status_code == 422
        assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"

    url = f"{trainings}/{uuid4()}/bookings"
    for booking_id in (-(2**31) - 1, 2**31):
        response = await client.delete(f"{url}/{booking_id}", headers=headers)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "VALIDATION_ERROR"
