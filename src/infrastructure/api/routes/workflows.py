"""FastAPI routes for the D3 workflow orchestrator, run inspection, and approvals."""

from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.application.approval_gate import ApprovalDecisionAction, ApprovalGateUseCase
from src.application.auth import SessionStore
from src.application.export_package import ExportPackageUseCase
from src.application.orchestrator import (
    D3WorkflowOrchestrator,
    WorkflowStore,
    serialize_value,
)
from src.domain.errors import (
    ApprovalRequiredError,
    ConflictError,
    EntityNotFoundError,
    ValidationError,
)
from src.domain.models import CurriculumRequest, DifficultyLevel, ExportFormat, User
from src.infrastructure.observability.context import get_correlation_id
from src.infrastructure.observability.ledger import LLMUsageStore, summarize_usage


class D3WorkflowRequest(BaseModel):
    """Input payload for ``POST /api/v1/workflows/d3``."""

    target_role: str = Field(..., min_length=1)
    course_code: str = Field(..., min_length=1)
    level: DifficultyLevel = DifficultyLevel.INTERMEDIATE
    num_items: int = Field(default=5, ge=1, le=50)
    track: str | None = None
    focus_topics: list[str] = Field(default_factory=list)
    session_id: UUID | None = None


class D3WorkflowResponse(BaseModel):
    """Response returned by ``POST /api/v1/workflows/d3``."""

    run_id: str
    status: str
    session_id: str | None = None
    degraded: bool = False
    approval_id: str | None = None
    response: str | None = None
    error_message: str | None = None
    gap_report: dict[str, Any] | None = None
    module_outline: dict[str, Any] | None = None
    assessment_draft: dict[str, Any] | None = None
    validation_report: dict[str, Any] | None = None
    step_traces: list[dict[str, Any]] = Field(default_factory=list)


class ApprovalDecisionRequest(BaseModel):
    """Input payload for ``POST /api/v1/approvals/{approval_id}/decide``."""

    decision: ApprovalDecisionAction
    reviewer: str = Field(..., min_length=1)
    comment: str | None = None
    edited_payload: dict[str, Any] | None = None


class ApprovalDecisionResponse(BaseModel):
    """Response returned by ``POST /api/v1/approvals/{approval_id}/decide``."""

    approval_id: str
    run_id: str
    status: str
    run_status: str
    export_unlocked: bool
    reviewer: str | None = None
    decision_note: str | None = None
    diff_summary: str | None = None
    resolved_at: str | None = None


class ExportPackageRequest(BaseModel):
    """Input payload for ``POST /api/v1/approvals/{approval_id}/export``."""

    format: ExportFormat = ExportFormat.DOCX


_MEDIA_TYPES: dict[ExportFormat, str] = {
    ExportFormat.DOCX: (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    ),
    ExportFormat.PDF: "application/pdf",
}


