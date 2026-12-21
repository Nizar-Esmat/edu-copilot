"""Config-driven LLM and embedding provider adapters with explicit fallback chains."""

from src.infrastructure.llm.config import (
    DEFAULT_EMBEDDING_MODEL,
    DEFAULT_LLM_BASE_URL,
    DEFAULT_LLM_MODEL,
    DEFAULT_OLLAMA_BASE_URL,
    DEFAULT_OLLAMA_EMBEDDING_MODEL,
    DEFAULT_OLLAMA_LLM_MODEL,
    LLMSettings,
)
from src.infrastructure.llm.factory import create_embedding_provider, create_llm_provider
from src.infrastructure.llm.providers import (
    FallbackEmbeddingProvider,
    FallbackLLMProvider,
    HashEmbeddingProvider,
    OllamaEmbeddingProvider,
    OllamaLLMProvider,
    OpenAICompatibleEmbeddingProvider,
    OpenAICompatibleLLMProvider,
)

__all__ = [
    "DEFAULT_EMBEDDING_MODEL",
    "DEFAULT_LLM_BASE_URL",
    "DEFAULT_LLM_MODEL",
    "DEFAULT_OLLAMA_BASE_URL",
    "DEFAULT_OLLAMA_EMBEDDING_MODEL",
    "DEFAULT_OLLAMA_LLM_MODEL",
    "FallbackEmbeddingProvider",
    "FallbackLLMProvider",
    "HashEmbeddingProvider",
    "LLMSettings",
    "OllamaEmbeddingProvider",
    "OllamaLLMProvider",
    "OpenAICompatibleEmbeddingProvider",
    "OpenAICompatibleLLMProvider",
    "create_embedding_provider",
    "create_llm_provider",
]
