from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from classqueue.db.models import UserRow
from classqueue.domain.entities import User, UserCredentials


class SqlUserRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert_user(
        self,
        *,
        email: str,
        password_hash: str,
    ) -> UUID | None:
        statement = (
            insert(UserRow)
            .values(email=email, password_hash=password_hash)
            .on_conflict_do_nothing(index_elements=[UserRow.email])
            .returning(UserRow.id)
        )

        result = await self._session.execute(statement)
        return result.scalar_one_or_none()

    async def get_credentials_by_email(
        self,
        email: str,
    ) -> UserCredentials | None:
        statement = select(UserRow.id, UserRow.password_hash).where(
            UserRow.email == email,
        )
        result = await self._session.execute(statement)
        row = result.one_or_none()

        if row is None:
            return None

        user_id, password_hash = row
        return UserCredentials(user_id=user_id, password_hash=password_hash)

    async def get_by_id(self, user_id: UUID) -> User | None:
        statement = select(UserRow.id, UserRow.email).where(
            UserRow.id == user_id,
        )
        result = await self._session.execute(statement)
        row = result.one_or_none()

        if row is None:
            return None

        saved_id, email = row
        return User(id=saved_id, email=email)
