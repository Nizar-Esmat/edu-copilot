"""Unit tests for the pgvector + tsvector RRF hybrid search store."""

from __future__ import annotations

import asyncio
from typing import Any
from uuid import uuid4

from src.domain.models import RetrievedChunk
from src.domain.ports import VectorStore
from src.infrastructure.persistence.hybrid_vector_store import (
    HybridVectorStore,
    _build_filters,
    build_hybrid_rrf_query,
)


class _FakeResult:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows

    def mappings(self) -> _FakeResult:
        return self

    def all(self) -> list[dict[str, Any]]:
        return self._rows


class _FakeSession:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self._rows = rows
        self.last_sql = ""
        self.last_params: dict[str, Any] = {}

    def __enter__(self) -> _FakeSession:
        return self

    def __exit__(self, *_args: object) -> None:
        return None

    def execute(self, statement: Any, params: dict[str, Any]) -> _FakeResult:
        self.last_sql = str(statement)
        self.last_params = dict(params)
        return _FakeResult(self._rows)


def test_hybrid_store_implements_vector_store_protocol() -> None:
    store = HybridVectorStore(session_factory=lambda: _FakeSession([]))  # type: ignore[arg-type]
    assert isinstance(store, VectorStore)


def test_build_hybrid_rrf_query_contains_dense_lexical_and_rrf_terms() -> None:
    clauses, params = _build_filters(
        document_ids=None,
        course_code="SE-301",
        doc_version="v2.1",
        min_ocr_confidence=0.75,
    )
    sql = build_hybrid_rrf_query(has_query_text=True, filter_clauses=clauses)

    assert "c.embedding <=> CAST(:query_vec AS vector)" in sql
    assert "ts_rank_cd(c.search_tsv, plainto_tsquery('english', :query_text))" in sql
    assert "1.0 / (CAST(:rrf_k AS float) + dc.dense_rank)" in sql
    assert "1.0 / (CAST(:rrf_k AS float) + kc.keyword_rank)" in sql
    assert "d.course_code = :course_code" in sql
    assert "d.doc_version = :doc_version" in sql
    assert "COALESCE(c.ocr_confidence, 1.0) >= :min_ocr_confidence" in sql
    # Ensure user values are bound parameters, never interpolated.
    assert "SE-301" not in sql
    assert "v2.1" not in sql
    assert params == {
        "course_code": "SE-301",
        "doc_version": "v2.1",
        "min_ocr_confidence": 0.75,
    }


def test_hybrid_search_returns_retrieved_chunk_with_bound_params() -> None:
    chunk_id = uuid4()
    document_id = uuid4()
    fake_session = _FakeSession(
        [
            {
                "chunk_id": chunk_id,
                "document_id": document_id,
                "source_path": "md/SE-301-v2.1.md",
                "section_title": "2. Competency Matrix",
                "page_number": 2,
                "ocr_confidence": 0.94,
                "content": "Enforce Clean Architecture layer boundaries.",
                "chunk_index": 1,
                "course_code": "SE-301",
                "doc_version": "v2.1",
                "metadata": {"source_file": "md/SE-301-v2.1.md"},
                "dense_score": 0.87,
                "keyword_score": 0.42,
                "rrf_score": 0.0327868,
            }
        ]
    )
    store = HybridVectorStore(session_factory=lambda: fake_session)  # type: ignore[arg-type]

    results = asyncio.run(
        store.hybrid_search(
            [0.1, 0.2, 0.3],
            query_text="SE-301 clean architecture",
            top_k=3,
            course_code="SE-301",
            doc_version="v2.1",
            min_ocr_confidence=0.8,
        )
    )

    assert len(results) == 1
    item = results[0]
    assert isinstance(item, RetrievedChunk)
    assert item.chunk_id == chunk_id
    assert item.document_id == document_id
    assert item.source_path == "md/SE-301-v2.1.md"
    assert item.section_title == "2. Competency Matrix"
    assert item.page_number == 2
    assert item.ocr_confidence == 0.94
    assert item.dense_score == 0.87
    assert item.keyword_score == 0.42
    assert item.rrf_score == 0.0327868

    assert fake_session.last_params["query_text"] == "SE-301 clean architecture"
    assert fake_session.last_params["course_code"] == "SE-301"
    assert fake_session.last_params["doc_version"] == "v2.1"
    assert fake_session.last_params["min_ocr_confidence"] == 0.8
    assert fake_session.last_params["rrf_k"] == 60
    assert fake_session.last_params["top_k"] == 3
    assert fake_session.last_params["query_vec"] == "[0.1,0.2,0.3]"


def test_vector_store_search_delegates_to_hybrid_rrf() -> None:
    chunk_id = uuid4()
    document_id = uuid4()
    fake_session = _FakeSession(
        [
            {
                "chunk_id": chunk_id,
                "document_id": document_id,
                "source_path": "md/SE-301-v2.1.md",
                "section_title": "Scope",
                "page_number": 1,
                "ocr_confidence": None,
                "content": "Course overview.",
                "chunk_index": 0,
                "course_code": "SE-301",
                "doc_version": "v2.1",
                "metadata": {},
                "dense_score": 0.9,
                "keyword_score": 0.0,
                "rrf_score": 1.0 / 61.0,
            }
        ]
    )
    store = HybridVectorStore(session_factory=lambda: fake_session)  # type: ignore[arg-type]

    matches = asyncio.run(store.search([0.5, 0.5], top_k=2))
    assert len(matches) == 1
    chunk, score = matches[0]
    assert chunk.id == chunk_id
    assert chunk.document_id == document_id
    assert abs(score - (1.0 / 61.0)) < 1e-6
    assert "keyword_candidates" not in fake_session.last_sql
