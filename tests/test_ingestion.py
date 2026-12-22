"""Unit tests for the staged, idempotent ingestion pipeline and API endpoint."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from pathlib import Path
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
from src.application.auth import AuthService, InMemoryAuthStore, seed_demo_accounts
from src.application.ingestion import (
    ChunkDraft,
    ExtractedDocument,
    ExtractedPage,
    IngestionPipeline,
    chunk_document,
    parse_document_metadata,
)
from src.infrastructure.api.main import create_app
from src.infrastructure.ingestion import CorpusFileExtractor
from src.infrastructure.llm import HashEmbeddingProvider


class _InMemoryIngestionRepo:
    def __init__(self) -> None:
        self.docs: dict[str, tuple[UUID, str, str]] = {}
        self.chunks: dict[UUID, list[ChunkDraft]] = {}
        self.failures: dict[str, str] = {}

    async def get_by_source_path(self, source_path: str) -> tuple[UUID, str, str] | None:
        return self.docs.get(source_path)

    async def upsert_document_and_replace_chunks(
        self,
        *,
        doc: ExtractedDocument,
        chunks: Sequence[ChunkDraft],
        status: str,
        error_message: str | None = None,
    ) -> UUID:
        del error_message
        existing = self.docs.get(doc.source_path)
        doc_id = existing[0] if existing is not None else uuid4()
        self.docs[doc.source_path] = (doc_id, doc.content_hash, status)
        self.chunks[doc_id] = list(chunks)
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
        self.failures[source_path] = error_message


class _CountingEmbedder(HashEmbeddingProvider):
    def __init__(self, *, dimension: int = 32) -> None:
        super().__init__(dimension=dimension)
        self.calls = 0

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        self.calls += 1
        return await super().embed_texts(texts)


def test_parse_document_metadata_extracts_course_code_and_version() -> None:
    path = Path("SE-301-web-api-engineering-and-clean-architecture-v2.1.md")
    text = "# SE-301: Web API Engineering and Clean Architecture (v2.1)\n\n**Version:** v2.1\n"
    title, course_code, doc_version = parse_document_metadata(path, text)

    assert title == "SE-301: Web API Engineering and Clean Architecture (v2.1)"
    assert course_code == "SE-301"
    assert doc_version == "v2.1"


def test_chunk_document_preserves_metadata_and_repeats_oversized_table_headers() -> None:
    header = "| Competency ID | Statement | Level |\n| --- | --- | --- |"
    rows = "\n".join(
        f"| `SE-C{i}` | Observable engineering competency statement number {i} | Evaluate |"
        for i in range(1, 30)
    )
    doc = ExtractedDocument(
        source_path="md/SE-301.md",
        content_hash="abc123",
        title="SE-301",
        course_code="SE-301",
        doc_version="v2.1",
        doc_format="md",
        pages=(
            ExtractedPage(
                page_number=2,
                text=f"# SE-301\n\n## Competency Matrix\n\n{header}\n{rows}",
                confidence=0.68,
                is_ocr=True,
                low_confidence=True,
                warnings=("Low OCR confidence",),
            ),
        ),
        ocr_avg_confidence=0.68,
        has_low_confidence_pages=True,
    )

    chunks = chunk_document(doc, target_tokens=160, overlap_tokens=30)
    assert len(chunks) >= 2
    for chunk in chunks:
        assert chunk.section_title is not None
        assert chunk.page_number == 2
        assert chunk.ocr_confidence == 0.68
        assert chunk.metadata["course_code"] == "SE-301"
        assert chunk.metadata["doc_version"] == "v2.1"
        assert chunk.metadata["low_confidence"] is True

    table_chunks = [chunk for chunk in chunks if "`SE-C" in chunk.content]
    assert len(table_chunks) >= 2
    for table_chunk in table_chunks:
        assert "| Competency ID | Statement | Level |" in table_chunk.content


def test_ingestion_pipeline_is_idempotent_and_reindexes_on_change(tmp_path: Path) -> None:
    doc_path = tmp_path / "SE-301-clean-arch-v2.1.md"
    doc_path.write_text(
        "# SE-301: Clean Architecture\n\n**Version:** v2.1\n\n## Scope\n\nInitial content.\n",
        encoding="utf-8",
    )

    repo = _InMemoryIngestionRepo()
    embedder = _CountingEmbedder(dimension=32)
    pipeline = IngestionPipeline(
        extractor=CorpusFileExtractor(),
        embedder=embedder,
        repository=repo,
    )

    first = asyncio.run(pipeline.ingest_file(doc_path, root=tmp_path))
    assert first.status == "indexed"
    assert first.chunk_count >= 1
    assert embedder.calls == 1

    # Unchanged file must be skipped without re-embedding.
    second = asyncio.run(pipeline.ingest_file(doc_path, root=tmp_path))
    assert second.status == "skipped"
    assert second.document_id == first.document_id
    assert embedder.calls == 1

    # Modified file must re-index and replace old chunks atomically.
    doc_path.write_text(
        "# SE-301: Clean Architecture\n\n**Version:** v2.2\n\n## Scope\n\nUpdated content.\n",
        encoding="utf-8",
    )
    third = asyncio.run(pipeline.ingest_file(doc_path, root=tmp_path))
    assert third.status == "indexed"
    assert third.document_id == first.document_id
    assert third.content_hash != first.content_hash
    assert embedder.calls == 2


def test_ingestion_pipeline_marks_low_confidence_scans_as_needs_review(tmp_path: Path) -> None:
    sample_pdf = tmp_path / "SCAN-SE-301-v1.0.pdf"
    sample_pdf.write_bytes(b"%PDF-fake")

    class _LowConfExtractor:
        async def extract(self, path: Path) -> ExtractedDocument:
            del path
            return ExtractedDocument(
                source_path="SCAN-SE-301-v1.0.pdf",
                content_hash="deadbeef",
                title="SCAN-SE-301",
                course_code="SE-301",
                doc_version="v1.0",
                doc_format="pdf",
                pages=(
                    ExtractedPage(
                        page_number=1,
                        text="Blurry OCR text",
                        confidence=0.52,
                        is_ocr=True,
                        low_confidence=True,
                        warnings=("Low OCR confidence",),
                    ),
                ),
                ocr_avg_confidence=0.52,
                has_low_confidence_pages=True,
            )

    repo = _InMemoryIngestionRepo()
    pipeline = IngestionPipeline(
        extractor=_LowConfExtractor(),
        embedder=HashEmbeddingProvider(dimension=32),
        repository=repo,
    )

    result = asyncio.run(pipeline.ingest_file(sample_pdf, root=tmp_path))
    assert result.status == "needs_review"
    assert result.ocr_avg_confidence == 0.52


def test_ingest_api_endpoint_returns_statuses_and_handles_missing_path(tmp_path: Path) -> None:
    doc_path = tmp_path / "QA-101-rubric-v1.0.md"
    doc_path.write_text("# QA-101 Rubric\n\n**Version:** v1.0\n\nContent.\n", encoding="utf-8")

    repo = _InMemoryIngestionRepo()
    pipeline = IngestionPipeline(
        extractor=CorpusFileExtractor(),
        embedder=HashEmbeddingProvider(dimension=32),
        repository=repo,
    )
    auth_store = InMemoryAuthStore()
    instructor, _viewer = seed_demo_accounts(
        auth_store,
        instructor_password="test-inst-password",
        viewer_password="test-viewer-password",
    )
    auth_service = AuthService(auth_store, secret_key="test-secret-key")
    headers = {"Authorization": f"Bearer {auth_service.issue_token_for(instructor)}"}

    app = create_app(
        ingestion_pipeline_factory=lambda: pipeline,
        auth_service=auth_service,
    )
    client = TestClient(app)

    missing = client.post(
        "/api/v1/ingest",
        json={"path": str(tmp_path / "does-not-exist")},
        headers=headers,
    )
    assert missing.status_code == 404

    first = client.post("/api/v1/ingest", json={"path": str(tmp_path)}, headers=headers)
    assert first.status_code == 200
    payload = first.json()
    assert payload["indexed"] == 1
    assert payload["skipped"] == 0
    assert payload["results"][0]["status"] == "indexed"

    second = client.post("/api/v1/ingest", json={"path": str(tmp_path)}, headers=headers)
    assert second.status_code == 200
    assert second.json()["skipped"] == 1
