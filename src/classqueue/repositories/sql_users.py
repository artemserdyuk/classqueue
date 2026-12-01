from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from classqueue.db.models import UserRow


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
