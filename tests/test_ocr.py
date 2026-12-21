"""Unit tests for the T6 PDF extractor and Tesseract OCR adapter."""

from __future__ import annotations

import asyncio
from types import SimpleNamespace
from typing import Any

import pytest
from PIL import Image
from src.domain.errors import ValidationError
from src.domain.ports import OCRProcessor
from src.infrastructure.ocr import (
    TesseractOCRProcessor,
    compute_word_weighted_confidence,
    get_ocr_confidence_threshold,
)
from src.infrastructure.ocr import processor as ocr_module


def test_processor_implements_ocr_protocol() -> None:
    processor = TesseractOCRProcessor(confidence_threshold=0.75)
    assert isinstance(processor, OCRProcessor)


def test_compute_word_weighted_confidence_weights_by_word_length() -> None:
    data = {
        "text": ["", "Curriculum", "Design", "a", ""],
        "conf": ["-1", "90", "60", "10", "-1"],
        "block_num": [1, 1, 1, 1, 1],
        "par_num": [1, 1, 1, 1, 1],
        "line_num": [1, 1, 1, 2, 2],
    }

    text, confidence, word_count = compute_word_weighted_confidence(data)

    expected = round((0.90 * 10 + 0.60 * 6 + 0.10 * 1) / (10 + 6 + 1), 4)
    assert word_count == 3
    assert confidence == expected
    assert text == "Curriculum Design\na"


def test_compute_word_weighted_confidence_empty_input() -> None:
    text, confidence, word_count = compute_word_weighted_confidence({"text": [], "conf": []})
    assert text == ""
    assert confidence == 0.0
    assert word_count == 0


def test_get_ocr_confidence_threshold_reads_env_and_validates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("OCR_CONFIDENCE_THRESHOLD", "0.82")
    assert get_ocr_confidence_threshold() == 0.82

    monkeypatch.setenv("OCR_CONFIDENCE_THRESHOLD", "1.5")
    with pytest.raises(ValueError, match="between 0.0 and 1.0"):
        get_ocr_confidence_threshold()


def test_digital_pdf_uses_native_text_with_confidence_one(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _FakePdfPage:
        def extract_text(self) -> str:
            return "Software Engineering SE-301 learning outcomes and rubric."

    class _FakePdfReader:
        def __init__(self, _stream: Any) -> None:
            self.pages = [_FakePdfPage()]

    def _unexpected_ocr(*_args: Any, **_kwargs: Any) -> dict[str, Any]:
        raise AssertionError("OCR should not run on digital PDF pages")

    monkeypatch.setattr(ocr_module, "PdfReader", _FakePdfReader)
    monkeypatch.setattr(ocr_module.pytesseract, "image_to_data", _unexpected_ocr)

    processor = TesseractOCRProcessor(confidence_threshold=0.75)
    result = asyncio.run(
        processor.extract_document(b"%PDF-fake", content_type="application/pdf")
    )

    assert len(result.pages) == 1
    page = result.pages[0]
    assert page.page_number == 1
    assert page.confidence == 1.0
    assert page.is_ocr is False
    assert page.low_confidence is False
    assert page.warnings == ()
    assert result.avg_confidence == 1.0
    assert result.has_low_confidence_pages is False


def test_scanned_pdf_flags_low_confidence_pages_with_warnings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _EmptyPdfPage:
        def extract_text(self) -> str:
            return ""

    class _FakePdfReader:
        def __init__(self, _stream: Any) -> None:
            self.pages = [_EmptyPdfPage(), _EmptyPdfPage()]

    class _FakeBitmap:
        def to_pil(self) -> Image.Image:
            return Image.new("RGB", (32, 32), color="white")

    class _FakeRenderedPage:
        def render(self, scale: float) -> _FakeBitmap:  # noqa: ARG002
            return _FakeBitmap()

        def close(self) -> None:
            return None

    class _FakePdfDocument:
        def __init__(self, _raw_bytes: bytes) -> None:
            self._pages = [_FakeRenderedPage(), _FakeRenderedPage()]

        def __getitem__(self, index: int) -> _FakeRenderedPage:
            return self._pages[index]

        def close(self) -> None:
            return None

    ocr_responses = iter(
        [
            {
                "text": ["Blurry", "scan"],
                "conf": ["50", "60"],
                "block_num": [1, 1],
                "par_num": [1, 1],
                "line_num": [1, 1],
            },
            {
                "text": ["Clear", "rubric"],
                "conf": ["95", "92"],
                "block_num": [1, 1],
                "par_num": [1, 1],
                "line_num": [1, 1],
            },
        ]
    )

    monkeypatch.setattr(ocr_module, "PdfReader", _FakePdfReader)
    monkeypatch.setattr(ocr_module, "pdfium", SimpleNamespace(PdfDocument=_FakePdfDocument))
    monkeypatch.setattr(
        ocr_module.pytesseract,
        "image_to_data",
        lambda *_args, **_kwargs: next(ocr_responses),
    )

    processor = TesseractOCRProcessor(confidence_threshold=0.75)
    result = asyncio.run(
        processor.extract_document(b"%PDF-scanned", content_type="application/pdf")
    )

    assert len(result.pages) == 2
    first, second = result.pages

    assert first.is_ocr is True
    assert first.low_confidence is True
    assert first.confidence < 0.75
    assert first.metadata["low_confidence"] is True
    assert len(first.metadata["warnings"]) == 1
    assert "flagged for human review" in first.warnings[0]

    assert second.is_ocr is True
    assert second.low_confidence is False
    assert second.confidence >= 0.75
    assert second.warnings == ()

    assert result.has_low_confidence_pages is True
    assert result.full_text == "Blurry scan\n\nClear rubric"


def test_unsupported_content_type_raises_validation_error() -> None:
    processor = TesseractOCRProcessor()
    with pytest.raises(ValidationError, match="Unsupported content type"):
        asyncio.run(processor.extract_text(b"hello", content_type="text/csv"))
