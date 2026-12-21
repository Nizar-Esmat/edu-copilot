"""Config-driven factories for LLM and embedding providers.

Default fallback chain:
    primary hosted (``openai``) -> local Ollama (``ollama``) -> explicit ``ExternalProviderError``

Set ``EMBEDDING_PROVIDER=hash`` for deterministic offline embeddings in CI/testing
without requiring API keys or a running Ollama server.
"""

from __future__ import annotations

import httpx

from src.domain.ports import EmbeddingProvider, LLMProvider
from src.infrastructure.llm.config import LLMSettings
from src.infrastructure.llm.providers import (
    FallbackEmbeddingProvider,
    FallbackLLMProvider,
    HashEmbeddingProvider,
    OllamaEmbeddingProvider,
    OllamaLLMProvider,
    OpenAICompatibleEmbeddingProvider,
    OpenAICompatibleLLMProvider,
)


def _build_single_llm_provider(
    name: str,
    settings: LLMSettings,
    *,
    client: httpx.AsyncClient | None,
) -> LLMProvider:
    if name == "openai":
        return OpenAICompatibleLLMProvider(
            base_url=settings.llm_base_url,
            api_key=settings.llm_api_key,
            model=settings.llm_model,
            timeout_seconds=settings.request_timeout_seconds,
            client=client,
        )
    if name == "ollama":
        return OllamaLLMProvider(
            base_url=settings.ollama_base_url,
            model=settings.ollama_llm_model,
            timeout_seconds=settings.request_timeout_seconds,
            client=client,
        )
    raise ValueError(f"Unsupported LLM provider: {name!r}. Expected 'openai' or 'ollama'.")


def _build_single_embedding_provider(
    name: str,
    settings: LLMSettings,
    *,
    client: httpx.AsyncClient | None,
) -> EmbeddingProvider:
    if name == "openai":
        return OpenAICompatibleEmbeddingProvider(
            base_url=settings.embedding_base_url,
            api_key=settings.embedding_api_key,
            model=settings.embedding_model,
            timeout_seconds=settings.request_timeout_seconds,
            client=client,
        )
    if name == "ollama":
        return OllamaEmbeddingProvider(
            base_url=settings.ollama_base_url,
            model=settings.ollama_embedding_model,
            timeout_seconds=settings.request_timeout_seconds,
            client=client,
        )
    if name == "hash":
        return HashEmbeddingProvider(dimension=settings.embedding_dimension)
    raise ValueError(
        f"Unsupported embedding provider: {name!r}. Expected 'openai', 'ollama', or 'hash'."
    )


def create_llm_provider(
    settings: LLMSettings | None = None,
    *,
    client: httpx.AsyncClient | None = None,
) -> LLMProvider:
    """Create the configured LLM provider with optional fallback chain."""
    resolved = settings or LLMSettings.from_env()
    primary = _build_single_llm_provider(resolved.llm_provider, resolved, client=client)

    fallback_name = resolved.llm_fallback_provider
    if fallback_name and fallback_name != resolved.llm_provider:
        fallback = _build_single_llm_provider(fallback_name, resolved, client=client)
        return FallbackLLMProvider([(resolved.llm_provider, primary), (fallback_name, fallback)])

    return primary


def create_embedding_provider(
    settings: LLMSettings | None = None,
    *,
    client: httpx.AsyncClient | None = None,
) -> EmbeddingProvider:
    """Create the configured embedding provider with optional fallback chain."""
    resolved = settings or LLMSettings.from_env()
    primary = _build_single_embedding_provider(
        resolved.embedding_provider,
        resolved,
        client=client,
    )

    fallback_name = resolved.embedding_fallback_provider
    if (
        resolved.embedding_provider != "hash"
        and fallback_name
        and fallback_name != resolved.embedding_provider
    ):
        fallback = _build_single_embedding_provider(fallback_name, resolved, client=client)
        return FallbackEmbeddingProvider(
            [(resolved.embedding_provider, primary), (fallback_name, fallback)]
        )

    return primary
