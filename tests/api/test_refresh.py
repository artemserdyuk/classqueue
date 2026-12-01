import asyncio
from uuid import uuid4

import pytest
from httpx import AsyncClient, Response

pytestmark = pytest.mark.postgres

AUTH = "/api/v1/auth"
PASSWORD = "training-pass-2026"


async def create_account(client: AsyncClient) -> dict[str, str]:
    body = {
        "email": f"member-{uuid4().hex}@example.com",
        "password": PASSWORD,
    }
    response = await client.post(f"{AUTH}/register", json=body)
    assert response.status_code == 201
    return body


async def login(client: AsyncClient, credentials: dict[str, str]) -> str:
    response = await client.post(f"{AUTH}/login", json=credentials)
    assert response.status_code == 200
    token = response.json()["refresh_token"]
    assert isinstance(token, str)
    return token


async def refresh(client: AsyncClient, token: str) -> Response:
    return await client.post(f"{AUTH}/refresh", json={"refresh_token": token})


async def test_rotation_and_logout(client: AsyncClient) -> None:
    credentials = await create_account(client)
    first = await login(client, credentials)

    rotated = await refresh(client, first)
    assert rotated.status_code == 200
    assert rotated.headers["cache-control"] == "no-store"
    pair = rotated.json()
    assert pair["refresh_token"] != first

    profile = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {pair['access_token']}"},
    )
    assert profile.status_code == 200
    assert profile.json()["email"] == credentials["email"]

    for _ in range(2):
        logout = await client.post(
            f"{AUTH}/logout",
            json={"refresh_token": pair["refresh_token"]},
        )
        assert logout.status_code == 204
        assert logout.content == b""

    assert (await refresh(client, pair["refresh_token"])).status_code == 401


async def test_concurrent_reuse_revokes_only_one_family(client: AsyncClient) -> None:
    credentials = await create_account(client)
    laptop = await login(client, credentials)
    phone = await login(client, credentials)

    # Launch both requests before awaiting either result.
    responses = await asyncio.gather(
        refresh(client, laptop),
        refresh(client, laptop),
    )
    assert sorted(response.status_code for response in responses) == [200, 401]

    winner = next(response for response in responses if response.status_code == 200)
    successor = winner.json()["refresh_token"]

    # The replay must have committed the revocation of the winner's successor.
    assert (await refresh(client, successor)).status_code == 401

    # A separate login belongs to a different family.
    assert (await refresh(client, phone)).status_code == 200


async def test_unknown_refresh_is_unauthorized(client: AsyncClient) -> None:
    response = await refresh(client, "unknown-test-refresh")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
