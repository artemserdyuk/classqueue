from uuid import uuid4

import pytest
from httpx import AsyncClient

pytestmark = pytest.mark.postgres

REGISTER_URL = "/api/v1/auth/register"
LOGIN_URL = "/api/v1/auth/login"
ME_URL = "/api/v1/users/me"
PASSWORD = "training-pass-2026"


async def test_login_then_read_own_profile(client: AsyncClient) -> None:
    email = f"Anna-{uuid4().hex}@example.com"
    created = await client.post(
        REGISTER_URL,
        json={"email": email, "password": PASSWORD},
    )
    assert created.status_code == 201

    login = await client.post(
        LOGIN_URL,
        json={"email": email.upper(), "password": PASSWORD},
    )
    assert login.status_code == 200
    assert login.headers["cache-control"] == "no-store"
    body = login.json()
    assert body["token_type"] == "bearer"

    profile = await client.get(
        ME_URL,
        headers={"Authorization": f"Bearer {body['access_token']}"},
    )
    assert profile.status_code == 200
    assert profile.json() == created.json()


async def test_login_hides_which_credential_was_wrong(client: AsyncClient) -> None:
    email = f"member-{uuid4().hex}@example.com"
    created = await client.post(
        REGISTER_URL,
        json={"email": email, "password": PASSWORD},
    )
    assert created.status_code == 201

    wrong_password = await client.post(
        LOGIN_URL,
        json={"email": email, "password": "incorrect-password"},
    )
    unknown_email = await client.post(
        LOGIN_URL,
        json={"email": f"missing-{uuid4().hex}@example.com", "password": PASSWORD},
    )

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert (
        wrong_password.json()
        == unknown_email.json()
        == {
            "error": {"code": "UNAUTHORIZED", "message": "Invalid email or password."},
        }
    )


@pytest.mark.parametrize("authorization", [None, "Bearer invalid-token"])
async def test_me_requires_valid_token(
    client: AsyncClient,
    authorization: str | None,
) -> None:
    headers = {"Authorization": authorization} if authorization else {}
    response = await client.get(ME_URL, headers=headers)

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["error"]["code"] == "UNAUTHORIZED"
