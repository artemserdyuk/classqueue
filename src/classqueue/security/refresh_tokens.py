from hashlib import sha256
from secrets import token_urlsafe


class OpaqueRefreshTokenCodec:
    def generate(self) -> str:
        return token_urlsafe(32)

    def digest(self, token: str) -> str:
        return sha256(token.encode("utf-8")).hexdigest()
