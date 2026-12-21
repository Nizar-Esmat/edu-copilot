"""Unit tests for grounded QA citations, fabricated ID rejection, and strict refusal."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any
from uuid import UUID, uuid4

from src.application.rag_qa import (
    REFUSAL_ANSWER,
    GroundedQAService,
    parse_and_validate_citations,
)
from src.domain.models import RetrievedChunk


class _StubSearchStore:
    def __init__(self, chunks: list[RetrievedChunk]) -> None:
        self._chunks = chunks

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
        del query_embedding, query_text, top_k, document_ids
        del course_code, doc_version, min_ocr_confidence
        return self._chunks


class _StubEmbedder:
    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        return [[0.2, 0.3] for _ in texts]

    async def embed_query(self, query: str) -> list[float]:
        del query
        return [0.2, 0.3]


class _StubLLM:
    def __init__(self, answer: str) -> None:
        self._answer = answer
        self.call_count = 0

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        del prompt, system_prompt, temperature, max_tokens, metadata
        self.call_count += 1
        return self._answer


def _chunk(
    *,
    rrf_score: float = 0.032,
    section_title: str = "2. Competency Matrix",
    page_number: int = 4,
    ocr_confidence: float | None = 0.92,
    content: str = "Enforce Clean Architecture layer boundaries in FastAPI.",
) -> RetrievedChunk:
    return RetrievedChunk(
        chunk_id=uuid4(),
        document_id=uuid4(),
        source_path="md/SE-301-web-api-v2.1.md",
        section_title=section_title,
        page_number=page_number,
        ocr_confidence=ocr_confidence,
        content=content,
        dense_score=0.86,
        keyword_score=0.41,
        rrf_score=rrf_score,
        course_code="SE-301",
        doc_version="v2.1",
    )


def test_grounded_answer_returns_validated_structured_citations() -> None:
    first = _chunk(content="Domain layer must stay framework-free.", page_number=1)
    second = _chunk(content="Infrastructure implements port protocols.", page_number=2)
    llm = _StubLLM(
        f"Domain stays framework-free [chunk:{first.chunk_id}], "
        f"while infrastructure implements ports [chunk:{second.chunk_id}]."
    )
    service = GroundedQAService(
        search_store=_StubSearchStore([first, second]),
        embedder=_StubEmbedder(),
        llm=llm,
        min_evidence_score=0.015,
    )

    result = asyncio.run(service.ask("How are layers separated?"))
    assert result.refused is False
    assert llm.call_count == 1
    assert len(result.citations) == 2

    c1, c2 = result.citations
    assert c1.chunk_id == first.chunk_id
    assert c1.source_path == "md/SE-301-web-api-v2.1.md"
    assert c1.section_title == "2. Competency Matrix"
    assert c1.page_number == 1
    assert c1.ocr_confidence == 0.92
    assert "framework-free" in c1.quote_snippet

    assert c2.chunk_id == second.chunk_id
    assert c2.page_number == 2


def test_fabricated_citation_ids_are_rejected() -> None:
    valid_chunk = _chunk()
    fabricated_id = uuid4()
    answer = (
        f"Valid claim [chunk:{valid_chunk.chunk_id}]. "
        f"Fabricated claim [chunk:{fabricated_id}]. "
        f"Duplicate valid claim [chunk:{valid_chunk.chunk_id}]."
    )

    citations = parse_and_validate_citations(answer, [valid_chunk])
    assert [c.chunk_id for c in citations] == [valid_chunk.chunk_id]


def test_strict_refusal_when_evidence_score_below_threshold() -> None:
    weak_chunk = _chunk(rrf_score=0.010)
    llm = _StubLLM("This answer must never be generated.")
    service = GroundedQAService(
        search_store=_StubSearchStore([weak_chunk]),
        embedder=_StubEmbedder(),
        llm=llm,
        min_evidence_score=0.015,
    )

    result = asyncio.run(service.ask("What is the cafeteria schedule?"))
    assert result.refused is True
    assert result.answer == REFUSAL_ANSWER
    assert result.citations == ()
    assert result.retrieved_chunk_count == 1
    assert result.top_score == 0.010
    assert llm.call_count == 0
