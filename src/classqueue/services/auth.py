from datetime import UTC, datetime, timedelta
from uuid import uuid4

import structlog

from classqueue.domain.entities import User
from classqueue.domain.errors import ConflictError, UnauthorizedError
from classqueue.domain.repositories import OpenRefreshSessions, OpenUserRepository
from classqueue.domain.security import (
    AccessTokenCodec,
    PasswordHasher,
    RefreshTokenCodec,
)
from classqueue.domain.tokens import TokenPair

logger = structlog.stdlib.get_logger(__name__)


class AuthService:
    def __init__(
        self,
        *,
        open_users: OpenUserRepository,
        password_hasher: PasswordHasher,
        access_tokens: AccessTokenCodec,
        open_refresh_sessions: OpenRefreshSessions,
        refresh_tokens: RefreshTokenCodec,
        refresh_lifetime: timedelta,
    ) -> None:
        self._open_users = open_users
        self._password_hasher = password_hasher
        self._access_tokens = access_tokens
        self._open_refresh_sessions = open_refresh_sessions
        self._refresh_tokens = refresh_tokens
        self._refresh_lifetime = refresh_lifetime

    async def register(self, *, email: str, password: str) -> User:
        # ClassQueue treats email addresses as case-insensitive account IDs.
        normalized_email = email.lower()

        # Compute the hash before taking a database connection.
        password_hash = await self._password_hasher.hash(password)

        async with self._open_users() as users:
            user_id = await users.insert_user(
                email=normalized_email,
                password_hash=password_hash,
            )
            if user_id is None:
                raise ConflictError("Email already registered.")

        logger.info(
            "user.registered",
            user_id=str(user_id),
        )

        return User(id=user_id, email=normalized_email)

    async def login(self, *, email: str, password: str) -> TokenPair:
        async with self._open_users() as users:
            credentials = await users.get_credentials_by_email(email.lower())

        password_hash = credentials.password_hash if credentials else None
        matches = await self._password_hasher.verify(password, password_hash)

        if credentials is None or not matches:
            raise UnauthorizedError("Invalid email or password.")

        family_id = uuid4()
        raw_refresh = self._refresh_tokens.generate()
        expires_at = datetime.now(UTC) + self._refresh_lifetime

        async with self._open_refresh_sessions() as sessions:
            await sessions.add(
                session_id=family_id,
                user_id=credentials.user_id,
                family_id=family_id,
                token_digest=self._refresh_tokens.digest(raw_refresh),
                expires_at=expires_at,
            )

            pair = TokenPair(
                access_token=self._access_tokens.create(credentials.user_id),
                refresh_token=raw_refresh,
            )

        logger.info(
            "user.logged_in",
            user_id=str(credentials.user_id),
        )

        return pair

    async def refresh(self, raw_token: str) -> TokenPair:
        digest = self._refresh_tokens.digest(raw_token)
        pair: TokenPair | None = None

        async with self._open_refresh_sessions() as sessions:
            current = await sessions.get_locked(digest)
            now = datetime.now(UTC)

            if current is not None and current.expires_at > now:
                if current.revoked_at is not None:
                    # A known, already consumed token was presented again.
                    await sessions.revoke_family(current.family_id, now)
                else:
                    next_refresh = self._refresh_tokens.generate()

                    await sessions.revoke_one(current.id, now)

                    await sessions.add(
                        session_id=uuid4(),
                        user_id=current.user_id,
                        family_id=current.family_id,
                        token_digest=self._refresh_tokens.digest(next_refresh),
                        expires_at=current.expires_at,
                    )

                    pair = TokenPair(
                        access_token=self._access_tokens.create(current.user_id),
                        refresh_token=next_refresh,
                    )

        # A replay-triggered revocation must commit before we return 401.
        if pair is None:
            raise UnauthorizedError("Invalid or expired refresh token.")

        return pair

    async def logout(self, raw_token: str) -> None:
        digest = self._refresh_tokens.digest(raw_token)

        async with self._open_refresh_sessions() as sessions:
            current = await sessions.get_locked(digest)

            if current is not None:
                await sessions.revoke_family(
                    current.family_id,
                    datetime.now(UTC),
                )

    async def get_current_user(self, token: str) -> User:
        # Invalid tokens fail before we open a database connection.
        user_id = self._access_tokens.decode(token)

        async with self._open_users() as users:
            user = await users.get_by_id(user_id)

        if user is None:
            raise UnauthorizedError("Invalid or expired access token.")

        return user
