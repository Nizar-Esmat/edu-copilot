"""Unit tests for config-driven LLM and embedding provider adapters."""

from __future__ import annotations

import asyncio
import math

import httpx
import pytest
from src.domain.errors import ExternalProviderError
from src.domain.ports import EmbeddingProvider, LLMProvider
from src.infrastructure.llm import (
    FallbackEmbeddingProvider,
    FallbackLLMProvider,
    HashEmbeddingProvider,
    LLMSettings,
    create_embedding_provider,
    create_llm_provider,
)


def test_hash_embedding_provider_is_deterministic_and_normalized() -> None:
    provider = HashEmbeddingProvider(dimension=128)
    assert isinstance(provider, EmbeddingProvider)

    first = asyncio.run(provider.embed_query("Bloom's taxonomy SE-301 rubric"))
    second = asyncio.run(provider.embed_query("Bloom's taxonomy SE-301 rubric"))
    empty = asyncio.run(provider.embed_query("   "))

    assert first == second
    assert len(first) == 128
    assert math.isclose(math.sqrt(sum(v * v for v in first)), 1.0, abs_tol=1e-4)
    assert empty == [0.0] * 128


def test_llm_fallback_chain_falls_back_from_hosted_to_ollama() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if request.url.host == "api.example.com":
            return httpx.Response(503, json={"error": "rate limited"})
        return httpx.Response(200, json={"message": {"content": "ollama reply"}})

    async def _run() -> str:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            settings = LLMSettings(
                llm_provider="openai",
                llm_fallback_provider="ollama",
                llm_base_url="https://api.example.com/v1",
                llm_api_key="test-key",
                ollama_base_url="http://ollama:11434",
            )
            provider = create_llm_provider(settings, client=client)
            assert isinstance(provider, FallbackLLMProvider)
            assert isinstance(provider, LLMProvider)
            return await provider.generate("Hello")

    result = asyncio.run(_run())
    assert result == "ollama reply"
    assert calls == [
        "https://api.example.com/v1/chat/completions",
        "http://ollama:11434/api/chat",
    ]


def test_llm_fallback_chain_raises_domain_error_when_all_fail() -> None:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(500, text="server down")

    async def _run() -> None:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            settings = LLMSettings(
                llm_provider="openai",
                llm_fallback_provider="ollama",
                llm_base_url="https://api.example.com/v1",
                llm_api_key=None,
                ollama_base_url="http://localhost:11434",
            )
            provider = create_llm_provider(settings, client=client)
            await provider.generate("Hello")

    with pytest.raises(ExternalProviderError, match="All configured LLM providers failed") as exc:
        asyncio.run(_run())

    assert "openai" in exc.value.message
    assert "ollama" in exc.value.message


def test_embedding_fallback_chain_falls_back_from_hosted_to_ollama() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if request.url.host == "api.example.com":
            return httpx.Response(429, json={"error": "quota exceeded"})
        return httpx.Response(200, json={"embeddings": [[0.1, 0.2], [0.3, 0.4]]})

    async def _run() -> list[list[float]]:
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
            settings = LLMSettings(
                embedding_provider="openai",
                embedding_fallback_provider="ollama",
                embedding_base_url="https://api.example.com/v1",
                embedding_api_key="test-key",
                ollama_base_url="http://ollama:11434",
            )
            provider = create_embedding_provider(settings, client=client)
            assert isinstance(provider, FallbackEmbeddingProvider)
            assert isinstance(provider, EmbeddingProvider)
            return await provider.embed_texts(["chunk 1", "chunk 2"])

    vectors = asyncio.run(_run())
    assert vectors == [[0.1, 0.2], [0.3, 0.4]]
    assert calls == [
        "https://api.example.com/v1/embeddings",
        "http://ollama:11434/api/embed",
    ]


def test_factory_returns_hash_embedder_for_ci_mode(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("EMBEDDING_PROVIDER", "hash")
    monkeypatch.setenv("EMBEDDING_DIMENSION", "64")
    provider = create_embedding_provider()
    assert isinstance(provider, HashEmbeddingProvider)
    assert provider.dimension == 64
