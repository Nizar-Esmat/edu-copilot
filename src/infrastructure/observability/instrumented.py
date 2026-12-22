"""Decorators recording correlation ID, tokens, latency, and cost for providers."""

from __future__ import annotations

import time
from collections.abc import Sequence
from typing import Any
from uuid import UUID

from src.domain.ports import EmbeddingProvider, LLMProvider
from src.infrastructure.observability.context import get_or_create_correlation_id
from src.infrastructure.observability.ledger import (
    LLMUsageEntry,
    LLMUsageStore,
    estimate_cost_usd,
)


def _estimate_tokens(text: str) -> int:
    """Approximate token count (~4 chars/token) when provider omits usage metadata."""
    cleaned = text.strip()
    if not cleaned:
        return 0
    return max(1, (len(cleaned) + 3) // 4)


def _parse_run_id(metadata: dict[str, Any] | None) -> UUID | None:
    if not metadata:
        return None
    raw = metadata.get("run_id")
    if isinstance(raw, UUID):
        return raw
    if isinstance(raw, str):
        try:
            return UUID(raw)
        except ValueError:
            return None
    return None


class TracedLLMProvider:
    """Wraps an ``LLMProvider`` to record every call into ``LLMUsageStore``."""

    def __init__(
        self,
        inner: LLMProvider,
        usage_store: LLMUsageStore,
        *,
        provider_name: str = "configured",
        model_name: str = "unknown",
    ) -> None:
        self._inner = inner
        self._usage_store = usage_store
        self._provider_name = provider_name
        self._model_name = model_name

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        correlation_id = get_or_create_correlation_id()
        merged_meta = dict(metadata or {})
        merged_meta["correlation_id"] = correlation_id
        started = time.perf_counter()
        output = await self._inner.generate(
            prompt,
            system_prompt=system_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            metadata=merged_meta,
        )
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        prompt_tokens = _estimate_tokens((system_prompt or "") + "\n" + prompt)
        completion_tokens = _estimate_tokens(output)
        total_tokens = prompt_tokens + completion_tokens
        cost = estimate_cost_usd(self._model_name, prompt_tokens, completion_tokens)

        self._usage_store.record(
            LLMUsageEntry(
                correlation_id=correlation_id,
                run_id=_parse_run_id(merged_meta),
                agent_role=(
                    str(merged_meta["agent_role"])
                    if merged_meta.get("agent_role") is not None
                    else None
                ),
                operation="generate",
                provider=self._provider_name,
                model=self._model_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=latency_ms,
                estimated_cost_usd=cost,
                metadata=merged_meta,
            )
        )
        return output


class TracedEmbeddingProvider:
    """Wraps an ``EmbeddingProvider`` to record token/latency/cost metrics."""

    def __init__(
        self,
        inner: EmbeddingProvider,
        usage_store: LLMUsageStore,
        *,
        provider_name: str = "configured",
        model_name: str = "unknown",
    ) -> None:
        self._inner = inner
        self._usage_store = usage_store
        self._provider_name = provider_name
        self._model_name = model_name

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        correlation_id = get_or_create_correlation_id()
        started = time.perf_counter()
        vectors = await self._inner.embed_texts(texts)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        prompt_tokens = sum(_estimate_tokens(t) for t in texts)
        self._usage_store.record(
            LLMUsageEntry(
                correlation_id=correlation_id,
                operation="embed_texts",
                provider=self._provider_name,
                model=self._model_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=0,
                total_tokens=prompt_tokens,
                latency_ms=latency_ms,
                estimated_cost_usd=estimate_cost_usd(self._model_name, prompt_tokens, 0),
                metadata={"batch_size": len(texts)},
            )
        )
        return vectors

    async def embed_query(self, query: str) -> list[float]:
        correlation_id = get_or_create_correlation_id()
        started = time.perf_counter()
        vector = await self._inner.embed_query(query)
        latency_ms = round((time.perf_counter() - started) * 1000.0, 2)
        prompt_tokens = _estimate_tokens(query)
        self._usage_store.record(
            LLMUsageEntry(
                correlation_id=correlation_id,
                operation="embed_query",
                provider=self._provider_name,
                model=self._model_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=0,
                total_tokens=prompt_tokens,
                latency_ms=latency_ms,
                estimated_cost_usd=estimate_cost_usd(self._model_name, prompt_tokens, 0),
            )
        )
        return vector
