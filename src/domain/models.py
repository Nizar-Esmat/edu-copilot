"""Core domain models for edu-copilot.

These entities are pure Python dataclasses with no framework or infrastructure
dependencies so they can be shared cleanly across all architectural layers.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4


def _utc_now() -> datetime:
    return datetime.now(UTC)


class DocumentStatus(StrEnum):
    """Lifecycle state of an ingested source document."""

    PENDING = "pending"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


class AgentRunStatus(StrEnum):
    """Execution state of an agent run."""

    PENDING = "pending"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ApprovalStatus(StrEnum):
    """Decision state for a human-in-the-loop approval request."""

    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"


class ExportFormat(StrEnum):
    """Supported output formats for document exports."""

    PDF = "pdf"
    DOCX = "docx"
    MARKDOWN = "markdown"


@dataclass(slots=True)
class Document:
    """Represents a source educational document ingested into the system."""

    title: str
    source_uri: str
    content_type: str
    id: UUID = field(default_factory=uuid4)
    status: DocumentStatus = DocumentStatus.PENDING
    checksum: str | None = None
    page_count: int | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)


@dataclass(slots=True)
class Chunk:
    """A contiguous segment extracted from a Document for retrieval."""

    document_id: UUID
    content: str
    index: int
    id: UUID = field(default_factory=uuid4)
    page_number: int | None = None
    token_count: int | None = None
    embedding: list[float] | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass(frozen=True, slots=True)
class Citation:
    """A grounded reference linking generated output back to a source Chunk."""

    document_id: UUID
    chunk_id: UUID
    excerpt: str
    page_number: int | None = None
    score: float | None = None
    label: str | None = None


@dataclass(frozen=True, slots=True)
class RetrievedChunk:
    """A chunk returned by hybrid (dense + lexical RRF) retrieval with provenance scores."""

    chunk_id: UUID
    document_id: UUID
    source_path: str
    section_title: str | None
    page_number: int | None
    ocr_confidence: float | None
    content: str
    dense_score: float
    keyword_score: float
    rrf_score: float
    course_code: str | None = None
    doc_version: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AgentRun:
    """Tracks a single execution of the educational copilot agent."""

    prompt: str
    id: UUID = field(default_factory=uuid4)
    status: AgentRunStatus = AgentRunStatus.PENDING
    response: str | None = None
    citations: list[Citation] = field(default_factory=list)
    error_message: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)
    completed_at: datetime | None = None


@dataclass(slots=True)
class ApprovalRequest:
    """Represents a human-in-the-loop review gate for an agent action."""

    agent_run_id: UUID
    action: str
    summary: str
    id: UUID = field(default_factory=uuid4)
    payload: dict[str, Any] = field(default_factory=dict)
    status: ApprovalStatus = ApprovalStatus.PENDING
    reviewer: str | None = None
    decision_note: str | None = None
    created_at: datetime = field(default_factory=_utc_now)
    resolved_at: datetime | None = None
