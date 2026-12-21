"""T6 Document-In adapter: native PDF text extraction and Tesseract OCR."""

from __future__ import annotations

import asyncio
import io
import os
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import pypdfium2 as pdfium  # type: ignore[import-untyped]
import pytesseract  # type: ignore[import-untyped]
from PIL import Image
from pypdf import PdfReader
from pytesseract import Output

from src.domain.errors import ExternalProviderError, ValidationError
from src.infrastructure.ocr.models import DocumentExtractionResult, PageExtractionResult

DEFAULT_OCR_CONFIDENCE_THRESHOLD = 0.75
DEFAULT_OCR_DPI = 200
DEFAULT_MIN_NATIVE_TEXT_CHARS = 20

_SUPPORTED_IMAGE_TYPES = frozenset(
    {"image/png", "image/jpeg", "image/jpg", "image/tiff", "image/webp", "image/bmp"}
)


def get_ocr_confidence_threshold() -> float:
    """Return the configured minimum OCR confidence threshold in [0.0, 1.0]."""
    raw = os.getenv("OCR_CONFIDENCE_THRESHOLD", str(DEFAULT_OCR_CONFIDENCE_THRESHOLD)).strip()
    try:
        threshold = float(raw)
    except ValueError as exc:
        raise ValueError(f"Invalid OCR_CONFIDENCE_THRESHOLD value: {raw!r}") from exc
    if not 0.0 <= threshold <= 1.0:
        raise ValueError(f"OCR_CONFIDENCE_THRESHOLD must be between 0.0 and 1.0, got {threshold}")
    return threshold


def compute_word_weighted_confidence(
    data: Mapping[str, Sequence[Any]],
) -> tuple[str, float, int]:
    """Reconstruct text and compute character-length word-weighted confidence in [0.0, 1.0].

    Expects the dictionary format returned by ``pytesseract.image_to_data(..., output_type=DICT)``.
    Tokens with empty text or negative confidence (layout/non-word rows) are skipped.
    """
    texts = data.get("text", ())
    confs = data.get("conf", ())
    block_nums = data.get("block_num", ())
    par_nums = data.get("par_num", ())
    line_nums = data.get("line_num", ())

    weighted_sum = 0.0
    total_weight = 0
    word_count = 0

    lines: list[str] = []
    current_words: list[str] = []
    current_line_key: tuple[Any, Any, Any] | None = None
    last_par_key: tuple[Any, Any] | None = None

    for idx, raw_text in enumerate(texts):
        word = str(raw_text).strip()
        if not word:
            continue

        raw_conf = confs[idx] if idx < len(confs) else -1
        try:
            conf_value = float(raw_conf)
        except (TypeError, ValueError):
            conf_value = -1.0

        if conf_value < 0:
            continue

        normalized_conf = max(0.0, min(1.0, conf_value / 100.0))
        weight = len(word)
        weighted_sum += normalized_conf * weight
        total_weight += weight
        word_count += 1

        block = block_nums[idx] if idx < len(block_nums) else 0
        par = par_nums[idx] if idx < len(par_nums) else 0
        line = line_nums[idx] if idx < len(line_nums) else 0
        line_key = (block, par, line)
        par_key = (block, par)

        if current_line_key is not None and line_key != current_line_key:
            lines.append(" ".join(current_words))
            current_words = []
            if last_par_key is not None and par_key != last_par_key:
                lines.append("")

        current_words.append(word)
        current_line_key = line_key
        last_par_key = par_key

    if current_words:
        lines.append(" ".join(current_words))

    reconstructed_text = "\n".join(lines).strip()
    if total_weight == 0:
        return reconstructed_text, 0.0, 0

    return reconstructed_text, round(weighted_sum / total_weight, 4), word_count


