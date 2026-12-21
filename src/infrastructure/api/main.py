"""FastAPI application entrypoint with liveness and readiness probes."""

from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.application.ingestion import IngestionPipeline
from src.infrastructure.cli.ingest import build_default_ingestion_pipeline

ReadinessCheck = Callable[[], tuple[bool, str]]
IngestionPipelineFactory = Callable[[], IngestionPipeline]


class IngestRequest(BaseModel):
    """Request payload for triggering corpus ingestion."""

    path: str = Field(default="data/corpus", min_length=1)
    force: bool = False


class IngestDocumentResponse(BaseModel):
    """Per-document outcome returned by ``POST /api/v1/ingest``."""

    source_path: str
    status: str
    document_id: str | None = None
    chunk_count: int = 0
    ocr_avg_confidence: float | None = None
    content_hash: str | None = None
    error_message: str | None = None


class IngestResponse(BaseModel):
    """Summary and per-document statuses returned by ``POST /api/v1/ingest``."""

    indexed: int
    skipped: int
    needs_review: int
    failed: int
    results: list[IngestDocumentResponse]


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
    ingestion_pipeline_factory: IngestionPipelineFactory = build_default_ingestion_pipeline,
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

    @application.post("/api/v1/ingest", response_model=IngestResponse, tags=["ingestion"])
    async def ingest_corpus(request: IngestRequest) -> IngestResponse:
        """Trigger idempotent staged ingestion for a corpus directory or file."""
        target = Path(request.path)
        if not target.exists():
            raise HTTPException(
                status_code=404,
                detail=f"Ingestion path does not exist: {request.path}",
            )

        pipeline = ingestion_pipeline_factory()
        report = await pipeline.ingest_path(target, force=request.force)
        return IngestResponse(
            indexed=report.indexed_count,
            skipped=report.skipped_count,
            needs_review=report.needs_review_count,
            failed=report.failed_count,
            results=[
                IngestDocumentResponse(
                    source_path=item.source_path,
                    status=item.status,
                    document_id=str(item.document_id) if item.document_id is not None else None,
                    chunk_count=item.chunk_count,
                    ocr_avg_confidence=item.ocr_avg_confidence,
                    content_hash=item.content_hash,
                    error_message=item.error_message,
                )
                for item in report.results
            ],
        )

    return application


app = create_app()
