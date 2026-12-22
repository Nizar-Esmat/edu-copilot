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
    VALID_AGENT_RUN_STATUSES,
    VALID_APPROVAL_STATUSES,
    VALID_DOCUMENT_STATUSES,
    VALID_MESSAGE_ROLES,
    VALID_USER_ROLES,
    AgentRunRecord,
    ApprovalRequestRecord,
    ChunkRecord,
    DocumentRecord,
    LLMUsageLogRecord,
    SessionMessageRecord,
    SessionRecord,
    UserRecord,
)
from src.infrastructure.persistence.session import (
    create_db_engine,
    create_session_factory,
)

__all__ = [
    "AgentRunRecord",
    "ApprovalRequestRecord",
    "Base",
    "ChunkRecord",
    "DEFAULT_EMBEDDING_DIMENSION",
    "DEFAULT_RRF_K",
    "DocumentRecord",
    "EMBEDDING_DIMENSION",
    "HybridVectorStore",
    "LLMUsageLogRecord",
    "SessionMessageRecord",
    "SessionRecord",
    "UserRecord",
    "VALID_AGENT_RUN_STATUSES",
    "VALID_APPROVAL_STATUSES",
    "VALID_DOCUMENT_STATUSES",
    "VALID_MESSAGE_ROLES",
    "VALID_USER_ROLES",
    "create_db_engine",
    "create_session_factory",
    "get_database_url",
    "get_embedding_dimension",
]
