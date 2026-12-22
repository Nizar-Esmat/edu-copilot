"""Shared normalization helpers for T6 DOCX and PDF curriculum exporters."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from src.domain.models import Citation


@dataclass(frozen=True, slots=True)
class CitationRow:
    """Flattened citation record rendered in the References & Citations table."""

    chunk_id: str
    source_path: str
    section_title: str
    page_number: str
    reference_for: str


@dataclass(frozen=True, slots=True)
class NormalizedExportPackage:
    """Normalized structure shared across DOCX and PDF exporters."""

    title: str
    course_code: str
    target_role: str
    level: str
    total_duration_hours: str
    approval_status: str
    reviewer: str
    summary: str
    covered_competencies: list[str]
    gaps: list[dict[str, Any]]
    modules: list[dict[str, Any]]
    items: list[dict[str, Any]]
    answer_key: dict[str, str]
    citations: list[CitationRow] = field(default_factory=list)
    plain_content: str = ""


def _parse_package_json(content: str) -> dict[str, Any] | None:
    stripped = content.strip()
    if not stripped.startswith("{"):
        return None
    try:
        parsed = json.loads(stripped)
    except json.JSONDecodeError:
        return None
    return parsed if isinstance(parsed, dict) else None


def _collect_citation_rows(
    payload: dict[str, Any],
    fallback_citations: Sequence[Citation],
) -> list[CitationRow]:
    rows: list[CitationRow] = []
    seen: set[tuple[str, str]] = set()

    def _add(raw: dict[str, Any], ref_label: str) -> None:
        chunk_id = str(raw.get("chunk_id") or "")
        if not chunk_id:
            return
        dedupe_key = (chunk_id, ref_label)
        if dedupe_key in seen:
            return
        seen.add(dedupe_key)
        source_path = str(raw.get("source_path") or raw.get("label") or "corpus")
        section_title = str(raw.get("section_title") or raw.get("label") or "—")
        page = raw.get("page_number")
        rows.append(
            CitationRow(
                chunk_id=chunk_id,
                source_path=source_path,
                section_title=section_title,
                page_number=str(page) if page is not None else "n/a",
                reference_for=ref_label,
            )
        )

    gap_report = payload.get("gap_report")
    if isinstance(gap_report, dict):
        for cite in gap_report.get("citations") or []:
            if isinstance(cite, dict):
                _add(cite, "Gap Report")
        for gap in gap_report.get("gaps") or []:
            if isinstance(gap, dict):
                label = str(gap.get("competency_id") or "Gap")
                for cite in gap.get("citations") or []:
                    if isinstance(cite, dict):
                        _add(cite, f"Competency {label}")

    outline = payload.get("module_outline")
    if isinstance(outline, dict):
        for cite in outline.get("citations") or []:
            if isinstance(cite, dict):
                _add(cite, "Module Outline")
        for mod in outline.get("modules") or []:
            if isinstance(mod, dict):
                label = f"Module {mod.get('module_number', '?')}"
                for cite in mod.get("citations") or []:
                    if isinstance(cite, dict):
                        _add(cite, label)

    draft = payload.get("assessment_draft")
    if isinstance(draft, dict):
        for item in draft.get("items") or []:
            if isinstance(item, dict):
                label = str(item.get("item_id") or "Item")
                for cite in item.get("citations") or []:
                    if isinstance(cite, dict):
                        _add(cite, label)

    for cite_obj in fallback_citations:
        _add(
            {
                "chunk_id": str(cite_obj.chunk_id),
                "source_path": cite_obj.label or "corpus",
                "section_title": cite_obj.label or "—",
                "page_number": cite_obj.page_number,
            },
            "Package",
        )

    return rows


def normalize_export_package(
    *,
    title: str,
    content: str,
    citations: Sequence[Citation] = (),
) -> NormalizedExportPackage:
    """Normalize either a D3 JSON package payload or plain markdown content."""
    payload = _parse_package_json(content)
    if payload is None:
        return NormalizedExportPackage(
            title=title,
            course_code="N/A",
            target_role="N/A",
            level="N/A",
            total_duration_hours="N/A",
            approval_status="approved",
            reviewer="Lead Instructor",
            summary=content,
            covered_competencies=[],
            gaps=[],
            modules=[],
            items=[],
            answer_key={},
            citations=_collect_citation_rows({}, citations),
            plain_content=content,
        )

    def _as_dict(val: Any) -> dict[str, Any]:
        return val if isinstance(val, dict) else {}

    req = _as_dict(payload.get("request"))
    gap_report = _as_dict(payload.get("gap_report"))
    outline = _as_dict(payload.get("module_outline"))
    draft = _as_dict(payload.get("assessment_draft"))
    approval_meta = _as_dict(payload.get("approval"))

    gaps = [g for g in (gap_report.get("gaps") or []) if isinstance(g, dict)]
    modules = [m for m in (outline.get("modules") or []) if isinstance(m, dict)]
    items = [i for i in (draft.get("items") or []) if isinstance(i, dict)]
    raw_key = draft.get("answer_key")
    answer_key = (
        {str(k): str(v) for k, v in raw_key.items()}
        if isinstance(raw_key, dict)
        else {str(i.get("item_id")): str(i.get("correct_answer") or "") for i in items}
    )

    course_code = str(
        req.get("course_code")
        or outline.get("course_code")
        or gap_report.get("course_code")
        or "N/A"
    )
    target_role = str(
        req.get("target_role")
        or outline.get("target_role")
        or gap_report.get("target_role")
        or "N/A"
    )
    level = str(req.get("level") or outline.get("level") or "N/A")
    total_hours = outline.get("total_duration_hours")
    covered = [
        str(c) for c in (gap_report.get("covered_competencies") or [])
    ]

    return NormalizedExportPackage(
        title=title or str(outline.get("title") or f"{course_code} Curriculum Package"),
        course_code=course_code,
        target_role=target_role,
        level=level,
        total_duration_hours=f"{total_hours} hrs" if total_hours is not None else "N/A",
        approval_status=str(approval_meta.get("status") or "approved"),
        reviewer=str(approval_meta.get("reviewer") or "Lead Instructor"),
        summary=str(gap_report.get("summary") or ""),
        covered_competencies=covered,
        gaps=gaps,
        modules=modules,
        items=items,
        answer_key=answer_key,
        citations=_collect_citation_rows(payload, citations),
    )
