"""Domain layer: core entities, errors, and provider ports."""

from src.domain.errors import (
    ApprovalRequiredError,
    ConflictError,
    DomainError,
    EntityNotFoundError,
    ExternalProviderError,
    ValidationError,
)
from src.domain.models import (
    AgentRun,
    AgentRunStatus,
    ApprovalRequest,
    ApprovalStatus,
    Chunk,
    Citation,
    Document,
    DocumentStatus,
    ExportFormat,
    RetrievedChunk,
)
from src.domain.ports import (
    DocumentExporter,
    EmbeddingProvider,
    LLMProvider,
    OCRProcessor,
    VectorStore,
)

__all__ = [
    "AgentRun",
    "AgentRunStatus",
    "ApprovalRequest",
    "ApprovalRequiredError",
    "ApprovalStatus",
    "Chunk",
    "Citation",
    "ConflictError",
    "Document",
    "DocumentExporter",
    "DocumentStatus",
    "DomainError",
    "EmbeddingProvider",
    "EntityNotFoundError",
    "ExportFormat",
    "ExternalProviderError",
    "LLMProvider",
    "OCRProcessor",
    "RetrievedChunk",
    "ValidationError",
    "VectorStore",
]
