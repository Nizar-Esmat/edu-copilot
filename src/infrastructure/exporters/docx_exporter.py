"""T6 DOCX curriculum & assessment package exporter using python-docx."""

from __future__ import annotations

import tempfile
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from docx import Document
from docx.shared import Inches, Pt, RGBColor

from src.domain.errors import ValidationError
from src.domain.models import Citation, ExportFormat
from src.infrastructure.exporters.common import normalize_export_package


class DocxCurriculumExporter:
    """Renders an approved D3 curriculum package as a formatted DOCX file."""

    async def export(
        self,
        *,
        title: str,
        content: str,
        output_format: ExportFormat,
        citations: Sequence[Citation] = (),
        output_path: Path | None = None,
    ) -> Path:
        """Write a styled DOCX package to disk and return its path."""
        if output_format != ExportFormat.DOCX:
            raise ValidationError(
                f"DocxCurriculumExporter only supports 'docx', got '{output_format.value}'."
            )

        package = normalize_export_package(
            title=title,
            content=content,
            citations=citations,
        )

        target = output_path or Path(tempfile.mkdtemp(prefix="edu_copilot_")) / "package.docx"
        target.parent.mkdir(parents=True, exist_ok=True)

        doc = Document()
        self._render_document(doc, package)
        doc.save(str(target))
        return target

    @staticmethod
    def _set_cell_text(
        cell: Any,
        text: str,
        *,
        bold: bool = False,
        font_size: float = 9.0,
    ) -> None:
        cell.text = ""
        paragraph = cell.paragraphs[0]
        run = paragraph.add_run(text)
        run.bold = bold
        run.font.size = Pt(font_size)

    def _add_styled_table(
        self,
        doc: Any,
        headers: list[str],
        rows: list[list[str]],
    ) -> None:
        table = doc.add_table(rows=1, cols=len(headers))
        table.style = "Light Grid Accent 1"
        header_cells = table.rows[0].cells
        for idx, header in enumerate(headers):
            self._set_cell_text(header_cells[idx], header, bold=True, font_size=9.5)

        for row_values in rows:
            cells = table.add_row().cells
            for idx, val in enumerate(row_values):
                self._set_cell_text(cells[idx], val, font_size=8.5)

    def _render_document(self, doc: Any, package: Any) -> None:
        # 1. Title Header
        heading = doc.add_heading(package.title, level=0)
        for run in heading.runs:
            run.font.color.rgb = RGBColor(0x1B, 0x36, 0x5D)

        meta_para = doc.add_paragraph()
        meta_run = meta_para.add_run(
            f"Course: {package.course_code}  |  Target Role: {package.target_role}  |  "
            f"Level: {package.level}  |  Duration: {package.total_duration_hours}\n"
            f"Approval Status: {package.approval_status}  |  Reviewed By: {package.reviewer}"
        )
        meta_run.font.size = Pt(9.5)
        meta_run.italic = True

        # 2. Target Role & Competency Gap Summary Table
        doc.add_heading("1. Target Role & Competency Gap Summary", level=1)
        if package.summary:
            doc.add_paragraph(package.summary)
        if package.covered_competencies:
            doc.add_paragraph(
                f"Covered Competencies: {', '.join(package.covered_competencies)}"
            )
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
            self._add_styled_table(
                doc,
                ["Competency ID", "Title", "Bloom Level", "Priority", "Gap Description"],
                gap_rows,
            )
        elif not package.plain_content:
            doc.add_paragraph("No competency gaps recorded.")

        # 3. Module Outline Table
        doc.add_heading("2. Module Outline", level=1)
        if package.modules:
            module_rows = []
            for mod in package.modules:
                outcomes = "\n".join(
                    f"• {o}" for o in (mod.get("learning_objectives") or [])
                )
                blooms = ", ".join(str(b) for b in (mod.get("bloom_levels") or []))
                module_rows.append(
                    [
                        f"{package.course_code}-M{mod.get('module_number', '?')}",
                        str(mod.get("title") or ""),
                        outcomes or "—",
                        blooms or "—",
                        f"{mod.get('duration_hours', '—')} hrs",
                    ]
                )
            self._add_styled_table(
                doc,
                ["Module Code", "Title", "Learning Outcomes", "Bloom Level", "Duration"],
                module_rows,
            )
        else:
            doc.add_paragraph("No modules recorded.")

        # 4. Student Assessment Section
        doc.add_heading("3. Student Assessment", level=1)
        if package.items:
            for idx, item in enumerate(package.items, start=1):
                item_para = doc.add_paragraph()
                stem_run = item_para.add_run(
                    f"{idx}. [{item.get('item_id', f'ITEM-{idx}')}] {item.get('stem', '')}"
                )
                stem_run.bold = True
                stem_run.font.size = Pt(10)
                options = item.get("options")
                if isinstance(options, dict):
                    for opt_key, opt_val in options.items():
                        opt_para = doc.add_paragraph()
                        opt_para.paragraph_format.left_indent = Inches(0.35)
                        opt_run = opt_para.add_run(f"{opt_key}) {opt_val}")
                        opt_run.font.size = Pt(9.5)
        else:
            doc.add_paragraph("No assessment items recorded.")

        # 5. Separated Instructor Answer Key & Rubric Table
        doc.add_page_break()
        doc.add_heading("4. Instructor Answer Key & Rubric (Confidential)", level=1)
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
            self._add_styled_table(
                doc,
                ["Item ID", "Correct Key", "Bloom Level", "Competency", "Explanation / Rubric"],
                key_rows,
            )
        else:
            doc.add_paragraph("No answer key entries recorded.")

        # 6. References & Chunk Citations Table
        doc.add_heading("5. References & Chunk Citations", level=1)
        if package.citations:
            citation_rows = [
                [
                    c.reference_for,
                    c.chunk_id,
                    c.source_path,
                    c.section_title,
                    c.page_number,
                ]
                for c in package.citations
            ]
            self._add_styled_table(
                doc,
                ["Reference", "Chunk ID", "Source Path", "Section Title", "Page"],
                citation_rows,
            )
        else:
            doc.add_paragraph("No chunk citations recorded.")
