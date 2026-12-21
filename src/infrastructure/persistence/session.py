"""SQLAlchemy engine and session factory helpers."""

from __future__ import annotations

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from src.infrastructure.persistence.config import get_database_url


def create_db_engine(database_url: str | None = None, *, echo: bool = False) -> Engine:
    """Create a SQLAlchemy engine targeting PostgreSQL via psycopg."""
    url = database_url or get_database_url()
    return create_engine(url, echo=echo, pool_pre_ping=True)


def create_session_factory(engine: Engine | None = None) -> sessionmaker[Session]:
    """Create a SQLAlchemy sessionmaker bound to the provided or default engine."""
    bound_engine = engine or create_db_engine()
    return sessionmaker(bind=bound_engine, autoflush=False, expire_on_commit=False)
