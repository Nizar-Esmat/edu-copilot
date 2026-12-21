"""CLI seed command for ingesting a corpus directory or file into PostgreSQL.

Usage:
    python -m src.infrastructure.cli.ingest data/corpus
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from collections.abc import Sequence
from pathlib import Path

from src.application.ingestion import IngestionPipeline, IngestionReport
from src.infrastructure.ingestion import CorpusFileExtractor, SQLAlchemyIngestionRepository
from src.infrastructure.llm import create_embedding_provider
from src.infrastructure.persistence import create_session_factory


def build_default_ingestion_pipeline() -> IngestionPipeline:
    """Wire the default ingestion pipeline using environment configuration."""
    return IngestionPipeline(
        extractor=CorpusFileExtractor(),
        embedder=create_embedding_provider(),
        repository=SQLAlchemyIngestionRepository(create_session_factory()),
    )


def _format_report(report: IngestionReport) -> str:
    lines: list[str] = []
    for item in report.results:
        extra = f"chunks={item.chunk_count}"
        if item.ocr_avg_confidence is not None:
            extra += f" ocr_conf={item.ocr_avg_confidence:.2f}"
        if item.error_message:
            extra += f" error={item.error_message}"
        lines.append(f"[{item.status.upper():12}] {item.source_path} ({extra})")

    lines.append(
        "\nSummary: "
        f"indexed={report.indexed_count}, "
        f"skipped={report.skipped_count}, "
        f"needs_review={report.needs_review_count}, "
        f"failed={report.failed_count}"
    )
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """Parse arguments and run the corpus ingestion pipeline."""
    parser = argparse.ArgumentParser(
        prog="python -m src.infrastructure.cli.ingest",
        description="Idempotently ingest .md, .txt, and .pdf files into PostgreSQL + pgvector.",
    )
    parser.add_argument(
        "path",
        type=Path,
        help="Path to a corpus directory or single document file (e.g., data/corpus).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-extract and re-embed files even if content_hash is unchanged.",
    )
    args = parser.parse_args(argv)

    pipeline = build_default_ingestion_pipeline()
    report = asyncio.run(pipeline.ingest_path(args.path, force=args.force))
    print(_format_report(report))
    return 1 if report.failed_count > 0 else 0


if __name__ == "__main__":
    sys.exit(main())
