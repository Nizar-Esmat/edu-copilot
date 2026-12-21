"""Integration test running the T6 OCR adapter against a real scanned PDF fixture."""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest
from src.infrastructure.ocr import TesseractOCRProcessor

SCANNED_PDF_PATH = (
    Path(__file__).resolve().parents[2]
    / "data"
    / "corpus"
    / "scanned_pdfs"
    / "SCAN-QA-101-accreditation-ocr-review-memo-v1.0.pdf"
)


@pytest.mark.skipif(
    shutil.which("tesseract") is None,
    reason="Tesseract OCR binary is not installed in this environment.",
)
def test_ocr_adapter_extracts_scanned_pdf_with_bounded_confidence() -> None:
    assert SCANNED_PDF_PATH.exists(), f"Missing fixture PDF: {SCANNED_PDF_PATH}"

    threshold = 0.75
    processor = TesseractOCRProcessor(confidence_threshold=threshold)
    result = asyncio.run(
        processor.extract_document(SCANNED_PDF_PATH, content_type="application/pdf")
    )

    assert len(result.pages) >= 1
    assert 0.0 <= result.avg_confidence <= 1.0
    assert result.full_text.strip() != ""

    for page in result.pages:
        assert page.page_number >= 1
        assert page.is_ocr is True
        assert 0.0 <= page.confidence <= 1.0
        assert page.low_confidence == (page.confidence < threshold)
        assert isinstance(page.text, str)
        if page.low_confidence:
            assert len(page.warnings) >= 1
