"""Persistence configuration helpers for PostgreSQL and pgvector."""

from __future__ import annotations

import os

DEFAULT_EMBEDDING_DIMENSION = 384


def get_embedding_dimension() -> int:
    """Return the configured vector embedding dimension."""
    raw = os.getenv("EMBEDDING_DIMENSION", str(DEFAULT_EMBEDDING_DIMENSION)).strip()
    try:
        dimension = int(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid EMBEDDING_DIMENSION value: {raw!r}") from exc
    if dimension <= 0:
        raise ValueError(f"EMBEDDING_DIMENSION must be positive, got {dimension}")
    return dimension


def get_database_url() -> str:
    """Return the configured SQLAlchemy database URL."""
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        raise RuntimeError("DATABASE_URL environment variable is not set.")
    return url
