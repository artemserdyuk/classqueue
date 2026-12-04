import os
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.postgres


@pytest.mark.skipif(
    bool(os.getenv("CLASSQUEUE_E2E_BASE_URL")),
    reason="The clock override requires an in-process API.",
)
@pytest.mark.parametrize("seconds", [0, 1], ids=["at-start", "after-start"])
async def test_cancellation_deadline_preserves_queue(
    client: AsyncClient, seconds: int
) -> None:
    members = []

    for _ in range(2):
        data = {
            "email": f"{uuid4().hex}@example.com",
            "password": "training-pass-2026",
        }

        registered = await client.post("/api/v1/auth/register", json=data)
        assert registered.status_code == 201

        login = await client.post("/api/v1/auth/login", json=data)
        assert login.status_code == 200

        members.append({"Authorization": f"Bearer {login.json()['access_token']}"})

    owner, waiter = members

    start = datetime.now(UTC) + timedelta(days=1)

    training = await client.post(
        "/api/v1/training-sessions",
        headers=owner,
        json={
            "title": "Mobility",
            "capacity": 1,
            "starts_at": start.isoformat(),
        },
    )

    assert training.status_code == 201

    url = f"/api/v1/training-sessions/{training.json()['id']}/bookings"

    first = await client.post(url, headers=owner)
    second = await client.post(url, headers=waiter)

    assert first.status_code == second.status_code == 201
    assert first.json()["status"] == "confirmed"
    assert second.json()["status"] == "waitlisted"

    # Advance only the booking service clock so the access tokens remain valid.
    with patch("classqueue.services.bookings.datetime") as clock:
        clock.now.return_value = start + timedelta(seconds=seconds)

        response = await client.delete(
            f"{url}/{first.json()['id']}",
            headers=owner,
        )

    assert response.status_code == 422

    assert (
        response.json()["error"]["message"]
        == "Cancellation is closed for this training."
    )

    for headers, original in ((owner, first), (waiter, second)):
        history = await client.get(
            "/api/v1/bookings/me",
            headers=headers,
        )

        assert history.status_code == 200
        assert history.json() == [original.json()]
