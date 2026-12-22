"""T6 PDF curriculum & assessment package exporter using ReportLab."""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors  # type: ignore[import-untyped]
from reportlab.lib.pagesizes import letter  # type: ignore[import-untyped]
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # type: ignore[import-untyped]
from reportlab.lib.units import inch  # type: ignore[import-untyped]
from reportlab.platypus import (  # type: ignore[import-untyped]
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from src.domain.errors import ValidationError
from src.domain.models import Citation, ExportFormat
from src.infrastructure.exporters.common import normalize_export_package

_NAVY = colors.HexColor("#1B365D")
_SLATE = colors.HexColor("#E8EEF5")
_BORDER = colors.HexColor("#B8C7D9")


class PdfCurriculumExporter:
    """Renders an approved D3 curriculum package as a styled PDF file."""

    async def export(
        self,
        *,
        title: str,
        content: str,
        output_format: ExportFormat,
        citations: Sequence[Citation] = (),
        output_path: Path | None = None,
    ) -> Path:
        """Write a styled PDF package to disk and return its path."""
        if output_format != ExportFormat.PDF:
            raise ValidationError(
                f"PdfCurriculumExporter only supports 'pdf', got '{output_format.value}'."
            )

        package = normalize_export_package(
            title=title,
            content=content,
            citations=citations,
        )

        target = output_path or Path(tempfile.mkdtemp(prefix="edu_copilot_")) / "package.pdf"
        target.parent.mkdir(parents=True, exist_ok=True)

        doc = SimpleDocTemplate(
            str(target),
            pagesize=letter,
            leftMargin=0.55 * inch,
            rightMargin=0.55 * inch,
            topMargin=0.6 * inch,
            bottomMargin=0.6 * inch,
            title=package.title,
        )
        story = self._build_story(package)
        doc.build(story)
        return target

    @staticmethod
    def _build_table(
        headers: list[str],
        rows: list[list[str]],
        col_widths: list[float],
        cell_style: ParagraphStyle,
        header_style: ParagraphStyle,
    ) -> Table:
        data: list[list[Paragraph]] = [
            [Paragraph(escape(h), header_style) for h in headers]
        ]
        for row in rows:
            data.append([Paragraph(escape(val).replace("\n", "<br/>"), cell_style) for val in row])

        table = Table(data, colWidths=col_widths, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), _NAVY),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, _SLATE]),
                    ("GRID", (0, 0), (-1, -1), 0.4, _BORDER),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return table

    def _build_story(self, package: Any) -> list[Any]:
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "PkgTitle",
            parent=styles["Title"],
            textColor=_NAVY,
            fontSize=18,
            leading=22,
            alignment=0,
        )
        h1_style = ParagraphStyle(
            "PkgH1",
            parent=styles["Heading1"],
            textColor=_NAVY,
            fontSize=13,
            leading=16,
            spaceBefore=12,
            spaceAfter=6,
        )
        meta_style = ParagraphStyle(
            "PkgMeta",
            parent=styles["Normal"],
            fontSize=9,
            leading=12,
            textColor=colors.HexColor("#4A5568"),
        )
        body_style = ParagraphStyle(
            "PkgBody",
            parent=styles["Normal"],
            fontSize=9,
            leading=12,
        )
        header_style = ParagraphStyle(
            "TblHeader",
            parent=styles["Normal"],
            fontSize=8,
            leading=10,
            textColor=colors.white,
            fontName="Helvetica-Bold",
        )
        cell_style = ParagraphStyle(
            "TblCell",
            parent=styles["Normal"],
            fontSize=7.5,
            leading=10,
        )

        story: list[Any] = [
            Paragraph(escape(package.title), title_style),
            Spacer(1, 4),
            Paragraph(
                escape(
                    f"Course: {package.course_code} | Target Role: {package.target_role} | "
                    f"Level: {package.level} | Duration: {package.total_duration_hours}"
                ),
                meta_style,
            ),
            Paragraph(
                escape(
                    f"Approval Status: {package.approval_status} | "
                    f"Reviewed By: {package.reviewer}"
                ),
                meta_style,
            ),
            Spacer(1, 10),
        ]

        # 1. Competency Gap Summary
        story.append(Paragraph("1. Target Role & Competency Gap Summary", h1_style))
        if package.summary:
            story.append(Paragraph(escape(package.summary), body_style))
            story.append(Spacer(1, 4))
        if package.covered_competencies:
            story.append(
                Paragraph(
                    escape(f"Covered Competencies: {', '.join(package.covered_competencies)}"),
                    body_style,
                )
            )
            story.append(Spacer(1, 4))
        if package.gaps:
            gap_rows = [
                [
                    str(g.get("competency_id") or ""),
                    str(g.get("title") or ""),
                    str(g.get("target_bloom_level") or ""),
                    str(g.get("priority") or ""),
                    str(g.get("description") or ""),
                ]
                for g in package.gaps
            ]
            story.append(
                self._build_table(
                    ["Competency ID", "Title", "Bloom", "Priority", "Gap Description"],
                    gap_rows,
                    [0.95 * inch, 1.3 * inch, 0.7 * inch, 0.65 * inch, 3.8 * inch],
                    cell_style,
                    header_style,
                )
            )
        else:
            story.append(Paragraph("No competency gaps recorded.", body_style))

        # 2. Module Outline
        story.append(Paragraph("2. Module Outline", h1_style))
        if package.modules:
            mod_rows = []
            for mod in package.modules:
                outcomes = "\n".join(
                    f"- {o}" for o in (mod.get("learning_objectives") or [])
                )
                blooms = ", ".join(str(b) for b in (mod.get("bloom_levels") or []))
                mod_rows.append(
                    [
                        f"{package.course_code}-M{mod.get('module_number', '?')}",
                        str(mod.get("title") or ""),
                        outcomes or "—",
                        blooms or "—",
                        f"{mod.get('duration_hours', '—')} hrs",
                    ]
                )
            story.append(
                self._build_table(
                    ["Code", "Title", "Learning Outcomes", "Bloom", "Duration"],
                    mod_rows,
                    [0.9 * inch, 1.35 * inch, 3.45 * inch, 0.9 * inch, 0.8 * inch],
                    cell_style,
                    header_style,
                )
            )
        else:
            story.append(Paragraph("No modules recorded.", body_style))

        # 3. Student Assessment
        story.append(Paragraph("3. Student Assessment", h1_style))
        if package.items:
            for idx, item in enumerate(package.items, start=1):
                stem = f"{idx}. [{item.get('item_id', f'ITEM-{idx}')}] {item.get('stem', '')}"
                story.append(Paragraph(f"<b>{escape(stem)}</b>", body_style))
                options = item.get("options")
                if isinstance(options, dict):
                    for opt_key, opt_val in options.items():
                        story.append(
                            Paragraph(
                                escape(f"{opt_key}) {opt_val}"),
                                ParagraphStyle(
                                    f"Opt_{idx}_{opt_key}",
                                    parent=body_style,
                                    leftIndent=16,
                                ),
                            )
                        )
                story.append(Spacer(1, 5))
        else:
            story.append(Paragraph("No assessment items recorded.", body_style))

        # 4. Separated Instructor Answer Key
        story.append(PageBreak())
        story.append(Paragraph("4. Instructor Answer Key & Rubric (Confidential)", h1_style))
        if package.items:
            key_rows = [
                [
                    str(item.get("item_id") or ""),
                    package.answer_key.get(
                        str(item.get("item_id") or ""),
                        str(item.get("correct_answer") or ""),
                    ),
                    str(item.get("bloom_level") or ""),
                    str(item.get("competency_id") or "—"),
                    str(item.get("explanation") or ""),
                ]
                for item in package.items
            ]
            story.append(
                self._build_table(
                    ["Item ID", "Key", "Bloom", "Competency", "Explanation / Rubric"],
                    key_rows,
                    [0.85 * inch, 0.45 * inch, 0.75 * inch, 0.9 * inch, 4.45 * inch],
                    cell_style,
                    header_style,
                )
            )
        else:
            story.append(Paragraph("No answer key entries recorded.", body_style))

        # 5. References & Chunk Citations
        story.append(Paragraph("5. References & Chunk Citations", h1_style))
        if package.citations:
            cite_rows = [
                [
                    c.reference_for,
                    c.chunk_id,
                    c.source_path,
                    c.section_title,
                    c.page_number,
                ]
                for c in package.citations
            ]
            story.append(
                self._build_table(
                    ["Reference", "Chunk ID", "Source Path", "Section Title", "Page"],
                    cite_rows,
                    [0.9 * inch, 2.0 * inch, 2.3 * inch, 1.75 * inch, 0.45 * inch],
                    cell_style,
                    header_style,
                )
            )
        else:
            story.append(Paragraph("No chunk citations recorded.", body_style))

        return story
