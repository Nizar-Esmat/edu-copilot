"""FastAPI application entrypoint with liveness and readiness probes."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from fastapi import FastAPI
from fastapi.responses import JSONResponse

ReadinessCheck = Callable[[], tuple[bool, str]]


def _normalize_postgres_dsn(dsn: str) -> str:
    """Convert SQLAlchemy-style psycopg DSNs to libpq/psycopg DSNs."""
    for prefix in ("postgresql+psycopg://", "postgres+psycopg://"):
        if dsn.startswith(prefix):
            return "postgresql://" + dsn[len(prefix) :]
    return dsn


def check_database_ready() -> tuple[bool, str]:
    """Verify PostgreSQL connectivity using DATABASE_URL."""
    raw_dsn = os.getenv("DATABASE_URL")
    if not raw_dsn:
        return False, "not_configured"

    try:
        import psycopg
    except ImportError:
        return False, "driver_missing"

    dsn = _normalize_postgres_dsn(raw_dsn)
    try:
        with psycopg.connect(dsn, connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
    except Exception:
        return False, "unreachable"

    return True, "ok"


def create_app(
    *,
    db_readiness_check: ReadinessCheck = check_database_ready,
) -> FastAPI:
    """Construct and configure the FastAPI application."""
    application = FastAPI(
        title="edu-copilot API",
        version="0.1.0",
        description="AI-powered educational copilot service.",
    )

    @application.get("/health", tags=["probes"])
    async def health() -> dict[str, str]:
        """Liveness probe: confirms the API process is running."""
        return {"status": "ok"}

    @application.get("/ready", tags=["probes"])
    async def ready() -> JSONResponse:
        """Readiness probe: confirms required dependencies are reachable."""
        db_ok, db_detail = db_readiness_check()
        payload: dict[str, Any] = {
            "status": "ready" if db_ok else "not_ready",
            "checks": {"database": db_detail},
        }
        status_code = 200 if db_ok else 503
        return JSONResponse(status_code=status_code, content=payload)

    return application


app = create_app()
