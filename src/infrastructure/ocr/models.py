"""Data models returned by the T6 OCR and PDF extraction adapter."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class PageExtractionResult:
    """Extracted text and OCR confidence metadata for a single document page."""

    page_number: int
    text: str
    confidence: float
    is_ocr: bool
    low_confidence: bool
    word_count: int
    warnings: tuple[str, ...] = ()
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class DocumentExtractionResult:
    """Aggregated extraction output across all pages of a document."""

    pages: tuple[PageExtractionResult, ...]
    avg_confidence: float
    has_low_confidence_pages: bool

    @property
    def full_text(self) -> str:
        """Join non-empty page texts in reading order."""
        return "\n\n".join(page.text for page in self.pages if page.text.strip())
