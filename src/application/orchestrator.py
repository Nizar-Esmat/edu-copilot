"""Stateful D3 pipeline orchestrator with FR-5 guardrails and approval gating."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field, fields, is_dataclass
from datetime import UTC, datetime
from enum import Enum
from typing import Any, Protocol, TypeVar
from uuid import UUID

from src.application.agents import (
    CurriculumDesignerAgent,
    ItemGeneratorAgent,
    StandardsMapperAgent,
)
from src.application.approval_gate import ApprovalStore
from src.application.rag_qa import GroundedQAService
from src.domain.errors import (
    ApprovalRequiredError,
    ExternalProviderError,
    ToolNotAllowedError,
)
from src.domain.models import (
    AgentRole,
    AgentRun,
    AgentRunStatus,
    AgentStepTrace,
    ApprovalRequest,
    AssessmentDraft,
    CompetencyGapReport,
    CurriculumRequest,
    ModuleOutline,
    ToolName,
    ValidationReport,
)

T = TypeVar("T")

_NON_RETRYABLE_ERRORS = (ToolNotAllowedError, ApprovalRequiredError)
_RETRYABLE_ERRORS = (
    TimeoutError,
    ExternalProviderError,
    OSError,
    ConnectionError,
    RuntimeError,
)


@dataclass(frozen=True, slots=True)
class OrchestratorConfig:
    """Runtime guardrails for the D3 multi-agent pipeline (FR-5)."""

    max_iterations: int = 5
    step_timeout_seconds: float = 30.0
    max_retries: int = 2
    retry_base_delay_seconds: float = 0.05
    retry_backoff_factor: float = 2.0
    enable_rag_fallback: bool = True


@dataclass(slots=True)
class WorkflowSnapshot:
    """Inspectable full state of a D3 workflow run keyed by ``run.id``."""

    run: AgentRun
    request: CurriculumRequest
    gap_report: CompetencyGapReport | None = None
    module_outline: ModuleOutline | None = None
    assessment_draft: AssessmentDraft | None = None
    validation_report: ValidationReport | None = None
    step_traces: list[AgentStepTrace] = field(default_factory=list)
    approval_request: ApprovalRequest | None = None
    degraded: bool = False


class WorkflowStore(ApprovalStore, Protocol):
    """Extended persistence port for full D3 workflow snapshots."""

    def save_snapshot(self, snapshot: WorkflowSnapshot) -> None:
        """Persist a workflow snapshot."""
        ...

    def get_snapshot(self, run_id: UUID) -> WorkflowSnapshot | None:
        """Return a workflow snapshot by run ID, or None if missing."""
        ...


class InMemoryWorkflowStore:
    """Thread-safe-enough in-memory store for unit tests and local API runs."""

    def __init__(self) -> None:
        self._runs: dict[UUID, AgentRun] = {}
        self._approvals: dict[UUID, ApprovalRequest] = {}
        self._snapshots: dict[UUID, WorkflowSnapshot] = {}

    def save_run(self, run: AgentRun) -> None:
        self._runs[run.id] = run
        snapshot = self._snapshots.get(run.id)
        if snapshot is not None:
            snapshot.run = run

    def get_run(self, run_id: UUID) -> AgentRun | None:
        return self._runs.get(run_id)

    def save_approval(self, approval: ApprovalRequest) -> None:
        self._approvals[approval.id] = approval
        snapshot = self._snapshots.get(approval.agent_run_id)
        if snapshot is not None:
            snapshot.approval_request = approval

    def get_approval(self, approval_id: UUID) -> ApprovalRequest | None:
        return self._approvals.get(approval_id)

    def save_snapshot(self, snapshot: WorkflowSnapshot) -> None:
        self._snapshots[snapshot.run.id] = snapshot
        self._runs[snapshot.run.id] = snapshot.run
        if snapshot.approval_request is not None:
            self._approvals[snapshot.approval_request.id] = snapshot.approval_request

    def get_snapshot(self, run_id: UUID) -> WorkflowSnapshot | None:
        return self._snapshots.get(run_id)


def serialize_value(value: Any) -> Any:
    """Convert domain dataclasses, enums, UUIDs, and datetimes into JSON-safe values."""
    if is_dataclass(value) and not isinstance(value, type):
        return {f.name: serialize_value(getattr(value, f.name)) for f in fields(value)}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, UUID):
        return str(value)
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, list | tuple):
        return [serialize_value(item) for item in value]
    if isinstance(value, dict):
        return {str(k): serialize_value(v) for k, v in value.items()}
    return value


def _extract_chunk_ids(*artifacts: Any) -> list[str]:
    """Collect unique cited chunk IDs from one or more D3 artifacts."""
    seen: set[str] = set()
    ordered: list[str] = []
    for artifact in artifacts:
        if artifact is None:
            continue
        citations = getattr(artifact, "citations", ())
        for citation in citations:
            cid = str(citation.chunk_id)
            if cid not in seen:
                seen.add(cid)
                ordered.append(cid)
    return ordered


class D3WorkflowOrchestrator:
    """Deterministic pipeline orchestrator for the D3 workflow.

    Sequence:
    Standards Mapper -> Curriculum Designer -> Item Generator (+ validation)
    -> Pause at Lead Instructor Approval Gate.
    """

    def __init__(
        self,
        *,
        standards_mapper: StandardsMapperAgent,
        curriculum_designer: CurriculumDesignerAgent,
        item_generator: ItemGeneratorAgent,
        store: WorkflowStore,
        qa_fallback: GroundedQAService | None = None,
        config: OrchestratorConfig | None = None,
    ) -> None:
        self._standards_mapper = standards_mapper
        self._curriculum_designer = curriculum_designer
        self._item_generator = item_generator
        self._store = store
        self._qa_fallback = qa_fallback
        self._config = config or OrchestratorConfig()

    async def run(self, request: CurriculumRequest) -> WorkflowSnapshot:
        """Execute the guarded D3 workflow and pause at the Lead Instructor gate."""
        prompt = (
            f"Design D3 curriculum and assessment for role '{request.target_role}' "
            f"(course={request.course_code}, level={request.level.value}, "
            f"num_items={request.num_items})."
        )
        run = AgentRun(
            prompt=prompt,
            status=AgentRunStatus.RUNNING,
            metadata={
                "target_role": request.target_role,
                "course_code": request.course_code,
                "level": request.level.value,
                "num_items": request.num_items,
                "export_unlocked": False,
            },
        )
        snapshot = WorkflowSnapshot(run=run, request=request)
        self._store.save_snapshot(snapshot)

        iterations = 0

        # Step 0: Standards Mapper
        iterations += 1
        if iterations > self._config.max_iterations:
            return await self._degrade_or_fail(
                snapshot,
                reason=f"max_iterations ({self._config.max_iterations}) exceeded.",
            )
        try:
            gap_report, mapper_trace = await self._execute_with_guards(
                lambda: self._standards_mapper.run(
                    request,
                    run_id=run.id,
                    step_index=0,
                ),
                run_id=run.id,
                step_index=0,
                agent_role=AgentRole.STANDARDS_MAPPER,
                action="map_competency_gaps",
            )
            mapper_trace.metadata["chunk_ids"] = _extract_chunk_ids(gap_report)
            snapshot.gap_report = gap_report
            snapshot.step_traces.append(mapper_trace)
            self._store.save_snapshot(snapshot)
        except Exception as exc:
            snapshot.step_traces.append(
                self._failed_trace(
                    run_id=run.id,
                    step_index=0,
                    agent_role=AgentRole.STANDARDS_MAPPER,
                    action="map_competency_gaps",
                    error=exc,
                )
            )
            return await self._degrade_or_fail(
                snapshot,
                reason=f"Standards Mapper failed: {self._format_error(exc)}",
            )

        # Step 1: Curriculum Designer
        iterations += 1
        if iterations > self._config.max_iterations:
            return await self._degrade_or_fail(
                snapshot,
                reason=f"max_iterations ({self._config.max_iterations}) exceeded.",
            )
        try:
            module_outline, designer_trace = await self._execute_with_guards(
                lambda: self._curriculum_designer.run(
                    request,
                    gap_report,
                    run_id=run.id,
                    step_index=1,
                ),
                run_id=run.id,
                step_index=1,
                agent_role=AgentRole.CURRICULUM_DESIGNER,
                action="design_module_outline",
            )
            designer_trace.metadata["chunk_ids"] = _extract_chunk_ids(module_outline)
            snapshot.module_outline = module_outline
            snapshot.step_traces.append(designer_trace)
            self._store.save_snapshot(snapshot)
        except Exception as exc:
            snapshot.step_traces.append(
                self._failed_trace(
                    run_id=run.id,
                    step_index=1,
                    agent_role=AgentRole.CURRICULUM_DESIGNER,
                    action="design_module_outline",
                    error=exc,
                )
            )
            return await self._degrade_or_fail(
                snapshot,
                reason=f"Curriculum Designer failed: {self._format_error(exc)}",
            )

        # Step 2: Item Generator + Automated Validation Pass
        iterations += 1
        if iterations > self._config.max_iterations:
            return await self._degrade_or_fail(
                snapshot,
                reason=f"max_iterations ({self._config.max_iterations}) exceeded.",
            )
        try:
            assessment_draft, validation_report, item_trace = await self._execute_with_guards(
                lambda: self._item_generator.run(
                    request,
                    module_outline,
                    run_id=run.id,
                    step_index=2,
                ),
                run_id=run.id,
                step_index=2,
                agent_role=AgentRole.ITEM_GENERATOR,
                action="generate_and_validate_items",
            )
            item_trace.metadata["chunk_ids"] = _extract_chunk_ids(assessment_draft)
            snapshot.assessment_draft = assessment_draft
            snapshot.validation_report = validation_report
            snapshot.step_traces.append(item_trace)
            self._store.save_snapshot(snapshot)
        except Exception as exc:
            snapshot.step_traces.append(
                self._failed_trace(
                    run_id=run.id,
                    step_index=2,
                    agent_role=AgentRole.ITEM_GENERATOR,
                    action="generate_and_validate_items",
                    error=exc,
                )
            )
            return await self._degrade_or_fail(
                snapshot,
                reason=f"Item Generator failed: {self._format_error(exc)}",
            )

        # Step 3: Pause at Lead Instructor Approval Gate
        approval_payload: dict[str, Any] = {
            "request": serialize_value(request),
            "gap_report": serialize_value(gap_report),
            "module_outline": serialize_value(module_outline),
            "assessment_draft": serialize_value(assessment_draft),
            "validation_report": serialize_value(validation_report),
        }
        approval = ApprovalRequest(
            agent_run_id=run.id,
            action=ToolName.EXPORT_CURRICULUM_PACKAGE.value,
            summary=(
                f"Lead Instructor review required for {request.course_code} "
                f"({request.target_role}): {len(module_outline.modules)} modules, "
                f"{len(assessment_draft.items)} items, "
                f"validation_passed={validation_report.passed}."
            ),
            payload=approval_payload,
        )
        run.status = AgentRunStatus.AWAITING_APPROVAL
        run.updated_at = datetime.now(UTC)
        run.metadata["approval_id"] = str(approval.id)
        run.metadata["approval_status"] = approval.status.value
        run.citations = list(assessment_draft.citations) or list(module_outline.citations)

        snapshot.approval_request = approval
        snapshot.step_traces.append(
            AgentStepTrace(
                run_id=run.id,
                step_index=3,
                agent_role=AgentRole.ORCHESTRATOR,
                action="pause_for_approval",
                status="awaiting_approval",
                tool_calls=[],
                input_summary=f"validation_passed={validation_report.passed}",
                output_summary=f"approval_id={approval.id}",
                latency_ms=0.0,
                metadata={"approval_id": str(approval.id)},
            )
        )
        self._store.save_snapshot(snapshot)
        return snapshot

    async def _execute_with_guards(
        self,
        fn: Callable[[], Awaitable[T]],
        *,
        run_id: UUID,
        step_index: int,
        agent_role: AgentRole,
        action: str,
    ) -> T:
        """Run a step with per-step timeout and exponential backoff retries."""
        del run_id, step_index, agent_role, action
        last_error: Exception | None = None
        total_attempts = 1 + max(0, self._config.max_retries)

        for attempt in range(total_attempts):
            try:
                return await asyncio.wait_for(
                    fn(),
                    timeout=self._config.step_timeout_seconds,
                )
            except _NON_RETRYABLE_ERRORS:
                raise
            except _RETRYABLE_ERRORS as exc:
                last_error = exc
                if attempt + 1 >= total_attempts:
                    break
                delay = self._config.retry_base_delay_seconds * (
                    self._config.retry_backoff_factor**attempt
                )
                if delay > 0:
                    await asyncio.sleep(delay)

        assert last_error is not None
        raise last_error

    async def _degrade_or_fail(
        self,
        snapshot: WorkflowSnapshot,
        *,
        reason: str,
    ) -> WorkflowSnapshot:
        """Gracefully degrade to a plain RAG summary when configured."""
        started = time.perf_counter()
        run = snapshot.run
        now = datetime.now(UTC)

        if self._config.enable_rag_fallback and self._qa_fallback is not None:
            try:
                fallback = await asyncio.wait_for(
                    self._qa_fallback.ask(
                        f"Summarize competency standards and curriculum objectives for "
                        f"{snapshot.request.target_role} in course {snapshot.request.course_code}.",
                        course_code=snapshot.request.course_code,
                    ),
                    timeout=self._config.step_timeout_seconds,
                )
                run.status = AgentRunStatus.COMPLETED
                run.response = fallback.answer
                run.error_message = reason
                run.updated_at = now
                run.completed_at = now
                run.metadata["degraded"] = True
                run.metadata["degraded_reason"] = reason
                snapshot.degraded = True
                snapshot.step_traces.append(
                    AgentStepTrace(
                        run_id=run.id,
                        step_index=len(snapshot.step_traces),
                        agent_role=AgentRole.ORCHESTRATOR,
                        action="rag_fallback_summary",
                        status="degraded",
                        tool_calls=[ToolName.SEARCH_CORPUS.value],
                        output_summary=f"refused={fallback.refused}",
                        latency_ms=round((time.perf_counter() - started) * 1000.0, 2),
                        error_message=reason,
                        metadata={
                            "chunk_ids": [str(c.chunk_id) for c in fallback.citations],
                        },
                    )
                )
                self._store.save_snapshot(snapshot)
                return snapshot
            except Exception as fallback_exc:
                reason = f"{reason}; fallback also failed: {self._format_error(fallback_exc)}"

        run.status = AgentRunStatus.FAILED
        run.error_message = reason
        run.updated_at = now
        run.completed_at = now
        run.metadata["degraded"] = False
        self._store.save_snapshot(snapshot)
        return snapshot

    def _format_error(self, error: Exception) -> str:
        message = str(error).strip()
        if message:
            return message
        if isinstance(error, TimeoutError):
            return f"Timed out after {self._config.step_timeout_seconds:g}s"
        return type(error).__name__

    def _failed_trace(
        self,
        *,
        run_id: UUID,
        step_index: int,
        agent_role: AgentRole,
        action: str,
        error: Exception,
    ) -> AgentStepTrace:
        return AgentStepTrace(
            run_id=run_id,
            step_index=step_index,
            agent_role=agent_role,
            action=action,
            status="failed",
            error_message=self._format_error(error),
        )
