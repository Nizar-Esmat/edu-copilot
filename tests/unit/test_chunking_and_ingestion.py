"""Unit tests for structure-aware chunking and idempotent ingestion with stubbed ports."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID, uuid4

from src.application.ingestion import (
    ChunkDraft,
    ExtractedDocument,
    ExtractedPage,
    IngestionPipeline,
    chunk_document,
)


class _StubExtractor:
    """Stubbed DocumentExtractorPort returning a predefined document."""

    def __init__(self, document: ExtractedDocument) -> None:
        self._document = document
        self.call_count = 0

    async def extract(self, path: Path) -> ExtractedDocument:
        del path
        self.call_count += 1
        return self._document


class _StubEmbedder:
    """Stubbed EmbeddingProvider returning fixed-dimension deterministic vectors."""

    def __init__(self, dimension: int = 8) -> None:
        self.dimension = dimension
        self.embed_calls = 0

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        self.embed_calls += 1
        return [[float(idx + 1) / self.dimension] * self.dimension for idx, _ in enumerate(texts)]

    async def embed_query(self, query: str) -> list[float]:
        del query
        return [0.0] * self.dimension


class _StubRepository:
    """In-memory stub for IngestionRepositoryPort."""

    def __init__(self) -> None:
        self.records: dict[str, tuple[UUID, str, str]] = {}
        self.chunks_by_doc: dict[UUID, list[ChunkDraft]] = {}
        self.failed_records: dict[str, str] = {}

    async def get_by_source_path(self, source_path: str) -> tuple[UUID, str, str] | None:
        return self.records.get(source_path)

    async def upsert_document_and_replace_chunks(
        self,
        *,
        doc: ExtractedDocument,
        chunks: Sequence[ChunkDraft],
        status: str,
        error_message: str | None = None,
    ) -> UUID:
        del error_message
        existing = self.records.get(doc.source_path)
        doc_id = existing[0] if existing is not None else uuid4()
        self.records[doc.source_path] = (doc_id, doc.content_hash, status)
        self.chunks_by_doc[doc_id] = list(chunks)
        return doc_id

    async def mark_failed(
        self,
        *,
        source_path: str,
        content_hash: str,
        title: str,
        doc_format: str,
        error_message: str,
    ) -> None:
        del content_hash, title, doc_format
        self.failed_records[source_path] = error_message


def test_section_chunking_preserves_heading_and_provenance_metadata() -> None:
    document = ExtractedDocument(
        source_path="md/SE-301-clean-architecture-v2.1.md",
        content_hash="hash-v1",
        title="SE-301: Web API Engineering",
        course_code="SE-301",
        doc_version="v2.1",
        doc_format="md",
        pages=(
            ExtractedPage(
                page_number=3,
                text=(
                    "# SE-301: Web API Engineering\n\n"
                    "## 1. Learning Outcomes\n\n"
                    "Design Clean Architecture boundaries with strict typing.\n\n"
                    "### 1.1 Assessment Rubric\n\n"
                    "| Criterion | Bloom Level |\n"
                    "| --- | --- |\n"
                    "| Layer isolation | Evaluate |\n"
                ),
                confidence=0.91,
                is_ocr=True,
                low_confidence=False,
            ),
        ),
        ocr_avg_confidence=0.91,
        has_low_confidence_pages=False,
    )

    chunks = chunk_document(document, target_tokens=450, overlap_tokens=60)
    assert len(chunks) == 3

    rubric_chunk = chunks[-1]
    assert rubric_chunk.section_title == (
        "SE-301: Web API Engineering > 1. Learning Outcomes > 1.1 Assessment Rubric"
    )
    assert rubric_chunk.page_number == 3
    assert rubric_chunk.ocr_confidence == 0.91
    assert rubric_chunk.metadata["source_file"] == "md/SE-301-clean-architecture-v2.1.md"
    assert rubric_chunk.metadata["course_code"] == "SE-301"
    assert rubric_chunk.metadata["doc_version"] == "v2.1"
    assert "| Criterion | Bloom Level |" in rubric_chunk.content


def test_ingestion_skips_unchanged_hash_without_reextract_or_reembed(tmp_path: Path) -> None:
    file_path = tmp_path / "CD-201-docker-v2.0.md"
    file_path.write_text("# CD-201 Docker\n\nContainer operations.", encoding="utf-8")

    stub_doc = ExtractedDocument(
        source_path="CD-201-docker-v2.0.md",
        content_hash="ignored-replaced-by-pipeline",
        title="CD-201 Docker",
        course_code="CD-201",
        doc_version="v2.0",
        doc_format="md",
        pages=(ExtractedPage(page_number=None, text="# CD-201 Docker\n\nContainer operations."),),
    )
    extractor = _StubExtractor(stub_doc)
    embedder = _StubEmbedder(dimension=8)
    repository = _StubRepository()

    pipeline = IngestionPipeline(
        extractor=extractor,
        embedder=embedder,
        repository=repository,
    )

    first = asyncio.run(pipeline.ingest_file(file_path, root=tmp_path))
    assert first.status == "indexed"
    assert extractor.call_count == 1
    assert embedder.embed_calls == 1

    second = asyncio.run(pipeline.ingest_file(file_path, root=tmp_path))
    assert second.status == "skipped"
    assert second.document_id == first.document_id
    assert extractor.call_count == 1
    assert embedder.embed_calls == 1


def test_low_confidence_ocr_document_is_flagged_needs_review(tmp_path: Path) -> None:
    pdf_path = tmp_path / "SCAN-QA-101-memo-v1.0.pdf"
    pdf_path.write_bytes(b"%PDF-scanned")

    low_conf_doc = ExtractedDocument(
        source_path="SCAN-QA-101-memo-v1.0.pdf",
        content_hash="ignored",
        title="SCAN-QA-101 Memo",
        course_code="QA-101",
        doc_version="v1.0",
        doc_format="pdf",
        pages=(
            ExtractedPage(
                page_number=1,
                text="Low quality scanned accreditation memo text.",
                confidence=0.62,
                is_ocr=True,
                low_confidence=True,
                warnings=("Low OCR confidence (0.62 < 0.75) on page 1; flagged for human review.",),
            ),
        ),
        ocr_avg_confidence=0.62,
        has_low_confidence_pages=True,
    )
    extractor = _StubExtractor(low_conf_doc)
    embedder = _StubEmbedder(dimension=8)
    repository = _StubRepository()

    pipeline = IngestionPipeline(
        extractor=extractor,
        embedder=embedder,
        repository=repository,
    )

    result = asyncio.run(pipeline.ingest_file(pdf_path, root=tmp_path))
    assert result.status == "needs_review"
    assert result.ocr_avg_confidence == 0.62
    assert result.document_id is not None

    stored_chunks = repository.chunks_by_doc[result.document_id]
    assert len(stored_chunks) == 1
    assert stored_chunks[0].ocr_confidence == 0.62
    assert stored_chunks[0].metadata["low_confidence"] is True
    assert stored_chunks[0].metadata["warnings"]
