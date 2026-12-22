"""Correlation ID context propagation helpers (FR-9)."""

from __future__ import annotations

from contextvars import ContextVar, Token
from uuid import uuid4

CORRELATION_ID_HEADER = "X-Correlation-ID"

_correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)


def get_correlation_id() -> str | None:
    """Return the active correlation ID for the current async context, if set."""
    return _correlation_id_var.get()


def get_or_create_correlation_id() -> str:
    """Return the active correlation ID or generate a new UUID4 string."""
    existing = _correlation_id_var.get()
    if existing:
        return existing
    generated = str(uuid4())
    _correlation_id_var.set(generated)
    return generated


def set_correlation_id(correlation_id: str) -> Token[str | None]:
    """Bind ``correlation_id`` to the current context and return a reset token."""
    return _correlation_id_var.set(correlation_id)


def reset_correlation_id(token: Token[str | None]) -> None:
    """Restore the previous correlation ID using a context reset token."""
    _correlation_id_var.reset(token)
