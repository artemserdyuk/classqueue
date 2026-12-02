import asyncio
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


async def create_one_place_training(client: AsyncClient, owner: dict[str, str]) -> str:
    response = await client.post(
        TRAININGS,
        headers=owner,
        json={
            "title": "FIFO practice",
            "starts_at": (datetime.now(UTC) + timedelta(days=1)).isoformat(),
            "capacity": 1,
        },
    )
    assert response.status_code == 201
    session_id = response.json()["id"]
    assert isinstance(session_id, str)
    return f"{TRAININGS}/{session_id}/bookings"


async def book_place(
    client: AsyncClient, url: str, member: dict[str, str], expected: str
) -> int:
    response = await client.post(url, headers=member)
    assert response.status_code == 201
    body = response.json()
    assert body["status"] == expected
    booking_id = body["id"]
    assert isinstance(booking_id, int)
    return booking_id


async def saved_status(
    client: AsyncClient, member: dict[str, str], booking_id: int
) -> str:
    response = await client.get(MINE, headers=member)
    assert response.status_code == 200
    matches = [item["status"] for item in response.json() if item["id"] == booking_id]
    assert len(matches) == 1
    result = matches[0]
    assert isinstance(result, str)
    return result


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


async def test_cancel_promotes_first_waiter_once(client: AsyncClient) -> None:
    anna = await member_headers(client)
    boris = await member_headers(client)
    oleg = await member_headers(client)
    url = await create_one_place_training(client, anna)

    anna_id = await book_place(client, url, anna, "confirmed")
    boris_id = await book_place(client, url, boris, "waitlisted")
    oleg_id = await book_place(client, url, oleg, "waitlisted")

    first, retry = await asyncio.gather(
        client.delete(f"{url}/{anna_id}", headers=anna),
        client.delete(f"{url}/{anna_id}", headers=anna),
    )
    assert first.status_code == retry.status_code == 200
    assert first.json() == retry.json()
    assert first.json()["status"] == "cancelled"

    assert await saved_status(client, anna, anna_id) == "cancelled"
    assert await saved_status(client, boris, boris_id) == "confirmed"
    assert await saved_status(client, oleg, oleg_id) == "waitlisted"

    # Anna joins again, now behind Oleg.
    new_anna_id = await book_place(client, url, anna, "waitlisted")
    assert new_anna_id != anna_id

    response = await client.delete(f"{url}/{boris_id}", headers=boris)
    assert response.status_code == 200
    assert await saved_status(client, oleg, oleg_id) == "confirmed"
    assert await saved_status(client, anna, new_anna_id) == "waitlisted"


async def test_cancelling_waiter_preserves_occupied_place(client: AsyncClient) -> None:
    anna = await member_headers(client)
    boris = await member_headers(client)
    oleg = await member_headers(client)
    url = await create_one_place_training(client, anna)

    anna_id = await book_place(client, url, anna, "confirmed")
    boris_id = await book_place(client, url, boris, "waitlisted")

    cancelled = await client.delete(f"{url}/{boris_id}", headers=boris)
    assert cancelled.status_code == 200
    assert await saved_status(client, boris, boris_id) == "cancelled"
    assert await saved_status(client, anna, anna_id) == "confirmed"

    # No waiters remain. The next member can claim the released place.
    released = await client.delete(f"{url}/{anna_id}", headers=anna)
    assert released.status_code == 200
    await book_place(client, url, oleg, "confirmed")


async def test_only_owner_can_cancel_booking(client: AsyncClient) -> None:
    owner = await member_headers(client)
    other = await member_headers(client)
    url = await create_one_place_training(client, owner)
    booking_id = await book_place(client, url, owner, "confirmed")

    anonymous = await client.delete(f"{url}/{booking_id}")
    foreign = await client.delete(f"{url}/{booking_id}", headers=other)
    missing = await client.delete(f"{url}/-1", headers=other)

    assert anonymous.status_code == 401
    assert foreign.status_code == missing.status_code == 404
    assert foreign.json() == missing.json()
    assert await saved_status(client, owner, booking_id) == "confirmed"


async def test_simultaneous_bookings_share_one_place(client: AsyncClient) -> None:
    anna = await member_headers(client)
    boris = await member_headers(client)
    url = await create_one_place_training(client, anna)

    replies = await asyncio.gather(
        client.post(url, headers=anna),
        client.post(url, headers=boris),
    )
    assert [reply.status_code for reply in replies] == [201, 201]

    statuses = [
        await saved_status(client, member, reply.json()["id"])
        for member, reply in zip((anna, boris), replies, strict=True)
    ]
    assert sorted(statuses) == ["confirmed", "waitlisted"]


async def test_newcomer_cannot_pass_existing_waiter(client: AsyncClient) -> None:
    anna = await member_headers(client)
    boris = await member_headers(client)
    newcomer = await member_headers(client)
    url = await create_one_place_training(client, anna)

    anna_id = await book_place(client, url, anna, "confirmed")
    boris_id = await book_place(client, url, boris, "waitlisted")

    cancelled, joined = await asyncio.gather(
        client.delete(f"{url}/{anna_id}", headers=anna),
        client.post(url, headers=newcomer),
    )
    assert cancelled.status_code == 200
    assert joined.status_code == 201
    assert await saved_status(client, boris, boris_id) == "confirmed"
    assert await saved_status(client, newcomer, joined.json()["id"]) == "waitlisted"
