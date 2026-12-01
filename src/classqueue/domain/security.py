from typing import Protocol
from uuid import UUID


class PasswordHasher(Protocol):
    async def hash(self, password: str) -> str: ...

    async def verify(self, password: str, password_hash: str | None) -> bool: ...


class AccessTokenCodec(Protocol):
    def create(self, user_id: UUID) -> str: ...

    def decode(self, token: str) -> UUID: ...


class RefreshTokenCodec(Protocol):
    def generate(self) -> str: ...

    def digest(self, token: str) -> str: ...
