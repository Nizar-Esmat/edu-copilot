"""Export use case gating T6 DOCX/PDF generation behind Lead Instructor approval."""

from __future__ import annotations

import json
import tempfile
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import UUID

from src.application.approval_gate import ApprovalStore
from src.application.tool_registry import ToolRegistry
from src.domain.errors import EntityNotFoundError, ValidationError
from src.domain.models import (
    AgentRole,
    ApprovalStatus,
    Citation,
    ExportFormat,
    ToolName,
)
from src.domain.ports import DocumentExporter


@dataclass(frozen=True, slots=True)
class ExportPackageResult:
    """Metadata describing an exported approved curriculum package."""

    approval_id: UUID
    run_id: UUID
    output_format: ExportFormat
    file_path: Path
    approval_status: ApprovalStatus
    reviewer: str | None


class ExportPackageUseCase:
    """Generates DOCX/PDF exports only for approved or edited-and-approved runs."""

    def __init__(
        self,
        *,
        store: ApprovalStore,
        exporters: Mapping[ExportFormat, DocumentExporter],
        tool_registry: ToolRegistry | None = None,
    ) -> None:
        self._store = store
        self._exporters = dict(exporters)
        self._tool_registry = tool_registry or ToolRegistry(
            approval_lookup=store.get_approval,
        )

    async def export(
        self,
        approval_id: UUID,
        *,
        output_format: ExportFormat,
        output_dir: Path | None = None,
    ) -> ExportPackageResult:
        """Verify approval and render the curriculum package in ``output_format``."""
        approval = self._store.get_approval(approval_id)
        if approval is None:
            raise EntityNotFoundError(f"ApprovalRequest '{approval_id}' not found.")

        # Structurally enforce approval gate before any export side effect runs.
        self._tool_registry.authorize(
            AgentRole.EXPORTER,
            ToolName.EXPORT_CURRICULUM_PACKAGE,
            run_id=approval.agent_run_id,
            approval_request_id=approval.id,
        )

        exporter = self._exporters.get(output_format)
        if exporter is None:
            raise ValidationError(
                f"Export format '{output_format.value}' is not configured."
            )

        base_payload: dict[str, Any] = (
            dict(approval.edited_payload)
            if approval.status == ApprovalStatus.EDITED_AND_APPROVED
            and approval.edited_payload is not None
            else dict(approval.payload)
        )
        base_payload["approval"] = {
            "approval_id": str(approval.id),
            "status": approval.status.value,
            "reviewer": approval.reviewer or "Lead Instructor",
            "decision_note": approval.decision_note,
            "resolved_at": (
                approval.resolved_at.isoformat()
                if approval.resolved_at is not None
                else None
            ),
        }

        run = self._store.get_run(approval.agent_run_id)
        citations: tuple[Citation, ...] = tuple(run.citations) if run is not None else ()
        course_code = str(
            (base_payload.get("request") or {}).get("course_code") or "curriculum"
        )
        title = str(
            (base_payload.get("module_outline") or {}).get("title")
            or f"{course_code} Curriculum & Assessment Package"
        )

        target_dir = output_dir or Path(tempfile.mkdtemp(prefix="edu_copilot_export_"))
        target_dir.mkdir(parents=True, exist_ok=True)
        filename = f"{course_code.lower()}-{approval.agent_run_id}.{output_format.value}"
        target_path = target_dir / filename

        written_path = await exporter.export(
            title=title,
            content=json.dumps(base_payload),
            output_format=output_format,
            citations=citations,
            output_path=target_path,
        )
        return ExportPackageResult(
            approval_id=approval.id,
            run_id=approval.agent_run_id,
            output_format=output_format,
            file_path=written_path,
            approval_status=approval.status,
            reviewer=approval.reviewer,
        )
