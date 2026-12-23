"""Shared pure-application helpers for the D3 curriculum agents."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping, Sequence
from typing import Any
from uuid import UUID

from src.application.rag_qa import HybridSearchPort
from src.application.tool_registry import ToolRegistry
from src.domain.errors import ValidationError
from src.domain.models import (
    AgentRole,
    BloomLevel,
    Citation,
    DifficultyLevel,
    RetrievedChunk,
    ToolName,
)
from src.domain.ports import EmbeddingProvider

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)\s*```", re.DOTALL | re.IGNORECASE)

BLOOM_ACTION_VERBS: dict[BloomLevel, tuple[str, ...]] = {
    BloomLevel.REMEMBER: (
        "define",
        "list",
        "recall",
        "identify",
        "name",
        "state",
        "recognize",
        "select",
        "which of the following",
    ),
    BloomLevel.UNDERSTAND: (
        "explain",
        "describe",
        "summarize",
        "classify",
        "compare",
        "interpret",
        "paraphrase",
        "illustrate",
    ),
    BloomLevel.APPLY: (
        "apply",
        "implement",
        "execute",
        "use",
        "demonstrate",
        "configure",
        "solve",
        "deploy",
        "calculate",
        "given",
        "scenario",
    ),
    BloomLevel.ANALYZE: (
        "analyze",
        "diagnose",
        "differentiate",
        "investigate",
        "troubleshoot",
        "deconstruct",
        "root cause",
        "distinguish",
        "examine",
        "correlate",
    ),
    BloomLevel.EVALUATE: (
        "evaluate",
        "justify",
        "assess",
        "critique",
        "prioritize",
        "recommend",
        "trade-off",
        "tradeoff",
        "choose the best",
        "most appropriate",
    ),
    BloomLevel.CREATE: (
        "design",
        "architect",
        "construct",
        "develop",
        "propose",
        "author",
        "formulate",
        "build",
        "synthesize",
    ),
}

DEFAULT_BLOOM_FOR_DIFFICULTY: dict[DifficultyLevel, tuple[BloomLevel, ...]] = {
    DifficultyLevel.FOUNDATIONAL: (BloomLevel.REMEMBER, BloomLevel.UNDERSTAND, BloomLevel.APPLY),
    DifficultyLevel.INTERMEDIATE: (BloomLevel.UNDERSTAND, BloomLevel.APPLY, BloomLevel.ANALYZE),
    DifficultyLevel.ADVANCED: (BloomLevel.ANALYZE, BloomLevel.EVALUATE, BloomLevel.CREATE),
}


def parse_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from an LLM response."""
    candidate = raw_text.strip()
    fence_match = _JSON_FENCE_RE.search(candidate)
    if fence_match is not None:
        candidate = fence_match.group(1).strip()

    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as exc:
        start = candidate.find("{")
        if exc.msg != "Extra data" or start == -1:
            raise ValidationError(f"Agent returned invalid JSON: {exc.msg}") from exc
        try:
            parsed, _ = json.JSONDecoder().raw_decode(candidate, start)
        except json.JSONDecodeError as inner_exc:
            raise ValidationError(f"Agent returned invalid JSON: {inner_exc.msg}") from inner_exc

    if not isinstance(parsed, dict):
        raise ValidationError("Agent JSON output must be a top-level object.")
    return parsed


def parse_bloom_level(value: Any, *, default: BloomLevel = BloomLevel.APPLY) -> BloomLevel:
    """Normalize a string or enum value into a ``BloomLevel``."""
    if isinstance(value, BloomLevel):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        for level in BloomLevel:
            if level.value == normalized:
                return level
    return default


def parse_difficulty_level(
    value: Any,
    *,
    default: DifficultyLevel = DifficultyLevel.INTERMEDIATE,
) -> DifficultyLevel:
    """Normalize a string or enum value into a ``DifficultyLevel``."""
    if isinstance(value, DifficultyLevel):
        return value
    if isinstance(value, str):
        normalized = value.strip().lower()
        for level in DifficultyLevel:
            if level.value == normalized:
                return level
    return default


def build_citations_from_ids(
    raw_ids: Sequence[Any],
    chunk_map: Mapping[UUID, RetrievedChunk],
    *,
    max_excerpt_len: int = 240,
) -> list[Citation]:
    """Convert raw chunk ID strings into grounded ``Citation`` objects.

    Any ID that is not a valid UUID or not present in ``chunk_map`` is ignored
    so agents cannot emit fabricated citations.
    """
    citations: list[Citation] = []
    seen: set[UUID] = set()

    for raw_id in raw_ids:
        if isinstance(raw_id, UUID):
            chunk_uuid = raw_id
        elif isinstance(raw_id, str):
            try:
                chunk_uuid = UUID(raw_id.strip())
            except ValueError:
                continue
        else:
            continue

        if chunk_uuid in seen:
            continue
        chunk = chunk_map.get(chunk_uuid)
        if chunk is None:
            continue
        seen.add(chunk_uuid)

        excerpt = chunk.content.strip().replace("\n", " ")
        if len(excerpt) > max_excerpt_len:
            excerpt = excerpt[: max_excerpt_len - 3].rstrip() + "..."

        citations.append(
            Citation(
                document_id=chunk.document_id,
                chunk_id=chunk.chunk_id,
                excerpt=excerpt,
                page_number=chunk.page_number,
                score=chunk.rrf_score,
                label=chunk.section_title or chunk.source_path,
            )
        )

    return citations


async def search_corpus_chunks(
    *,
    agent_role: AgentRole,
    tool_registry: ToolRegistry,
    embedding_provider: EmbeddingProvider,
    vector_store: HybridSearchPort,
    query: str,
    top_k: int = 8,
    course_code: str | None = None,
    run_id: UUID | None = None,
) -> list[RetrievedChunk]:
    """Authorize ``search_corpus`` and execute hybrid retrieval."""
    tool_registry.authorize(agent_role, ToolName.SEARCH_CORPUS, run_id=run_id)
    query_embedding = await embedding_provider.embed_query(query)
    return await vector_store.hybrid_search(
        query_embedding,
        query_text=query,
        top_k=top_k,
        course_code=course_code,
    )


def evaluate_bloom_text(text: str, declared_level: BloomLevel) -> bool:
    """Return True when ``text`` contains verb/cue alignment with ``declared_level``."""
    lowered = text.lower()
    verbs = BLOOM_ACTION_VERBS[declared_level]
    return any(verb in lowered for verb in verbs)


def build_bloom_rubric_guidance(level: DifficultyLevel) -> dict[str, Any]:
    """Return structured Bloom's taxonomy guidance for a target difficulty level."""
    recommended = DEFAULT_BLOOM_FOR_DIFFICULTY[level]
    return {
        "difficulty_level": level.value,
        "recommended_bloom_levels": [b.value for b in recommended],
        "action_verbs": {b.value: list(BLOOM_ACTION_VERBS[b]) for b in recommended},
    }
