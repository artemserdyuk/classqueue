from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.postgres

TRAININGS = "/api/v1/training-sessions"
MINE = "/api/v1/bookings/me"


async def member_headers(client: AsyncClient) -> dict[str, str]:
    credentials = {
        "email": f"member-{uuid4().hex}@example.com",
        "password": "training-pass-2026",
    }
    created = await client.post("/api/v1/auth/register", json=credentials)
    assert created.status_code == 201
    login = await client.post("/api/v1/auth/login", json=credentials)
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


async def test_last_place_waitlist_and_private_history(client: AsyncClient) -> None:
    anna = await member_headers(client)
    boris = await member_headers(client)
    starts_at = datetime.now(UTC) + timedelta(days=1)

    created = await client.post(
        TRAININGS,
        headers=anna,
        json={
            "title": "Evening CrossFit",
            "starts_at": starts_at.isoformat(),
            "capacity": 1,
        },
    )
    assert created.status_code == 201
    session_id = created.json()["id"]
    booking_url = f"{TRAININGS}/{session_id}/bookings"

    # Creating the class does not reserve a place for its organizer.
    before = await client.get(MINE, headers=anna)
    assert before.status_code == 200
    assert before.json() == []

    first = await client.post(booking_url, headers=boris)
    second = await client.post(booking_url, headers=anna)
    assert first.status_code == second.status_code == 201
    assert first.json()["status"] == "confirmed"
    assert second.json()["status"] == "waitlisted"

    for headers in (boris, anna):
        duplicate = await client.post(booking_url, headers=headers)
        assert duplicate.status_code == 409
        assert duplicate.json()["error"]["code"] == "CONFLICT"

    boris_history = await client.get(MINE, headers=boris)
    anna_history = await client.get(MINE, headers=anna)
    assert boris_history.json() == [first.json()]
    assert anna_history.json() == [second.json()]


async def test_training_list_and_page_size(client: AsyncClient) -> None:
    headers = await member_headers(client)
    # Use the same timestamp for both classes to exercise the ID tie-breaker.
    starts_at = (datetime.now(UTC) + timedelta(days=2)).isoformat()

    for title in ("Mobility", "Boxing"):
        response = await client.post(
            TRAININGS,
            headers=headers,
            json={"title": title, "starts_at": starts_at, "capacity": 12},
        )
        assert response.status_code == 201

    first = await client.get(TRAININGS, headers=headers, params={"limit": 1})
    second = await client.get(
        TRAININGS,
        headers=headers,
        params={"limit": 1, "offset": 1},
    )
    assert first.status_code == second.status_code == 200
    assert len(first.json()) == len(second.json()) == 1
    assert first.json()[0]["id"] != second.json()[0]["id"]


async def test_missing_training_returns_404(client: AsyncClient) -> None:
    headers = await member_headers(client)
    response = await client.post(f"{TRAININGS}/{uuid4()}/bookings", headers=headers)
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


async def test_training_in_the_past_is_rejected(client: AsyncClient) -> None:
    headers = await member_headers(client)
    yesterday = datetime.now(UTC) - timedelta(days=1)
    response = await client.post(
        TRAININGS,
        headers=headers,
        json={"title": "Past class", "starts_at": yesterday.isoformat(), "capacity": 1},
    )
    assert response.status_code == 422
    assert response.json()["error"]["message"] == "Training must start in the future."


async def test_booking_requires_authentication(client: AsyncClient) -> None:
    response = await client.post(f"{TRAININGS}/{uuid4()}/bookings")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
