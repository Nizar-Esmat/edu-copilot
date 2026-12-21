"""SQLAlchemy repository adapter for atomic, idempotent document ingestion."""

from __future__ import annotations

import asyncio
from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, sessionmaker

from src.application.ingestion import ChunkDraft, ExtractedDocument
from src.infrastructure.persistence.models import ChunkRecord, DocumentRecord


class SQLAlchemyIngestionRepository:
    """Implements ``IngestionRepositoryPort`` on top of PostgreSQL + pgvector."""

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory

    async def get_by_source_path(self, source_path: str) -> tuple[UUID, str, str] | None:
        """Return ``(id, content_hash, status)`` for an existing document, if present."""
        return await asyncio.to_thread(self._get_by_source_path_sync, source_path)

    def _get_by_source_path_sync(self, source_path: str) -> tuple[UUID, str, str] | None:
        with self._session_factory() as session:
            stmt = select(
                DocumentRecord.id,
                DocumentRecord.content_hash,
                DocumentRecord.status,
            ).where(DocumentRecord.source_path == source_path)
            row = session.execute(stmt).first()
            if row is None:
                return None
            return (row[0], row[1], row[2])

    async def upsert_document_and_replace_chunks(
        self,
        *,
        doc: ExtractedDocument,
        chunks: Sequence[ChunkDraft],
        status: str,
        error_message: str | None = None,
    ) -> UUID:
        """Atomically upsert the document and replace all of its chunks in one transaction."""
        return await asyncio.to_thread(
            self._upsert_sync,
            doc=doc,
            chunks=chunks,
            status=status,
            error_message=error_message,
        )

    def _upsert_sync(
        self,
        *,
        doc: ExtractedDocument,
        chunks: Sequence[ChunkDraft],
        status: str,
        error_message: str | None,
    ) -> UUID:
        with self._session_factory() as session:
            with session.begin():
                existing = session.execute(
                    select(DocumentRecord).where(DocumentRecord.source_path == doc.source_path)
                ).scalar_one_or_none()

                if existing is None:
                    record = DocumentRecord(
                        source_path=doc.source_path,
                        content_hash=doc.content_hash,
                        title=doc.title,
                        course_code=doc.course_code,
                        doc_version=doc.doc_version,
                        format=doc.doc_format,
                        status=status,
                        ocr_avg_confidence=doc.ocr_avg_confidence,
                        error_message=error_message,
                    )
                    session.add(record)
                    session.flush()
                else:
                    record = existing
                    record.content_hash = doc.content_hash
                    record.title = doc.title
                    record.course_code = doc.course_code
                    record.doc_version = doc.doc_version
                    record.format = doc.doc_format
                    record.status = status
                    record.ocr_avg_confidence = doc.ocr_avg_confidence
                    record.error_message = error_message
                    session.execute(
                        delete(ChunkRecord).where(ChunkRecord.document_id == record.id)
                    )

                doc_id = record.id
                chunk_records = [
                    ChunkRecord(
                        document_id=doc_id,
                        chunk_index=chunk.chunk_index,
                        section_title=chunk.section_title,
                        page_number=chunk.page_number,
                        ocr_confidence=chunk.ocr_confidence,
                        content=chunk.content,
                        embedding=chunk.embedding,
                        metadata_={**chunk.metadata, "doc_id": str(doc_id)},
                    )
                    for chunk in chunks
                ]
                session.add_all(chunk_records)

            return doc_id

    async def mark_failed(
        self,
        *,
        source_path: str,
        content_hash: str,
        title: str,
        doc_format: str,
        error_message: str,
    ) -> None:
        """Record a failed ingestion status without modifying previously indexed chunks."""
        await asyncio.to_thread(
            self._mark_failed_sync,
            source_path=source_path,
            content_hash=content_hash,
            title=title,
            doc_format=doc_format,
            error_message=error_message,
        )

    def _mark_failed_sync(
        self,
        *,
        source_path: str,
        content_hash: str,
        title: str,
        doc_format: str,
        error_message: str,
    ) -> None:
        with self._session_factory() as session:
            with session.begin():
                existing = session.execute(
                    select(DocumentRecord).where(DocumentRecord.source_path == source_path)
                ).scalar_one_or_none()
                if existing is None:
                    session.add(
                        DocumentRecord(
                            source_path=source_path,
                            content_hash=content_hash,
                            title=title,
                            format=doc_format,
                            status="failed",
                            error_message=error_message,
                        )
                    )
                else:
                    existing.status = "failed"
                    existing.error_message = error_message