class TesseractOCRProcessor:
    """Extracts text from digital PDFs, scanned PDFs, and images with confidence scoring."""

    def __init__(
        self,
        *,
        confidence_threshold: float | None = None,
        render_dpi: int = DEFAULT_OCR_DPI,
        min_native_text_chars: int = DEFAULT_MIN_NATIVE_TEXT_CHARS,
        default_language: str = "eng",
    ) -> None:
        if confidence_threshold is None:
            resolved_threshold = get_ocr_confidence_threshold()
        else:
            if not 0.0 <= confidence_threshold <= 1.0:
                raise ValueError(
                    f"confidence_threshold must be between 0.0 and 1.0, got {confidence_threshold}"
                )
            resolved_threshold = confidence_threshold

        if render_dpi <= 0:
            raise ValueError(f"render_dpi must be positive, got {render_dpi}")
        if min_native_text_chars < 0:
            raise ValueError(
                f"min_native_text_chars must be non-negative, got {min_native_text_chars}"
            )

        self.confidence_threshold = resolved_threshold
        self.render_dpi = render_dpi
        self.min_native_text_chars = min_native_text_chars
        self.default_language = default_language

    async def extract_text(
        self,
        source: bytes | Path,
        *,
        content_type: str,
        language: str | None = None,
    ) -> str:
        """Fulfill the domain ``OCRProcessor`` port by returning combined extracted text."""
        result = await self.extract_document(
            source,
            content_type=content_type,
            language=language,
        )
        return result.full_text

    async def extract_document(
        self,
        source: bytes | Path,
        *,
        content_type: str = "application/pdf",
        language: str | None = None,
    ) -> DocumentExtractionResult:
        """Extract per-page text, confidence scores, and low-confidence review warnings."""
        normalized_type = content_type.split(";", maxsplit=1)[0].strip().lower()
        target_language = language or self.default_language

        if normalized_type == "application/pdf":
            raw_bytes = self._read_source_bytes(source)
            return await asyncio.to_thread(
                self._extract_pdf_sync,
                raw_bytes,
                language=target_language,
            )

        if normalized_type in _SUPPORTED_IMAGE_TYPES:
            raw_bytes = self._read_source_bytes(source)
            return await asyncio.to_thread(
                self._extract_image_sync,
                raw_bytes,
                language=target_language,
            )

        raise ValidationError(f"Unsupported content type for OCR extraction: {content_type!r}")

    @staticmethod
    def _read_source_bytes(source: bytes | Path) -> bytes:
        if isinstance(source, Path):
            return source.read_bytes()
        return source

    def _build_ocr_page_result(
        self,
        *,
        page_number: int,
        image: Image.Image,
        language: str,
    ) -> PageExtractionResult:
        try:
            data = pytesseract.image_to_data(
                image,
                lang=language,
                output_type=Output.DICT,
            )
        except Exception as exc:
            raise ExternalProviderError(
                f"Tesseract OCR failed on page {page_number}: {exc}"
            ) from exc

        text, confidence, word_count = compute_word_weighted_confidence(data)
        low_confidence = confidence < self.confidence_threshold

        warnings: list[str] = []
        if word_count == 0:
            warnings.append(f"No readable text detected by OCR on page {page_number}.")
        if low_confidence:
            warnings.append(
                f"Low OCR confidence ({confidence:.2f} < {self.confidence_threshold:.2f}) "
                f"on page {page_number}; flagged for human review."
            )

        warning_tuple = tuple(warnings)
        metadata: dict[str, Any] = {
            "is_ocr": True,
            "low_confidence": low_confidence,
            "ocr_confidence": confidence,
            "confidence_threshold": self.confidence_threshold,
            "word_count": word_count,
            "warnings": list(warning_tuple),
        }
        return PageExtractionResult(
            page_number=page_number,
            text=text,
            confidence=confidence,
            is_ocr=True,
            low_confidence=low_confidence,
            word_count=word_count,
            warnings=warning_tuple,
            metadata=metadata,
        )

    def _extract_image_sync(self, raw_bytes: bytes, *, language: str) -> DocumentExtractionResult:
        try:
            with Image.open(io.BytesIO(raw_bytes)) as image:
                page = self._build_ocr_page_result(
                    page_number=1,
                    image=image.copy(),
                    language=language,
                )
        except ExternalProviderError:
            raise
        except Exception as exc:
            raise ExternalProviderError(f"Failed to read image for OCR: {exc}") from exc

        return DocumentExtractionResult(
            pages=(page,),
            avg_confidence=page.confidence,
            has_low_confidence_pages=page.low_confidence,
        )

    def _extract_pdf_sync(self, raw_bytes: bytes, *, language: str) -> DocumentExtractionResult:
        try:
            reader = PdfReader(io.BytesIO(raw_bytes))
        except Exception as exc:
            raise ExternalProviderError(f"Failed to open PDF for text extraction: {exc}") from exc

        pdf_doc: Any | None = None
        pages: list[PageExtractionResult] = []
        render_scale = self.render_dpi / 72.0

        try:
            for page_index, pdf_page in enumerate(reader.pages):
                page_number = page_index + 1
                native_text = (pdf_page.extract_text() or "").strip()

                if len(native_text) >= self.min_native_text_chars:
                    word_count = len(native_text.split())
                    pages.append(
                        PageExtractionResult(
                            page_number=page_number,
                            text=native_text,
                            confidence=1.0,
                            is_ocr=False,
                            low_confidence=False,
                            word_count=word_count,
                            warnings=(),
                            metadata={
                                "is_ocr": False,
                                "low_confidence": False,
                                "ocr_confidence": 1.0,
                                "word_count": word_count,
                                "warnings": [],
                            },
                        )
                    )
                    continue

                if pdf_doc is None:
                    try:
                        pdf_doc = pdfium.PdfDocument(raw_bytes)
                    except Exception as exc:
                        raise ExternalProviderError(
                            f"Failed to render PDF with pypdfium2 for OCR: {exc}"
                        ) from exc

                rendered_page = pdf_doc[page_index]
                bitmap = rendered_page.render(scale=render_scale)
                try:
                    pil_image = bitmap.to_pil()
                    pages.append(
                        self._build_ocr_page_result(
                            page_number=page_number,
                            image=pil_image,
                            language=language,
                        )
                    )
                finally:
                    rendered_page.close()
        finally:
            if pdf_doc is not None:
                pdf_doc.close()

        if not pages:
            return DocumentExtractionResult(
                pages=(),
                avg_confidence=0.0,
                has_low_confidence_pages=False,
            )

        avg_confidence = round(sum(p.confidence for p in pages) / len(pages), 4)
        has_low_confidence = any(p.low_confidence for p in pages)
        return DocumentExtractionResult(
            pages=tuple(pages),
            avg_confidence=avg_confidence,
            has_low_confidence_pages=has_low_confidence,
        )
