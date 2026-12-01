from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest

from classqueue.domain.errors import UnauthorizedError
from classqueue.security.tokens import JWTAccessTokenCodec

SECRET = "classqueue-unit-test-key-12345678901234567890"
ISSUER = "classqueue"
AUDIENCE = "classqueue-api"


def build_codec() -> JWTAccessTokenCodec:
    return JWTAccessTokenCodec(
        secret=SECRET,
        issuer=ISSUER,
        audience=AUDIENCE,
        lifetime=timedelta(minutes=15),
    )


def test_access_token_round_trip() -> None:
    codec = build_codec()
    user_id = uuid4()

    token = codec.create(user_id)

    assert codec.decode(token) == user_id


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("exp", 1),
        ("iss", "another-service"),
        ("aud", "another-api"),
        ("token_type", "refresh"),
        ("sub", "not-a-uuid"),
    ],
)
def test_decode_rejects_invalid_claim(field: str, value: str | int) -> None:
    now = datetime.now(UTC)
    claims: dict[str, object] = {
        "sub": str(uuid4()),
        "iat": now,
        "exp": now + timedelta(minutes=15),
        "iss": ISSUER,
        "aud": AUDIENCE,
        "token_type": "access",
    }
    claims[field] = value
    token = jwt.encode(claims, SECRET, algorithm="HS256")

    with pytest.raises(UnauthorizedError):
        build_codec().decode(token)


def test_decode_rejects_token_signed_with_another_key() -> None:
    other_codec = JWTAccessTokenCodec(
        secret="another-independent-test-key-12345678901234",
        issuer=ISSUER,
        audience=AUDIENCE,
        lifetime=timedelta(minutes=15),
    )
    token = other_codec.create(uuid4())

    with pytest.raises(UnauthorizedError):
        build_codec().decode(token)
