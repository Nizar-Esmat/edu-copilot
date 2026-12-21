"""T6 Document-In OCR and PDF text extraction adapter."""

from src.infrastructure.ocr.models import DocumentExtractionResult, PageExtractionResult
from src.infrastructure.ocr.processor import (
    DEFAULT_MIN_NATIVE_TEXT_CHARS,
    DEFAULT_OCR_CONFIDENCE_THRESHOLD,
    DEFAULT_OCR_DPI,
    TesseractOCRProcessor,
    compute_word_weighted_confidence,
    get_ocr_confidence_threshold,
)

__all__ = [
    "DEFAULT_MIN_NATIVE_TEXT_CHARS",
    "DEFAULT_OCR_CONFIDENCE_THRESHOLD",
    "DEFAULT_OCR_DPI",
    "DocumentExtractionResult",
    "PageExtractionResult",
    "TesseractOCRProcessor",
    "compute_word_weighted_confidence",
    "get_ocr_confidence_threshold",
]
