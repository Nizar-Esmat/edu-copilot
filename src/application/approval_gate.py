"""Human-in-the-loop approval gate use case for the D3 workflow."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from src.application.tool_registry import ToolRegistry
from src.domain.errors import ConflictError, EntityNotFoundError, ValidationError
from src.domain.models import (
    AgentRole,
    AgentRun,
    AgentRunStatus,
    ApprovalRequest,
    ApprovalStatus,
    ToolName,
)


class ApprovalDecisionAction(StrEnum):
    """Allowed Lead Instructor decisions at the approval gate."""

    APPROVE = "approve"
    REJECT = "reject"
    EDIT_AND_APPROVE = "edit_and_approve"


class ApprovalStore(Protocol):
    """Persistence port for loading and updating runs and approval requests."""

    def get_approval(self, approval_id: UUID) -> ApprovalRequest | None:
        """Return an approval request by ID, or None if missing."""
        ...

    def save_approval(self, approval: ApprovalRequest) -> None:
        """Persist a new or updated approval request."""
        ...

    def get_run(self, run_id: UUID) -> AgentRun | None:
        """Return an agent run by ID, or None if missing."""
        ...

    def save_run(self, run: AgentRun) -> None:
        """Persist a new or updated agent run."""
        ...


@dataclass(frozen=True, slots=True)
class ApprovalDecisionResult:
    """Outcome of processing a Lead Instructor approval decision."""

    approval: ApprovalRequest
    run_status: AgentRunStatus
    export_unlocked: bool
    diff_summary: str | None = None


def _summarize_payload_diff(
    original: dict[str, Any],
    edited: dict[str, Any],
) -> str:
    """Produce a concise summary of top-level keys changed by the reviewer."""
    changed: list[str] = []
    all_keys = sorted(set(original.keys()) | set(edited.keys()))
    for key in all_keys:
        if key not in original:
            changed.append(f"+{key}")
        elif key not in edited:
            changed.append(f"-{key}")
        elif original[key] != edited[key]:
            changed.append(f"~{key}")
    return ", ".join(changed) if changed else "no top-level changes"


class ApprovalGateUseCase:
    """Enforces Lead Instructor review before unlocking side-effecting exports."""

    def __init__(
        self,
        store: ApprovalStore,
        tool_registry: ToolRegistry | None = None,
    ) -> None:
        self._store = store
        self._tool_registry = tool_registry or ToolRegistry(
            approval_lookup=store.get_approval,
        )

    def decide(
        self,
        approval_id: UUID,
        *,
        decision: ApprovalDecisionAction | str,
        reviewer: str,
        comment: str | None = None,
        edited_payload: dict[str, Any] | None = None,
    ) -> ApprovalDecisionResult:
        """Record a Lead Instructor decision on a pending approval request."""
        approval = self._store.get_approval(approval_id)
        if approval is None:
            raise EntityNotFoundError(f"ApprovalRequest '{approval_id}' not found.")

        if approval.status != ApprovalStatus.PENDING:
            raise ConflictError(
                f"ApprovalRequest '{approval_id}' has already been decided "
                f"with status '{approval.status.value}'."
            )

        clean_reviewer = reviewer.strip()
        if not clean_reviewer:
            raise ValidationError("reviewer must be non-empty.")

        try:
            action = (
                decision
                if isinstance(decision, ApprovalDecisionAction)
                else ApprovalDecisionAction(decision.strip().lower())
            )
        except ValueError as exc:
            raise ValidationError(
                f"Invalid approval decision '{decision}'. Expected one of: "
                "approve, reject, edit_and_approve."
            ) from exc

        clean_comment = comment.strip() if comment else None
        now = datetime.now(UTC)
        diff_summary: str | None = None

        if action == ApprovalDecisionAction.APPROVE:
            approval.status = ApprovalStatus.APPROVED
            export_unlocked = True
            next_run_status = AgentRunStatus.COMPLETED
        elif action == ApprovalDecisionAction.REJECT:
            if not clean_comment:
                raise ValidationError("A rejection reason (comment) is required.")
            approval.status = ApprovalStatus.REJECTED
            export_unlocked = False
            next_run_status = AgentRunStatus.CANCELLED
        else:
            if edited_payload is None:
                raise ValidationError(
                    "edited_payload is required for edit_and_approve decisions."
                )
            diff_summary = _summarize_payload_diff(approval.payload, edited_payload)
            approval.edited_payload = edited_payload
            approval.status = ApprovalStatus.EDITED_AND_APPROVED
            export_unlocked = True
            next_run_status = AgentRunStatus.COMPLETED

        approval.reviewer = clean_reviewer
        approval.decision_note = clean_comment
        approval.resolved_at = now
        self._store.save_approval(approval)

        run = self._store.get_run(approval.agent_run_id)
        if run is not None:
            run.status = next_run_status
            run.updated_at = now
            run.completed_at = now
            run.metadata["approval_id"] = str(approval.id)
            run.metadata["approval_status"] = approval.status.value
            run.metadata["export_unlocked"] = export_unlocked
            run.metadata["reviewer"] = clean_reviewer
            if diff_summary is not None:
                run.metadata["diff_summary"] = diff_summary
            if clean_comment is not None:
                run.metadata["decision_note"] = clean_comment
            self._store.save_run(run)

        return ApprovalDecisionResult(
            approval=approval,
            run_status=next_run_status,
            export_unlocked=export_unlocked,
            diff_summary=diff_summary,
        )

    def verify_export_unlocked(
        self,
        approval_id: UUID,
        *,
        run_id: UUID | None = None,
    ) -> ApprovalRequest:
        """Verify that ``export_curriculum_package`` is authorized by an approval."""
        self._tool_registry.authorize(
            AgentRole.EXPORTER,
            ToolName.EXPORT_CURRICULUM_PACKAGE,
            run_id=run_id,
            approval_request_id=approval_id,
        )
        approval = self._store.get_approval(approval_id)
        if approval is None:
            raise EntityNotFoundError(f"ApprovalRequest '{approval_id}' not found.")
        return approval
