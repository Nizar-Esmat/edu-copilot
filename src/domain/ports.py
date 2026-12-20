"""Domain ports (interfaces) implemented by the infrastructure layer.

Protocols keep the domain decoupled from concrete vendors, databases, and
export libraries while preserving strict static typing.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any, Protocol, runtime_checkable
from uuid import UUID

from src.domain.models import Chunk, Citation, ExportFormat


@runtime_checkable
class LLMProvider(Protocol):
    """Generates text completions from a language model."""

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Return a generated completion for the given prompt."""
        ...


@runtime_checkable
class EmbeddingProvider(Protocol):
    """Produces vector embeddings for text chunks and queries."""

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a batch of texts, preserving input order."""
        ...

    async def embed_query(self, query: str) -> list[float]:
        """Embed a single search query."""
        ...


@runtime_checkable
class VectorStore(Protocol):
    """Persists and queries document chunks by vector similarity."""

    async def upsert_chunks(self, chunks: Sequence[Chunk]) -> None:
        """Insert or update embedded chunks in the store."""
        ...

    async def search(
        self,
        query_embedding: Sequence[float],
        *,
        top_k: int = 5,
        document_ids: Sequence[UUID] | None = None,
        filters: dict[str, Any] | None = None,
    ) -> list[tuple[Chunk, float]]:
        """Return the top-k matching chunks paired with similarity scores."""
        ...

    async def delete_by_document(self, document_id: UUID) -> None:
        """Remove all chunks belonging to the specified document."""
        ...


@runtime_checkable
class OCRProcessor(Protocol):
    """Extracts text content from scanned or image-based documents."""

    async def extract_text(
        self,
        source: bytes | Path,
        *,
        content_type: str,
        language: str | None = None,
    ) -> str:
        """Extract plain text from the provided document bytes or path."""
        ...


@runtime_checkable
class DocumentExporter(Protocol):
    """Renders generated content and citations into an exportable artifact."""

    async def export(
        self,
        *,
        title: str,
        content: str,
        output_format: ExportFormat,
        citations: Sequence[Citation] = (),
        output_path: Path | None = None,
    ) -> Path:
        """Write the formatted document to disk and return its path."""
        ...
