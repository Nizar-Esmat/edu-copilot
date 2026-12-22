"""Domain-level exception hierarchy.

Infrastructure adapters and application services translate low-level failures
into these domain errors so callers handle failures uniformly.
"""

from __future__ import annotations


class DomainError(Exception):
    """Base exception for all domain errors."""

    def __init__(self, message: str, *, code: str | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.__class__.__name__


class EntityNotFoundError(DomainError):
    """Raised when a requested domain entity does not exist."""


class ValidationError(DomainError):
    """Raised when domain input or state violates business rules."""


class ConflictError(DomainError):
    """Raised when an operation conflicts with existing domain state."""


class ApprovalRequiredError(DomainError):
    """Raised when an action cannot proceed without human approval."""


class ToolNotAllowedError(DomainError):
    """Raised when an agent attempts to invoke an unknown or disallowed tool."""


class ExternalProviderError(DomainError):
    """Raised when an external provider port fails to fulfill a request."""