def build_workflows_router(
    *,
    store: WorkflowStore,
    orchestrator_factory: Callable[[], D3WorkflowOrchestrator],
    approval_gate_factory: Callable[[], ApprovalGateUseCase],
    require_authenticated: Callable[..., User],
    require_lead_instructor: Callable[..., User],
    session_store: SessionStore | None = None,
    usage_store: LLMUsageStore | None = None,
    export_use_case_factory: Callable[[], ExportPackageUseCase] | None = None,
) -> APIRouter:
    """Create a FastAPI router bound to the provided workflow dependencies."""
    router = APIRouter(prefix="/api/v1", tags=["workflows"])

    @router.post("/workflows/d3", response_model=D3WorkflowResponse)
    async def run_d3_workflow(
        payload: D3WorkflowRequest,
        user: Annotated[User, Depends(require_lead_instructor)],
    ) -> D3WorkflowResponse:
        """Start a D3 curriculum & assessment workflow and pause at the approval gate."""
        request = CurriculumRequest(
            target_role=payload.target_role,
            course_code=payload.course_code,
            level=payload.level,
            num_items=payload.num_items,
            track=payload.track,
            focus_topics=tuple(payload.focus_topics),
        )
        orchestrator = orchestrator_factory()
        snapshot = await orchestrator.run(request)
        correlation_id = get_correlation_id()
        if correlation_id:
            snapshot.run.metadata["correlation_id"] = correlation_id
            for trace in snapshot.step_traces:
                trace.metadata["correlation_id"] = correlation_id
            store.save_snapshot(snapshot)

        resolved_session_id: str | None = None
        if session_store is not None:
            session = (
                session_store.get_session(payload.session_id)
                if payload.session_id is not None
                else None
            )
            if session is None:
                session = session_store.create_session(
                    user.id,
                    title=f"D3 Workflow: {payload.course_code} ({payload.target_role})",
                )
            resolved_session_id = str(session.id)
            session_store.append_message(
                session.id,
                role="user",
                content=(
                    f"Run D3 workflow for {payload.target_role} "
                    f"(course={payload.course_code}, level={payload.level.value}, "
                    f"num_items={payload.num_items})."
                ),
                run_id=snapshot.run.id,
                metadata={"type": "d3_workflow_request"},
            )
            session_store.append_message(
                session.id,
                role="assistant",
                content=(
                    snapshot.run.response
                    or f"Workflow {snapshot.run.status.value} (run_id={snapshot.run.id})."
                ),
                run_id=snapshot.run.id,
                metadata={
                    "type": "d3_workflow_result",
                    "status": snapshot.run.status.value,
                    "degraded": snapshot.degraded,
                    "approval_id": (
                        str(snapshot.approval_request.id)
                        if snapshot.approval_request is not None
                        else None
                    ),
                },
            )

        return D3WorkflowResponse(
            run_id=str(snapshot.run.id),
            status=snapshot.run.status.value,
            session_id=resolved_session_id,
            degraded=snapshot.degraded,
            approval_id=(
                str(snapshot.approval_request.id)
                if snapshot.approval_request is not None
                else None
            ),
            response=snapshot.run.response,
            error_message=snapshot.run.error_message,
            gap_report=(
                serialize_value(snapshot.gap_report)
                if snapshot.gap_report is not None
                else None
            ),
            module_outline=(
                serialize_value(snapshot.module_outline)
                if snapshot.module_outline is not None
                else None
            ),
            assessment_draft=(
                serialize_value(snapshot.assessment_draft)
                if snapshot.assessment_draft is not None
                else None
            ),
            validation_report=(
                serialize_value(snapshot.validation_report)
                if snapshot.validation_report is not None
                else None
            ),
            step_traces=[serialize_value(t) for t in snapshot.step_traces],
        )

    @router.get("/runs/{run_id}", response_model=dict[str, Any])
    async def get_run(
        run_id: UUID,
        _user: Annotated[User, Depends(require_authenticated)],
    ) -> dict[str, Any]:
        """Return full persisted state, artifacts, traces, and approval info for a run."""
        usage_entries = usage_store.list_by_run_id(run_id) if usage_store is not None else []
        snapshot = store.get_snapshot(run_id)
        if snapshot is None:
            run = store.get_run(run_id)
            if run is None:
                raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")
            return {
                "run": serialize_value(run),
                "correlation_id": run.metadata.get("correlation_id"),
                "token_cost_summary": summarize_usage(usage_entries),
                "llm_usage_logs": [e.to_dict() for e in usage_entries],
            }
        return {
            "run_id": str(snapshot.run.id),
            "status": snapshot.run.status.value,
            "correlation_id": snapshot.run.metadata.get("correlation_id"),
            "degraded": snapshot.degraded,
            "run": serialize_value(snapshot.run),
            "request": serialize_value(snapshot.request),
            "gap_report": serialize_value(snapshot.gap_report),
            "module_outline": serialize_value(snapshot.module_outline),
            "assessment_draft": serialize_value(snapshot.assessment_draft),
            "validation_report": serialize_value(snapshot.validation_report),
            "step_traces": [serialize_value(t) for t in snapshot.step_traces],
            "approval_request": (
                serialize_value(snapshot.approval_request)
                if snapshot.approval_request is not None
                else None
            ),
            "token_cost_summary": summarize_usage(usage_entries),
            "llm_usage_logs": [e.to_dict() for e in usage_entries],
        }

    @router.post(
        "/approvals/{approval_id}/decide",
        response_model=ApprovalDecisionResponse,
    )
    async def decide_approval(
        approval_id: UUID,
        payload: ApprovalDecisionRequest,
        _user: Annotated[User, Depends(require_lead_instructor)],
    ) -> ApprovalDecisionResponse:
        """Record a Lead Instructor decision (approve, reject, edit_and_approve)."""
        gate = approval_gate_factory()
        try:
            result = gate.decide(
                approval_id,
                decision=payload.decision,
                reviewer=payload.reviewer,
                comment=payload.comment,
                edited_payload=payload.edited_payload,
            )
        except EntityNotFoundError as exc:
            raise HTTPException(status_code=404, detail=exc.message) from exc
        except ConflictError as exc:
            raise HTTPException(status_code=409, detail=exc.message) from exc
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.message) from exc

        approval = result.approval
        return ApprovalDecisionResponse(
            approval_id=str(approval.id),
            run_id=str(approval.agent_run_id),
            status=approval.status.value,
            run_status=result.run_status.value,
            export_unlocked=result.export_unlocked,
            reviewer=approval.reviewer,
            decision_note=approval.decision_note,
            diff_summary=result.diff_summary,
            resolved_at=(
                approval.resolved_at.isoformat()
                if approval.resolved_at is not None
                else None
            ),
        )

    @router.post("/approvals/{approval_id}/export")
    async def export_approved_package(
        approval_id: UUID,
        payload: ExportPackageRequest,
        _user: Annotated[User, Depends(require_lead_instructor)],
    ) -> FileResponse:
        """Export an approved curriculum package as DOCX or PDF."""
        if export_use_case_factory is None:
            raise HTTPException(
                status_code=501,
                detail="Export use case is not configured.",
            )
        use_case = export_use_case_factory()
        try:
            result = await use_case.export(
                approval_id,
                output_format=payload.format,
            )
        except EntityNotFoundError as exc:
            raise HTTPException(status_code=404, detail=exc.message) from exc
        except ApprovalRequiredError as exc:
            raise HTTPException(status_code=403, detail=exc.message) from exc
        except ValidationError as exc:
            raise HTTPException(status_code=422, detail=exc.message) from exc

        media_type = _MEDIA_TYPES.get(
            result.output_format,
            "application/octet-stream",
        )
        return FileResponse(
            path=str(result.file_path),
            media_type=media_type,
            filename=result.file_path.name,
        )

    return router
