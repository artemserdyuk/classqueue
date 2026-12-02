class DomainError(Exception):
    """Base class for expected business errors."""


class ConflictError(DomainError):
    """The operation conflicts with the current state."""


class UnauthorizedError(DomainError):
    """Authentication failed or the supplied access token is invalid."""


class NotFoundError(DomainError):
    """The requested resource does not exist."""


class BusinessRuleError(DomainError):
    """The requested operation violates a domain rule."""
