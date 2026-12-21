"""Integration test verifying hybrid RRF ranking and course_code metadata filtering."""

from __future__ import annotations

import asyncio
import os
from uuid import uuid4

import pytest
from src.infrastructure.persistence import (
    EMBEDDING_DIMENSION,
    ChunkRecord,
    DocumentRecord,
    HybridVectorStore,
    create_db_engine,
    create_session_factory,
)


def _postgres_available() -> bool:
    url = os.getenv("DATABASE_URL", "").strip()
    if not url:
        return False
    try:
        from sqlalchemy import text

        engine = create_db_engine(url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        engine.dispose()
        return True
    except Exception:
        return False


def _unit_vec(index: int) -> list[float]:
    vec = [0.0] * EMBEDDING_DIMENSION
    vec[index % EMBEDDING_DIMENSION] = 1.0
    return vec


@pytest.mark.skipif(
    not _postgres_available(),
    reason="PostgreSQL with pgvector is not available (set DATABASE_URL to run).",
)
def test_hybrid_search_rrf_ranking_and_course_code_filter() -> None:
    session_factory = create_session_factory()
    store = HybridVectorStore(session_factory)

    se_doc_id = uuid4()
    cd_doc_id = uuid4()
    se_chunk_id = uuid4()
    cd_chunk_id = uuid4()
    marker = f"rrf_test_{uuid4().hex[:8]}"

    with session_factory() as session:
        with session.begin():
            session.add_all(
                [
                    DocumentRecord(
                        id=se_doc_id,
                        source_path=f"test/{marker}-SE-301.md",
                        content_hash=marker,
                        title="SE-301 Test",
                        course_code="SE-301",
                        doc_version="v2.1",
                        format="md",
                        status="indexed",
                    ),
                    DocumentRecord(
                        id=cd_doc_id,
                        source_path=f"test/{marker}-CD-201.md",
                        content_hash=marker,
                        title="CD-201 Test",
                        course_code="CD-201",
                        doc_version="v2.0",
                        format="md",
                        status="indexed",
                    ),
                ]
            )
            session.flush()
            session.add_all(
                [
                    ChunkRecord(
                        id=se_chunk_id,
                        document_id=se_doc_id,
                        chunk_index=0,
                        section_title="Clean Architecture",
                        page_number=1,
                        ocr_confidence=None,
                        content=f"{marker} Clean Architecture layer boundaries in FastAPI.",
                        embedding=_unit_vec(0),
                        metadata_={"course_code": "SE-301"},
                    ),
                    ChunkRecord(
                        id=cd_chunk_id,
                        document_id=cd_doc_id,
                        chunk_index=0,
                        section_title="Docker Operations",
                        page_number=1,
                        ocr_confidence=None,
                        content=f"{marker} Containerization and Docker image builds.",
                        embedding=_unit_vec(1),
                        metadata_={"course_code": "CD-201"},
                    ),
                ]
            )

    try:
        # Both dense similarity and lexical term match SE-301 chunk -> ranked first.
        unfiltered = asyncio.run(
            store.hybrid_search(
                _unit_vec(0),
                query_text=f"{marker} Clean Architecture",
                top_k=5,
            )
        )
        assert len(unfiltered) >= 1
        assert unfiltered[0].chunk_id == se_chunk_id
        assert unfiltered[0].rrf_score > 0.0

        # Filtering by course_code='CD-201' must exclude the SE-301 chunk.
        filtered = asyncio.run(
            store.hybrid_search(
                _unit_vec(0),
                query_text=marker,
                top_k=5,
                course_code="CD-201",
            )
        )
        assert len(filtered) >= 1
        assert all(item.course_code == "CD-201" for item in filtered)
        assert all(item.chunk_id != se_chunk_id for item in filtered)
    finally:
        with session_factory() as session:
            with session.begin():
                from sqlalchemy import delete

                session.execute(
                    delete(DocumentRecord).where(DocumentRecord.id.in_([se_doc_id, cd_doc_id]))
                )
