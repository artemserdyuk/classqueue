from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt

from classqueue.domain.errors import UnauthorizedError


class JWTAccessTokenCodec:
    def __init__(
        self,
        *,
        secret: str,
        issuer: str,
        audience: str,
        lifetime: timedelta,
    ) -> None:
        self._secret = secret
        self._issuer = issuer
        self._audience = audience
        self._lifetime = lifetime

    def create(self, user_id: UUID) -> str:
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "sub": str(user_id),
                "iat": now,
                "exp": now + self._lifetime,
                "iss": self._issuer,
                "aud": self._audience,
                "token_type": "access",
            },
            self._secret,
            algorithm="HS256",
        )

    def decode(self, token: str) -> UUID:
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
                issuer=self._issuer,
                audience=self._audience,
                options={
                    "require": ["sub", "iat", "exp", "iss", "aud", "token_type"],
                },
            )

            if claims["token_type"] != "access":
                raise ValueError("Unexpected token type")

            subject = claims["sub"]
            if not isinstance(subject, str):
                raise ValueError("Invalid token subject")

            return UUID(subject)

        except (jwt.InvalidTokenError, ValueError, TypeError) as exc:
            raise UnauthorizedError("Invalid or expired access token.") from exc
