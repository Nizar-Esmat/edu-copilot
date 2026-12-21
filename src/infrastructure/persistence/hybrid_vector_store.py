"""Hybrid retrieval adapter combining pgvector cosine search and PostgreSQL tsvector via RRF."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session, sessionmaker

from src.domain.models import Chunk, RetrievedChunk
from src.infrastructure.persistence.models import ChunkRecord

DEFAULT_RRF_K = 60


def _format_pgvector(values: Sequence[float]) -> str:
    """Format a float vector as a pgvector literal string (bound as a SQL parameter)."""
    return "[" + ",".join(f"{float(v):.8g}" for v in values) + "]"


def build_hybrid_rrf_query(
    *,
    has_query_text: bool,
    filter_clauses: Sequence[str],
) -> str:
    """Build a parameterized SQL query combining pgvector and tsvector via RRF.

    ``filter_clauses`` must contain only static SQL predicate strings referencing
    bound parameters (never interpolated user values).
    """
    filter_sql = ""
    if filter_clauses:
        filter_sql = "\n      " + "\n      ".join(filter_clauses)

    if has_query_text:
        return f"""
WITH dense_candidates AS (
    SELECT
        c.id AS chunk_id,
        1.0 - (c.embedding <=> CAST(:query_vec AS vector)) AS dense_score,
        ROW_NUMBER() OVER (ORDER BY c.embedding <=> CAST(:query_vec AS vector) ASC) AS dense_rank
    FROM chunks c
    JOIN documents d ON d.id = c.document_id
    WHERE c.embedding IS NOT NULL{filter_sql}
    ORDER BY c.embedding <=> CAST(:query_vec AS vector) ASC
    LIMIT :candidate_limit
),
keyword_candidates AS (
    SELECT
        c.id AS chunk_id,
        ts_rank_cd(c.search_tsv, plainto_tsquery('english', :query_text)) AS keyword_score,
        ROW_NUMBER() OVER (
            ORDER BY ts_rank_cd(c.search_tsv, plainto_tsquery('english', :query_text)) DESC
        ) AS keyword_rank
    FROM chunks c
    JOIN documents d ON d.id = c.document_id
    WHERE c.search_tsv @@ plainto_tsquery('english', :query_text){filter_sql}
    ORDER BY keyword_score DESC
    LIMIT :candidate_limit
),
fused AS (
    SELECT
        COALESCE(dc.chunk_id, kc.chunk_id) AS chunk_id,
        COALESCE(dc.dense_score, 0.0) AS dense_score,
        COALESCE(kc.keyword_score, 0.0) AS keyword_score,
        COALESCE(1.0 / (CAST(:rrf_k AS float) + dc.dense_rank), 0.0)
            + COALESCE(1.0 / (CAST(:rrf_k AS float) + kc.keyword_rank), 0.0) AS rrf_score
    FROM dense_candidates dc
    FULL OUTER JOIN keyword_candidates kc ON kc.chunk_id = dc.chunk_id
)
SELECT
    c.id AS chunk_id,
    c.document_id,
    d.source_path,
    c.section_title,
    c.page_number,
    c.ocr_confidence,
    c.content,
    c.chunk_index,
    d.course_code,
    d.doc_version,
    c.metadata,
    f.dense_score,
    f.keyword_score,
    f.rrf_score
FROM fused f
JOIN chunks c ON c.id = f.chunk_id
JOIN documents d ON d.id = c.document_id
ORDER BY f.rrf_score DESC, f.dense_score DESC
LIMIT :top_k
""".strip()

    return f"""
WITH dense_candidates AS (
    SELECT
        c.id AS chunk_id,
        1.0 - (c.embedding <=> CAST(:query_vec AS vector)) AS dense_score,
        ROW_NUMBER() OVER (ORDER BY c.embedding <=> CAST(:query_vec AS vector) ASC) AS dense_rank
    FROM chunks c
    JOIN documents d ON d.id = c.document_id
    WHERE c.embedding IS NOT NULL{filter_sql}
    ORDER BY c.embedding <=> CAST(:query_vec AS vector) ASC
    LIMIT :candidate_limit
)
SELECT
    c.id AS chunk_id,
    c.document_id,
    d.source_path,
    c.section_title,
    c.page_number,
    c.ocr_confidence,
    c.content,
    c.chunk_index,
    d.course_code,
    d.doc_version,
    c.metadata,
    dc.dense_score,
    0.0 AS keyword_score,
    1.0 / (CAST(:rrf_k AS float) + dc.dense_rank) AS rrf_score
