import asyncio
from secrets import token_urlsafe

from pwdlib import PasswordHash


class Argon2PasswordHasher:
    def __init__(self) -> None:
        self._hasher = PasswordHash.recommended()
        self._dummy_hash = self._hasher.hash(token_urlsafe(32))

    async def hash(self, password: str) -> str:
        return await asyncio.to_thread(self._hasher.hash, password)

    async def verify(self, password: str, password_hash: str | None) -> bool:
        candidate_hash = (
            password_hash if password_hash is not None else self._dummy_hash
        )
        matches = await asyncio.to_thread(
            self._hasher.verify,
            password,
            candidate_hash,
        )
        return password_hash is not None and matches
