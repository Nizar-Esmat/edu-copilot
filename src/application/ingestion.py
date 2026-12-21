"""Separable, idempotent document ingestion pipeline.

Pipeline stages:
    extract -> clean -> chunk -> embed -> index

This module lives in the application layer and intentionally avoids any
database, HTTP, OCR, or LLM SDK imports.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol
from uuid import UUID

from src.domain.ports import EmbeddingProvider

SUPPORTED_EXTENSIONS = frozenset({".md", ".txt", ".pdf"})

_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*$")
_TABLE_SEP_RE = re.compile(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*:?-+:?\s*\|?\s*$")
_COURSE_CODE_RE = re.compile(r"\b([A-Z]{2,4}-\d{3})\b")
_VERSION_FIELD_RE = re.compile(r"^\*\*Version:\*\*\s*(v?\d+(?:\.\d+)*)\b", re.MULTILINE)
_VERSION_FILENAME_RE = re.compile(r"(v\d+(?:\.\d+)*)$", re.IGNORECASE)
_TOKEN_SPLIT_RE = re.compile(r"\S+")


@dataclass(frozen=True, slots=True)
class ExtractedPage:
    """Extracted text and provenance metadata for one logical or physical page."""

    page_number: int | None
    text: str
    confidence: float = 1.0
    is_ocr: bool = False
    low_confidence: bool = False
    warnings: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ExtractedDocument:
    """Output of the extract stage (and input/output of clean)."""

    source_path: str
    content_hash: str
    title: str
    course_code: str | None
    doc_version: str | None
    doc_format: str
    pages: tuple[ExtractedPage, ...]
    ocr_avg_confidence: float | None = None
    has_low_confidence_pages: bool = False


@dataclass(slots=True)
class ChunkDraft:
    """A chunk produced by structure-aware splitting prior to persistence."""

    chunk_index: int
    section_title: str | None
    page_number: int | None
    ocr_confidence: float | None
    content: str
    token_count: int
    embedding: list[float] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class IngestionDocumentResult:
    """Outcome summary for a single ingested file."""

    source_path: str
    status: str  # indexed | skipped | needs_review | failed
    document_id: UUID | None = None
    chunk_count: int = 0
    ocr_avg_confidence: float | None = None
    content_hash: str | None = None
    error_message: str | None = None


@dataclass(slots=True)
class IngestionReport:
    """Aggregated outcome across all files processed in an ingestion run."""

    results: list[IngestionDocumentResult] = field(default_factory=list)

    @property
    def indexed_count(self) -> int:
        return sum(1 for item in self.results if item.status == "indexed")

    @property
    def skipped_count(self) -> int:
        return sum(1 for item in self.results if item.status == "skipped")

    @property
    def needs_review_count(self) -> int:
        return sum(1 for item in self.results if item.status == "needs_review")

    @property
    def failed_count(self) -> int:
        return sum(1 for item in self.results if item.status == "failed")


class DocumentExtractorPort(Protocol):
    """Extracts structured page text and metadata from a corpus file."""

    async def extract(self, path: Path) -> ExtractedDocument:
        """Read and extract text content and OCR metadata from ``path``."""
        ...


class IngestionRepositoryPort(Protocol):
    """Persists documents and atomically replaces their chunks."""

    async def get_by_source_path(self, source_path: str) -> tuple[UUID, str, str] | None:
        """Return ``(id, content_hash, status)`` if ``source_path`` is already stored."""
        ...

    async def upsert_document_and_replace_chunks(
        self,
        *,
        doc: ExtractedDocument,
        chunks: Sequence[ChunkDraft],
        status: str,
        error_message: str | None = None,
    ) -> UUID:
        """Atomically upsert the document record and replace all associated chunks."""
        ...

    async def mark_failed(
        self,
        *,
        source_path: str,
        content_hash: str,
        title: str,
        doc_format: str,
        error_message: str,
    ) -> None:
        """Record a failed ingestion attempt for observability and retry."""
        ...


def compute_sha256(path: Path) -> str:
    """Compute the SHA-256 hex digest of a file."""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(65536), b""):
            digest.update(block)
    return digest.hexdigest()


def normalize_source_path(path: Path, *, root: Path | None = None) -> str:
    """Return a stable POSIX-style source path string for idempotent lookups."""
    if root is not None:
        try:
            return path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            pass
    try:
        return path.resolve().relative_to(Path.cwd().resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def parse_document_metadata(path: Path, text: str) -> tuple[str, str | None, str | None]:
    """Infer ``(title, course_code, doc_version)`` from filename and leading text."""
    stem = path.stem

    title: str | None = None
    for line in text.splitlines()[:25]:
        match = _HEADING_RE.match(line)
        if match and len(match.group(1)) == 1:
            title = match.group(2).strip()
            break
    if not title:
        title = stem.replace("-", " ").replace("_", " ").strip()

    course_match = _COURSE_CODE_RE.search(stem) or _COURSE_CODE_RE.search(title)
    course_code = course_match.group(1) if course_match else None

    version_match = _VERSION_FIELD_RE.search(text[:2000])
    if version_match:
        raw_version = version_match.group(1)
        doc_version = raw_version if raw_version.lower().startswith("v") else f"v{raw_version}"
    else:
        file_ver_match = _VERSION_FILENAME_RE.search(stem)
        doc_version = file_ver_match.group(1).lower() if file_ver_match else None

    return title, course_code, doc_version


def estimate_tokens(text: str) -> int:
    """Approximate BPE token count deterministically without external tokenizer deps."""
    words = _TOKEN_SPLIT_RE.findall(text)
    if not words:
        return 0
    return max(1, int(math.ceil(len(words) * 1.3)))


def clean_text(text: str) -> str:
    """Normalize line endings, strip trailing spaces, and collapse excess blank lines."""
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.rstrip() for line in normalized.split("\n")]
    collapsed: list[str] = []
    blank_run = 0
    for line in lines:
        if not line.strip():
            blank_run += 1
            if blank_run <= 1:
                collapsed.append("")
        else:
            blank_run = 0
            collapsed.append(line)
    return "\n".join(collapsed).strip()


def clean_document(doc: ExtractedDocument) -> ExtractedDocument:
    """Apply ``clean_text`` across every page of an extracted document."""
    cleaned_pages = tuple(
        ExtractedPage(
            page_number=page.page_number,
            text=clean_text(page.text),
            confidence=page.confidence,
            is_ocr=page.is_ocr,
            low_confidence=page.low_confidence,
            warnings=page.warnings,
            metadata=dict(page.metadata),
        )
        for page in doc.pages
    )
    return ExtractedDocument(
        source_path=doc.source_path,
        content_hash=doc.content_hash,
        title=doc.title,
        course_code=doc.course_code,
        doc_version=doc.doc_version,
        doc_format=doc.doc_format,
        pages=cleaned_pages,
        ocr_avg_confidence=doc.ocr_avg_confidence,
        has_low_confidence_pages=doc.has_low_confidence_pages,
    )


def _split_markdown_blocks(text: str) -> list[tuple[str, str]]:
    """Split text into ``(kind, content)`` blocks: ``heading``, ``table``, or ``text``."""
    lines = text.split("\n")
    blocks: list[tuple[str, str]] = []
    idx = 0

    while idx < len(lines):
        line = lines[idx]
        if not line.strip():
            idx += 1
            continue

        if _HEADING_RE.match(line):
            blocks.append(("heading", line.strip()))
            idx += 1
            continue

        # Detect Markdown table: header row + separator row.
        if (
            idx + 1 < len(lines)
            and "|" in line
            and _TABLE_SEP_RE.match(lines[idx + 1])
        ):
            table_lines = [line, lines[idx + 1]]
            idx += 2
            while idx < len(lines) and lines[idx].strip() and "|" in lines[idx]:
                table_lines.append(lines[idx])
                idx += 1
            blocks.append(("table", "\n".join(table_lines)))
            continue

        para_lines = [line]
        idx += 1
        while idx < len(lines):
            nxt = lines[idx]
            if not nxt.strip():
                break
            if _HEADING_RE.match(nxt):
                break
            if (
                idx + 1 < len(lines)
                and "|" in nxt
                and _TABLE_SEP_RE.match(lines[idx + 1])
            ):
                break
            para_lines.append(nxt)
            idx += 1
        blocks.append(("text", "\n".join(para_lines)))

    return blocks


def _split_oversized_table(table_text: str, *, target_tokens: int) -> list[str]:
    """Split a table on row boundaries while repeating the header on every chunk."""
    lines = table_text.split("\n")
    if len(lines) <= 2 or estimate_tokens(table_text) <= target_tokens:
        return [table_text]

    header = lines[:2]
    data_rows = lines[2:]
    header_tokens = estimate_tokens("\n".join(header))

    chunks: list[str] = []
    current_rows: list[str] = []
    current_tokens = header_tokens

    for row in data_rows:
        row_tokens = estimate_tokens(row)
        if current_rows and current_tokens + row_tokens > target_tokens:
            chunks.append("\n".join(header + current_rows))
            current_rows = [row]
            current_tokens = header_tokens + row_tokens
        else:
            current_rows.append(row)
            current_tokens += row_tokens

    if current_rows:
        chunks.append("\n".join(header + current_rows))
    return chunks


def _tail_overlap_text(text: str, *, overlap_tokens: int) -> str:
    """Return approximately the last ``overlap_tokens`` words from ``text``."""
    if overlap_tokens <= 0:
        return ""
    words = text.split()
    max_words = max(1, int(round(overlap_tokens / 1.3)))
    if len(words) <= max_words:
        return text
    return " ".join(words[-max_words:])


def _split_oversized_text(
    text: str,
    *,
    target_tokens: int,
    overlap_tokens: int,
) -> list[str]:
    """Split a single long text block into overlapping segments."""
    if estimate_tokens(text) <= target_tokens:
        return [text]

    words = text.split()
    target_words = max(10, int(round(target_tokens / 1.3)))
    overlap_words = max(0, min(target_words - 1, int(round(overlap_tokens / 1.3))))
    step = max(1, target_words - overlap_words)

    segments: list[str] = []
    start = 0
    while start < len(words):
        end = min(len(words), start + target_words)
        segments.append(" ".join(words[start:end]))
        if end >= len(words):
            break
        start += step
    return segments


def chunk_document(
    doc: ExtractedDocument,
    *,
    target_tokens: int = 450,
    overlap_tokens: int = 60,
) -> list[ChunkDraft]:
    """Structure-aware section chunking aligned with ADR-002.

    Splits on Markdown headings, keeps tables intact whenever possible (repeating
    table headers if a table exceeds ``target_tokens``), and applies overlapping
    continuation windows when a section spans multiple chunks.
    """
    if target_tokens <= 0:
        raise ValueError(f"target_tokens must be positive, got {target_tokens}")
    if overlap_tokens < 0 or overlap_tokens >= target_tokens:
        raise ValueError(
            f"overlap_tokens must be in [0, target_tokens), got {overlap_tokens}"
        )

    heading_stack: list[tuple[int, str]] = []
    chunks: list[ChunkDraft] = []

    def _current_section() -> str | None:
        if not heading_stack:
            return None
        return " > ".join(item[1] for item in heading_stack)

    def _make_chunk(
        *,
        content: str,
        section_title: str | None,
        page: ExtractedPage,
    ) -> ChunkDraft:
        chunk_index = len(chunks)
        meta: dict[str, Any] = {
            "source_file": doc.source_path,
            "section_title": section_title,
            "page_number": page.page_number,
            "course_code": doc.course_code,
            "doc_version": doc.doc_version,
            "is_ocr": page.is_ocr,
            "low_confidence": page.low_confidence,
        }
        if page.is_ocr:
            meta["ocr_confidence"] = page.confidence
        if page.warnings:
            meta["warnings"] = list(page.warnings)

        return ChunkDraft(
            chunk_index=chunk_index,
            section_title=section_title,
            page_number=page.page_number,
            ocr_confidence=page.confidence if page.is_ocr else None,
            content=content,
            token_count=estimate_tokens(content),
            metadata=meta,
        )

    for page in doc.pages:
        if not page.text.strip():
            continue

        blocks = _split_markdown_blocks(page.text)
        buffer_parts: list[str] = []
        buffer_tokens = 0
        buffer_section = _current_section()

        def _flush(
            *,
            carry_overlap: bool,
            next_section: str | None,
            current_page: ExtractedPage = page,
        ) -> None:
            nonlocal buffer_parts, buffer_tokens, buffer_section
            if not buffer_parts:
                buffer_section = next_section
                return
            combined = "\n\n".join(buffer_parts).strip()
            if combined:
                chunks.append(
                    _make_chunk(
                        content=combined,
                        section_title=buffer_section,
                        page=current_page,
                    )
                )
            if carry_overlap and overlap_tokens > 0:
                overlap = _tail_overlap_text(combined, overlap_tokens=overlap_tokens)
                buffer_parts = [overlap] if overlap else []
                buffer_tokens = estimate_tokens(overlap)
            else:
                buffer_parts = []
                buffer_tokens = 0
            buffer_section = next_section

        for kind, content in blocks:
            if kind == "heading":
                match = _HEADING_RE.match(content)
                if match:
                    level = len(match.group(1))
                    heading_text = match.group(2).strip()
                    while heading_stack and heading_stack[-1][0] >= level:
                        heading_stack.pop()
                    heading_stack.append((level, heading_text))
                new_section = _current_section()
                _flush(carry_overlap=False, next_section=new_section)
                buffer_parts.append(content)
                buffer_tokens = estimate_tokens(content)
                buffer_section = new_section
                continue

            if kind == "table":
                table_segments = _split_oversized_table(content, target_tokens=target_tokens)
                for seg in table_segments:
                    seg_tokens = estimate_tokens(seg)
                    if buffer_parts and buffer_tokens + seg_tokens > target_tokens:
                        _flush(carry_overlap=False, next_section=_current_section())
                    if not buffer_parts:
                        buffer_section = _current_section()
                    buffer_parts.append(seg)
                    buffer_tokens += seg_tokens
                continue

            text_segments = _split_oversized_text(
                content,
                target_tokens=target_tokens,
                overlap_tokens=overlap_tokens,
            )
            for seg in text_segments:
                seg_tokens = estimate_tokens(seg)
                if buffer_parts and buffer_tokens + seg_tokens > target_tokens:
                    _flush(carry_overlap=True, next_section=_current_section())
                if not buffer_parts:
                    buffer_section = _current_section()
                buffer_parts.append(seg)
                buffer_tokens += seg_tokens

        _flush(carry_overlap=False, next_section=_current_section())

    return chunks


def discover_corpus_files(target: Path) -> list[Path]:
    """Return sorted supported files under a file or directory path."""
    if not target.exists():
        raise FileNotFoundError(f"Ingestion target does not exist: {target}")
    if target.is_file():
        return [target] if target.suffix.lower() in SUPPORTED_EXTENSIONS else []
    return sorted(
        path
        for path in target.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    )


class IngestionPipeline:
    """Orchestrates the separable ``extract -> clean -> chunk -> embed -> index`` pipeline."""

    def __init__(
        self,
        *,
        extractor: DocumentExtractorPort,
        embedder: EmbeddingProvider,
        repository: IngestionRepositoryPort,
        target_tokens: int = 450,
        overlap_tokens: int = 60,
    ) -> None:
        self.extractor = extractor
        self.embedder = embedder
        self.repository = repository
        self.target_tokens = target_tokens
        self.overlap_tokens = overlap_tokens

    async def extract(self, path: Path) -> ExtractedDocument:
        """Stage 1: extract raw pages and metadata from a source file."""
        return await self.extractor.extract(path)

    def clean(self, doc: ExtractedDocument) -> ExtractedDocument:
        """Stage 2: normalize whitespace and line breaks while preserving provenance."""
        return clean_document(doc)

    def chunk(self, doc: ExtractedDocument) -> list[ChunkDraft]:
        """Stage 3: split document into structure-aware section chunks."""
        return chunk_document(
            doc,
            target_tokens=self.target_tokens,
            overlap_tokens=self.overlap_tokens,
        )

    async def embed(self, chunks: Sequence[ChunkDraft]) -> list[ChunkDraft]:
        """Stage 4: attach vector embeddings to each chunk."""
        if not chunks:
            return []
        vectors = await self.embedder.embed_texts([chunk.content for chunk in chunks])
        for chunk, vector in zip(chunks, vectors, strict=True):
            chunk.embedding = vector
        return list(chunks)

    async def index(
        self,
        doc: ExtractedDocument,
        chunks: Sequence[ChunkDraft],
        *,
        status: str,
    ) -> UUID:
        """Stage 5: atomically upsert document and replace chunks in the store."""
        return await self.repository.upsert_document_and_replace_chunks(
            doc=doc,
            chunks=chunks,
            status=status,
        )

    async def ingest_file(
        self,
        path: Path,
        *,
        root: Path | None = None,
        force: bool = False,
    ) -> IngestionDocumentResult:
        """Ingest a single file idempotently, skipping unchanged indexed documents."""
        source_key = normalize_source_path(path, root=root)
        content_hash = ""
        try:
            content_hash = compute_sha256(path)
            existing = await self.repository.get_by_source_path(source_key)
            if (
                not force
                and existing is not None
                and existing[1] == content_hash
                and existing[2] in {"indexed", "needs_review"}
            ):
                return IngestionDocumentResult(
                    source_path=source_key,
                    status="skipped",
                    document_id=existing[0],
                    content_hash=content_hash,
                )

            extracted = await self.extract(path)
            normalized_doc = ExtractedDocument(
                source_path=source_key,
                content_hash=content_hash,
                title=extracted.title,
                course_code=extracted.course_code,
                doc_version=extracted.doc_version,
                doc_format=extracted.doc_format,
                pages=extracted.pages,
                ocr_avg_confidence=extracted.ocr_avg_confidence,
                has_low_confidence_pages=extracted.has_low_confidence_pages,
            )
            cleaned = self.clean(normalized_doc)
            chunks = self.chunk(cleaned)
            embedded_chunks = await self.embed(chunks)

            final_status = "needs_review" if cleaned.has_low_confidence_pages else "indexed"
            document_id = await self.index(cleaned, embedded_chunks, status=final_status)
            return IngestionDocumentResult(
                source_path=source_key,
                status=final_status,
                document_id=document_id,
                chunk_count=len(embedded_chunks),
                ocr_avg_confidence=cleaned.ocr_avg_confidence,
                content_hash=content_hash,
            )
        except Exception as exc:
            error_message = str(exc)
            try:
                await self.repository.mark_failed(
                    source_path=source_key,
                    content_hash=content_hash or "unknown",
                    title=path.stem,
                    doc_format=path.suffix.lstrip(".").lower() or "unknown",
                    error_message=error_message,
                )
            except Exception:
                # Preserve the original ingestion failure if error persistence also fails.
                pass
            return IngestionDocumentResult(
                source_path=source_key,
                status="failed",
                content_hash=content_hash or None,
                error_message=error_message,
            )

    async def ingest_path(self, target: Path, *, force: bool = False) -> IngestionReport:
        """Ingest all supported files under ``target`` (file or directory)."""
        files = discover_corpus_files(target)
        report = IngestionReport()
        root = target if target.is_dir() else target.parent
        for file_path in files:
            report.results.append(await self.ingest_file(file_path, root=root, force=force))
        return report
