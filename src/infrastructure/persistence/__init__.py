"""PostgreSQL persistence layer using SQLAlchemy 2.0, pgvector, and Alembic."""

from src.infrastructure.persistence.base import Base
from src.infrastructure.persistence.config import (
    DEFAULT_EMBEDDING_DIMENSION,
    get_database_url,
    get_embedding_dimension,
)
from src.infrastructure.persistence.hybrid_vector_store import (
    DEFAULT_RRF_K,
    HybridVectorStore,
)
from src.infrastructure.persistence.models import (
    EMBEDDING_DIMENSION,
    VALID_DOCUMENT_STATUSES,
    ChunkRecord,
    DocumentRecord,
)
from src.infrastructure.persistence.session import (
    create_db_engine,
    create_session_factory,
)

__all__ = [
    "Base",
    "ChunkRecord",
    "DEFAULT_EMBEDDING_DIMENSION",
    "DEFAULT_RRF_K",
    "DocumentRecord",
    "EMBEDDING_DIMENSION",
    "HybridVectorStore",
    "VALID_DOCUMENT_STATUSES",
    "create_db_engine",
    "create_session_factory",
    "get_database_url",
    "get_embedding_dimension",
]