FROM dense_candidates dc
JOIN chunks c ON c.id = dc.chunk_id
JOIN documents d ON d.id = c.document_id
ORDER BY rrf_score DESC, dc.dense_score DESC
LIMIT :top_k
""".strip()


def _build_filters(
    *,
    document_ids: Sequence[UUID] | None,
    course_code: str | None,
    doc_version: str | None,
    min_ocr_confidence: float | None,
) -> tuple[list[str], dict[str, Any]]:
    """Build parameterized SQL filter predicates and bound values."""
    clauses: list[str] = []
    params: dict[str, Any] = {}

    if document_ids:
        clauses.append("AND c.document_id = ANY(:document_ids)")
        params["document_ids"] = list(document_ids)
    if course_code is not None:
        clauses.append("AND d.course_code = :course_code")
        params["course_code"] = course_code
    if doc_version is not None:
        clauses.append("AND d.doc_version = :doc_version")
        params["doc_version"] = doc_version
    if min_ocr_confidence is not None:
        clauses.append("AND COALESCE(c.ocr_confidence, 1.0) >= :min_ocr_confidence")
        params["min_ocr_confidence"] = float(min_ocr_confidence)

    return clauses, params


def _row_to_retrieved_chunk(row: Mapping[Any, Any]) -> RetrievedChunk:
    raw_metadata = row["metadata"]
    metadata = dict(raw_metadata) if isinstance(raw_metadata, Mapping) else {}
    return RetrievedChunk(
        chunk_id=row["chunk_id"],
        document_id=row["document_id"],
        source_path=str(row["source_path"]),
        section_title=row["section_title"],
        page_number=row["page_number"],
        ocr_confidence=float(row["ocr_confidence"]) if row["ocr_confidence"] is not None else None,
        content=str(row["content"]),
        dense_score=float(row["dense_score"]),
        keyword_score=float(row["keyword_score"]),
        rrf_score=float(row["rrf_score"]),
        course_code=row["course_code"],
        doc_version=row["doc_version"],
        metadata=metadata,
    )


class HybridVectorStore:
    """PostgreSQL hybrid store implementing ``VectorStore`` with pgvector + tsvector RRF."""

    def __init__(
        self,
        session_factory: sessionmaker[Session],
        *,
        rrf_k: int = DEFAULT_RRF_K,
        candidate_multiplier: int = 4,
    ) -> None:
        if rrf_k <= 0:
            raise ValueError(f"rrf_k must be positive, got {rrf_k}")
        if candidate_multiplier <= 0:
            raise ValueError(f"candidate_multiplier must be positive, got {candidate_multiplier}")
        self._session_factory = session_factory
        self.rrf_k = rrf_k
        self.candidate_multiplier = candidate_multiplier

    async def upsert_chunks(self, chunks: Sequence[Chunk]) -> None:
        """Insert or update embedded chunks in PostgreSQL."""
        if not chunks:
            return
        await asyncio.to_thread(self._upsert_chunks_sync, chunks)

    def _upsert_chunks_sync(self, chunks: Sequence[Chunk]) -> None:
        with self._session_factory() as session:
            with session.begin():
                for chunk in chunks:
                    existing = session.execute(
                        select(ChunkRecord).where(ChunkRecord.id == chunk.id)
                    ).scalar_one_or_none()
                    if existing is None:
                        session.add(
                            ChunkRecord(
                                id=chunk.id,
                                document_id=chunk.document_id,
                                chunk_index=chunk.index,
                                section_title=(
                                    str(chunk.metadata["section_title"])
                                    if chunk.metadata.get("section_title") is not None
                                    else None
                                ),
                                page_number=chunk.page_number,
                                ocr_confidence=(
                                    float(chunk.metadata["ocr_confidence"])
                                    if chunk.metadata.get("ocr_confidence") is not None
                                    else None
                                ),
                                content=chunk.content,
                                embedding=chunk.embedding,
                                metadata_=dict(chunk.metadata),
                            )
                        )
                    else:
                        existing.document_id = chunk.document_id
                        existing.chunk_index = chunk.index
                        existing.page_number = chunk.page_number
                        existing.content = chunk.content
                        existing.embedding = chunk.embedding
                        existing.metadata_ = dict(chunk.metadata)

    async def delete_by_document(self, document_id: UUID) -> None:
        """Remove all chunks belonging to the specified document."""
        await asyncio.to_thread(self._delete_by_document_sync, document_id)

    def _delete_by_document_sync(self, document_id: UUID) -> None:
        with self._session_factory() as session:
            with session.begin():
                session.execute(delete(ChunkRecord).where(ChunkRecord.document_id == document_id))

    async def hybrid_search(
        self,
        query_embedding: Sequence[float],
        *,
        query_text: str | None = None,
        top_k: int = 5,
        document_ids: Sequence[UUID] | None = None,
        course_code: str | None = None,
        doc_version: str | None = None,
        min_ocr_confidence: float | None = None,
    ) -> list[RetrievedChunk]:
        """Run hybrid dense + lexical RRF search and return rich ``RetrievedChunk`` objects."""
        if top_k <= 0:
            raise ValueError(f"top_k must be positive, got {top_k}")
        return await asyncio.to_thread(
            self._hybrid_search_sync,
            query_embedding,
            query_text=query_text,
            top_k=top_k,
            document_ids=document_ids,
            course_code=course_code,
            doc_version=doc_version,
            min_ocr_confidence=min_ocr_confidence,
        )

    def _hybrid_search_sync(
        self,
        query_embedding: Sequence[float],
        *,
        query_text: str | None,
        top_k: int,
        document_ids: Sequence[UUID] | None,
        course_code: str | None,
        doc_version: str | None,
        min_ocr_confidence: float | None,
    ) -> list[RetrievedChunk]:
        normalized_query = (query_text or "").strip()
        has_query_text = bool(normalized_query)

        filter_clauses, params = _build_filters(
            document_ids=document_ids,
            course_code=course_code,
            doc_version=doc_version,
            min_ocr_confidence=min_ocr_confidence,
        )
        sql = build_hybrid_rrf_query(
            has_query_text=has_query_text,
            filter_clauses=filter_clauses,
        )

        params.update(
            {
                "query_vec": _format_pgvector(query_embedding),
                "rrf_k": self.rrf_k,
                "candidate_limit": max(top_k, top_k * self.candidate_multiplier),
                "top_k": top_k,
            }
        )
        if has_query_text:
            params["query_text"] = normalized_query

        with self._session_factory() as session:
            rows = session.execute(text(sql), params).mappings().all()
        return [_row_to_retrieved_chunk(row) for row in rows]

    async def search(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int = 5,
        document_ids: Sequence[UUID] | None = None,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[Chunk, float]]:
        """Fulfill the domain ``VectorStore`` protocol using hybrid RRF ranking."""
        resolved_filters = filters or {}
        query_text = resolved_filters.get("query_text")
        course_code = resolved_filters.get("course_code")
        doc_version = resolved_filters.get("doc_version")
        min_ocr_confidence = resolved_filters.get("min_ocr_confidence")

        retrieved = await self.hybrid_search(
            query_embedding,
            query_text=str(query_text) if query_text is not None else None,
            top_k=top_k,
            document_ids=document_ids,
            course_code=str(course_code) if course_code is not None else None,
            doc_version=str(doc_version) if doc_version is not None else None,
            min_ocr_confidence=(
                float(min_ocr_confidence) if min_ocr_confidence is not None else None
            ),
        )

        results: list[tuple[Chunk, float]] = []
        for idx, item in enumerate(retrieved):
            chunk = Chunk(
                id=item.chunk_id,
                document_id=item.document_id,
                content=item.content,
                index=idx,
                page_number=item.page_number,
                metadata={
                    **item.metadata,
                    "source_path": item.source_path,
                    "section_title": item.section_title,
                    "ocr_confidence": item.ocr_confidence,
                    "dense_score": item.dense_score,
                    "keyword_score": item.keyword_score,
                    "rrf_score": item.rrf_score,
                    "course_code": item.course_code,
                    "doc_version": item.doc_version,
                },
            )
            results.append((chunk, item.rrf_score))
        return results
