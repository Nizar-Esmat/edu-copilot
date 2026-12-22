"""Token and estimated USD cost ledger for LLM and embedding calls (FR-9)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol
from uuid import UUID, uuid4

# Pricing in USD per 1,000,000 tokens: (prompt_rate, completion_rate).
# Local / Ollama / offline hash models default to $0.0.
_MODEL_PRICING_PER_1M: dict[str, tuple[float, float]] = {
    "gpt-4o-mini": (0.15, 0.60),
    "gpt-4o": (2.50, 10.00),
    "gpt-4.1-mini": (0.40, 1.60),
    "text-embedding-3-small": (0.02, 0.0),
    "text-embedding-3-large": (0.13, 0.0),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-2.5-flash": (0.15, 0.60),
}


def estimate_cost_usd(
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
) -> float:
    """Estimate USD cost for an LLM or embedding call from token counts."""
    normalized = model.strip().lower()
    rates = _MODEL_PRICING_PER_1M.get(normalized, (0.0, 0.0))
    prompt_cost = (max(0, prompt_tokens) / 1_000_000.0) * rates[0]
    completion_cost = (max(0, completion_tokens) / 1_000_000.0) * rates[1]
    return round(prompt_cost + completion_cost, 8)


@dataclass(frozen=True, slots=True)
class LLMUsageEntry:
    """Persisted record of a single LLM or embedding call's tokens, latency, and cost."""

    correlation_id: str
    model: str
    provider: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: float
    estimated_cost_usd: float
    id: UUID = field(default_factory=uuid4)
    run_id: UUID | None = None
    agent_role: str | None = None
    operation: str = "generate"
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))

    def to_dict(self) -> dict[str, Any]:
        """Serialize entry into a JSON-compatible dictionary."""
        return {
            "id": str(self.id),
            "correlation_id": self.correlation_id,
            "run_id": str(self.run_id) if self.run_id is not None else None,
            "agent_role": self.agent_role,
            "operation": self.operation,
            "provider": self.provider,
            "model": self.model,
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "latency_ms": self.latency_ms,
            "estimated_cost_usd": self.estimated_cost_usd,
            "metadata": self.metadata,
            "created_at": self.created_at.isoformat(),
        }


def summarize_usage(entries: list[LLMUsageEntry]) -> dict[str, Any]:
    """Compute aggregate token, latency, and USD cost totals for a set of entries."""
    prompt_tokens = sum(e.prompt_tokens for e in entries)
    completion_tokens = sum(e.completion_tokens for e in entries)
    total_tokens = sum(e.total_tokens for e in entries)
    total_cost_usd = round(sum(e.estimated_cost_usd for e in entries), 8)
    total_latency_ms = round(sum(e.latency_ms for e in entries), 2)
    return {
        "call_count": len(entries),
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "total_latency_ms": total_latency_ms,
        "estimated_cost_usd": total_cost_usd,
    }


class LLMUsageStore(Protocol):
    """Persistence port for ``llm_usage_logs`` entries (FR-9)."""

    def record(self, entry: LLMUsageEntry) -> None:
        """Persist a single usage log entry."""
        ...

    def list_by_correlation_id(self, correlation_id: str) -> list[LLMUsageEntry]:
        """Return ordered entries matching ``correlation_id``."""
        ...

    def list_by_run_id(self, run_id: UUID) -> list[LLMUsageEntry]:
        """Return ordered entries matching ``run_id``."""
        ...


class InMemoryLLMUsageStore:
    """In-memory usage ledger for unit tests and local API execution."""

    def __init__(self) -> None:
        self._entries: list[LLMUsageEntry] = []

    def record(self, entry: LLMUsageEntry) -> None:
        self._entries.append(entry)

    def list_by_correlation_id(self, correlation_id: str) -> list[LLMUsageEntry]:
        return [e for e in self._entries if e.correlation_id == correlation_id]

    def list_by_run_id(self, run_id: UUID) -> list[LLMUsageEntry]:
        return [e for e in self._entries if e.run_id == run_id]
