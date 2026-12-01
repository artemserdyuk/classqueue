from classqueue.domain.entities import User
from classqueue.domain.errors import ConflictError, UnauthorizedError
from classqueue.domain.repositories import OpenUserRepository
from classqueue.domain.security import AccessTokenCodec, PasswordHasher


class AuthService:
    def __init__(
        self,
        *,
        open_users: OpenUserRepository,
        password_hasher: PasswordHasher,
        access_tokens: AccessTokenCodec,
    ) -> None:
        self._open_users = open_users
        self._password_hasher = password_hasher
        self._access_tokens = access_tokens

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

        return User(id=user_id, email=normalized_email)

    async def login(self, *, email: str, password: str) -> str:
        async with self._open_users() as users:
            credentials = await users.get_credentials_by_email(email.lower())

        # The database connection is already released during the Argon2 check.
        password_hash = credentials.password_hash if credentials else None
        matches = await self._password_hasher.verify(password, password_hash)

        if credentials is None or not matches:
            raise UnauthorizedError("Invalid email or password.")

        return self._access_tokens.create(credentials.user_id)

    async def get_current_user(self, token: str) -> User:
        # Invalid tokens fail before we open a database connection.
        user_id = self._access_tokens.decode(token)

        async with self._open_users() as users:
            user = await users.get_by_id(user_id)

        if user is None:
            raise UnauthorizedError("Invalid or expired access token.")

        return user
