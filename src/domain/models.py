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
    EDITED_AND_APPROVED = "edited_and_approved"


class BloomLevel(StrEnum):
    """Cognitive levels from the revised Bloom's Taxonomy."""

    REMEMBER = "remember"
    UNDERSTAND = "understand"
    APPLY = "apply"
    ANALYZE = "analyze"
    EVALUATE = "evaluate"
    CREATE = "create"


class DifficultyLevel(StrEnum):
    """Target proficiency level for a curriculum or assessment request."""

    FOUNDATIONAL = "foundational"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"


class AgentRole(StrEnum):
    """Roles participating in the D3 multi-agent curriculum workflow."""

    ORCHESTRATOR = "orchestrator"
    STANDARDS_MAPPER = "standards_mapper"
    CURRICULUM_DESIGNER = "curriculum_designer"
    ITEM_GENERATOR = "item_generator"
    VALIDATOR = "validator"
    EXPORTER = "exporter"


class ToolName(StrEnum):
    """Canonical tool identifiers registered in the D3 tool allow-list."""

    SEARCH_CORPUS = "search_corpus"
    CHECK_BLOOM_RUBRIC = "check_bloom_rubric"
    VALIDATE_ASSESSMENT_ITEMS = "validate_assessment_items"
    EXPORT_CURRICULUM_PACKAGE = "export_curriculum_package"


class ExportFormat(StrEnum):
    """Supported output formats for document exports."""

    PDF = "pdf"
    DOCX = "docx"
    MARKDOWN = "markdown"


class UserRole(StrEnum):
    """Server-enforced RBAC roles (FR-8)."""

    VIEWER = "viewer"
    LEAD_INSTRUCTOR = "lead_instructor"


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
    edited_payload: dict[str, Any] | None = None
    status: ApprovalStatus = ApprovalStatus.PENDING
    reviewer: str | None = None
    decision_note: str | None = None
    created_at: datetime = field(default_factory=_utc_now)
    resolved_at: datetime | None = None

    @property
    def is_approved(self) -> bool:
        """Return True when a human reviewer approved (with or without edits)."""
        return self.status in (ApprovalStatus.APPROVED, ApprovalStatus.EDITED_AND_APPROVED)


@dataclass(frozen=True, slots=True)
class CurriculumRequest:
    """Input contract for the D3 curriculum and assessment design workflow."""

    target_role: str
    course_code: str
    level: DifficultyLevel = DifficultyLevel.INTERMEDIATE
    num_items: int = 5
    track: str | None = None
    focus_topics: tuple[str, ...] = ()
    id: UUID = field(default_factory=uuid4)
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not self.target_role.strip():
            raise ValueError("target_role must be non-empty")
        if not self.course_code.strip():
            raise ValueError("course_code must be non-empty")
        if self.num_items < 1:
            raise ValueError("num_items must be >= 1")


@dataclass(frozen=True, slots=True)
class CompetencyGap:
    """A single competency gap identified against the target role framework."""

    competency_id: str
    title: str
    description: str
    target_bloom_level: BloomLevel
    priority: str = "high"
    rationale: str = ""
    citations: list[Citation] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class CompetencyGapReport:
    """Output contract of the Standards Mapper agent."""

    target_role: str
    course_code: str
    level: DifficultyLevel
    gaps: list[CompetencyGap]
    covered_competencies: list[str] = field(default_factory=list)
    summary: str = ""
    citations: list[Citation] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ModuleUnit:
    """A single instructional module within a curriculum outline."""

    module_number: int
    title: str
    duration_hours: float
    learning_objectives: list[str]
    bloom_levels: list[BloomLevel]
    competency_ids: list[str] = field(default_factory=list)
    topics: list[str] = field(default_factory=list)
    lab_activity: str | None = None
    citations: list[Citation] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ModuleOutline:
    """Output contract of the Curriculum Designer agent."""

    course_code: str
    target_role: str
    title: str
    level: DifficultyLevel
    total_duration_hours: float
    modules: list[ModuleUnit]
    prerequisites: list[str] = field(default_factory=list)
    citations: list[Citation] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class AssessmentItem:
    """A single multiple-choice assessment item with grounded citations."""

    item_id: str
    stem: str
    options: dict[str, str]
    correct_answer: str
    explanation: str
    bloom_level: BloomLevel
    citations: list[Citation] = field(default_factory=list)
    competency_id: str | None = None
    module_number: int | None = None
    difficulty: DifficultyLevel = DifficultyLevel.INTERMEDIATE


@dataclass(frozen=True, slots=True)
class AssessmentDraft:
    """Output contract of the Item Generator agent."""

    course_code: str
    target_role: str
    level: DifficultyLevel
    items: list[AssessmentItem]
    answer_key: dict[str, str] = field(default_factory=dict)
    citations: list[Citation] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ValidationIssue:
    """A single finding emitted by the automated item quality validator."""

    code: str
    message: str
    severity: str = "error"
    item_id: str | None = None


@dataclass(frozen=True, slots=True)
class ValidationReport:
    """Automated quality validation report for an AssessmentDraft."""

    passed: bool
    total_items: int
    valid_items: int
    issues: list[ValidationIssue] = field(default_factory=list)
    bloom_distribution: dict[str, int] = field(default_factory=dict)
    checked_at: datetime = field(default_factory=_utc_now)
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class AgentStepTrace:
    """Inspectable execution trace for one step within an agent run."""

    run_id: UUID
    step_index: int
    agent_role: AgentRole
    action: str
    status: str
    id: UUID = field(default_factory=uuid4)
    tool_calls: list[str] = field(default_factory=list)
    input_summary: str | None = None
    output_summary: str | None = None
    latency_ms: float | None = None
    token_usage: dict[str, int] = field(default_factory=dict)
    error_message: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)


@dataclass(slots=True)
class User:
    """Authenticated user account for server-enforced RBAC (FR-8)."""

    email: str
    full_name: str
    role: UserRole
    password_hash: str
    id: UUID = field(default_factory=uuid4)
    is_active: bool = True
    created_at: datetime = field(default_factory=_utc_now)


@dataclass(slots=True)
class ChatSession:
    """Persistent conversation/workflow session owned by a user (FR-7)."""

    user_id: UUID
    title: str
    id: UUID = field(default_factory=uuid4)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
    updated_at: datetime = field(default_factory=_utc_now)


@dataclass(slots=True)
class SessionMessage:
    """A single Q/A or workflow turn stored inside a ``ChatSession`` (FR-7)."""

    session_id: UUID
    role: str
    content: str
    id: UUID = field(default_factory=uuid4)
    run_id: UUID | None = None
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=_utc_now)
