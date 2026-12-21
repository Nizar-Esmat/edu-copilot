"""Infrastructure adapters for the staged document ingestion pipeline."""

from src.infrastructure.ingestion.extractor import CorpusFileExtractor
from src.infrastructure.ingestion.repository import SQLAlchemyIngestionRepository

__all__ = [
    "CorpusFileExtractor",
    "SQLAlchemyIngestionRepository",
]
