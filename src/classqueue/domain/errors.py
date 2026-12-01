class DomainError(Exception):
    """Base class for expected business errors."""


class ConflictError(DomainError):
    """The operation conflicts with the current state."""
