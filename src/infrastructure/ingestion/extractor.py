"""Corpus file extractor supporting Markdown, plain text, and digital/scanned PDFs."""

from __future__ import annotations

from pathlib import Path

from src.application.ingestion import (
    ExtractedDocument,
    ExtractedPage,
    compute_sha256,
    normalize_source_path,
    parse_document_metadata,
)
from src.domain.errors import ValidationError
from src.infrastructure.ocr import TesseractOCRProcessor


class CorpusFileExtractor:
    """Implements ``DocumentExtractorPort`` for ``.md``, ``.txt``, and ``.pdf`` files."""

    def __init__(self, *, ocr_processor: TesseractOCRProcessor | None = None) -> None:
        self._ocr_processor = ocr_processor or TesseractOCRProcessor()

    async def extract(self, path: Path) -> ExtractedDocument:
        """Extract pages, metadata, and OCR confidence from ``path``."""
        suffix = path.suffix.lower()
        source_key = normalize_source_path(path)
        content_hash = compute_sha256(path)

        if suffix in {".md", ".txt"}:
            raw_text = path.read_text(encoding="utf-8", errors="replace")
            title, course_code, doc_version = parse_document_metadata(path, raw_text)
            page = ExtractedPage(
                page_number=None,
                text=raw_text,
                confidence=1.0,
                is_ocr=False,
                low_confidence=False,
            )
            return ExtractedDocument(
                source_path=source_key,
                content_hash=content_hash,
                title=title,
                course_code=course_code,
                doc_version=doc_version,
                doc_format=suffix.lstrip("."),
                pages=(page,),
                ocr_avg_confidence=None,
                has_low_confidence_pages=False,
            )

        if suffix == ".pdf":
            result = await self._ocr_processor.extract_document(
                path,
                content_type="application/pdf",
            )
            title, course_code, doc_version = parse_document_metadata(path, result.full_text)
            pages = tuple(
                ExtractedPage(
                    page_number=page.page_number,
                    text=page.text,
                    confidence=page.confidence,
                    is_ocr=page.is_ocr,
                    low_confidence=page.low_confidence,
                    warnings=page.warnings,
                    metadata=dict(page.metadata),
                )
                for page in result.pages
            )
            return ExtractedDocument(
                source_path=source_key,
                content_hash=content_hash,
                title=title,
                course_code=course_code,
                doc_version=doc_version,
                doc_format="pdf",
                pages=pages,
                ocr_avg_confidence=result.avg_confidence,
                has_low_confidence_pages=result.has_low_confidence_pages,
            )

        raise ValidationError(f"Unsupported corpus file extension: {suffix!r}")
