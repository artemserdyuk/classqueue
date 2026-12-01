from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from classqueue.db.models import RefreshSessionRow
from classqueue.domain.tokens import RefreshSession


class SqlRefreshSessionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(
        self,
        *,
        session_id: UUID,
        user_id: UUID,
        family_id: UUID,
        token_digest: str,
        expires_at: datetime,
    ) -> None:
        self._session.add(
            RefreshSessionRow(
                id=session_id,
                user_id=user_id,
                family_id=family_id,
                token_digest=token_digest,
                expires_at=expires_at,
            ),
        )
        await self._session.flush()

    async def get_locked(self, token_digest: str) -> RefreshSession | None:
        # First find which family owns the presented token.
        family_id = await self._session.scalar(
            select(RefreshSessionRow.family_id).where(
                RefreshSessionRow.token_digest == token_digest,
            ),
        )
        if family_id is None:
            return None

        # The first session in every family has id == family_id.
        # All rotations and logouts for this family lock this same row.
        root_query = (
            select(RefreshSessionRow.id)
            .where(RefreshSessionRow.id == family_id)
            .with_for_update()
        )
        root_result = await self._session.execute(root_query)
        root_result.scalar_one()

        # Read the token state AFTER acquiring the family lock.
        row_query = select(RefreshSessionRow).where(
            RefreshSessionRow.token_digest == token_digest,
        )
        row = (await self._session.scalars(row_query)).one()

        return RefreshSession(
            id=row.id,
            user_id=row.user_id,
            family_id=row.family_id,
            expires_at=row.expires_at,
            revoked_at=row.revoked_at,
        )

    async def revoke_one(self, session_id: UUID, now: datetime) -> None:
        statement = (
            update(RefreshSessionRow)
            .where(RefreshSessionRow.id == session_id)
            .values(revoked_at=now)
        )
        await self._session.execute(statement)

    async def revoke_family(self, family_id: UUID, now: datetime) -> None:
        statement = (
            update(RefreshSessionRow)
            .where(
                RefreshSessionRow.family_id == family_id,
                RefreshSessionRow.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        await self._session.execute(statement)
