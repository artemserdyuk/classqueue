from classqueue.domain.entities import User
from classqueue.domain.errors import ConflictError
from classqueue.domain.repositories import OpenUserRepository
from classqueue.domain.security import PasswordHasher


class AuthService:
    def __init__(
        self,
        *,
        open_users: OpenUserRepository,
        password_hasher: PasswordHasher,
    ) -> None:
        self._open_users = open_users
        self._password_hasher = password_hasher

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
