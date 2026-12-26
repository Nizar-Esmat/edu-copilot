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
from src.domain.ports import EmbeddingProvider, LLMProvider

_THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_OPENING_FENCE_RE = re.compile(r"^\s*```(?:json)?\s*\r?\n?", re.IGNORECASE)
_CLOSING_FENCE_RE = re.compile(r"\r?\n?\s*```\s*$")
_TRAILING_COMMA_RE = re.compile(r",(\s*[}\]])")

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


def _strip_outer_fence(text: str) -> str:
    """Strip an outer markdown code fence without touching nested fences inside strings."""
    stripped = text.strip()
    if not stripped.startswith("```"):
        return stripped
    without_open = _OPENING_FENCE_RE.sub("", stripped, count=1)
    return _CLOSING_FENCE_RE.sub("", without_open, count=1).strip()


def _try_decode_json_object(text: str) -> tuple[dict[str, Any] | None, str | None, bool]:
    """Attempt to decode a top-level JSON object from ``text``.

    Returns ``(parsed_dict, error_message, parsed_non_dict)``.
    """
    decoder = json.JSONDecoder(strict=False)
    last_error: str | None = None

    try:
        parsed = json.loads(text, strict=False)
    except json.JSONDecodeError as exc:
        last_error = exc.msg
    else:
        if isinstance(parsed, dict):
            return parsed, None, False
        return None, None, True

    idx = text.find("{")
    while idx != -1:
        try:
            parsed, _ = decoder.raw_decode(text, idx)
        except json.JSONDecodeError as inner_exc:
            last_error = inner_exc.msg
        else:
            if isinstance(parsed, dict):
                return parsed, None, False
        idx = text.find("{", idx + 1)

    return None, last_error, False


def parse_json_object(raw_text: str) -> dict[str, Any]:
    """Extract and parse a JSON object from an LLM response.

    Tolerates leading/trailing prose, ``<think>`` blocks, outer markdown code
    fences (even when JSON strings contain nested triple-backtick code blocks),
    unescaped control characters inside strings, and trailing commas.
    """
    cleaned = _THINK_BLOCK_RE.sub("", raw_text).strip()
    candidates = [cleaned]
    unfenced = _strip_outer_fence(cleaned)
    if unfenced != cleaned:
        candidates.insert(0, unfenced)

    last_error = "Expecting value"
    saw_non_dict = False

    for candidate in candidates:
        if not candidate:
            continue
        parsed, err, is_non_dict = _try_decode_json_object(candidate)
        if parsed is not None:
            return parsed
        if is_non_dict:
            saw_non_dict = True
        if err is not None:
            last_error = err

        without_trailing_commas = _TRAILING_COMMA_RE.sub(r"\1", candidate)
        if without_trailing_commas != candidate:
            parsed, err, is_non_dict = _try_decode_json_object(without_trailing_commas)
            if parsed is not None:
                return parsed
            if is_non_dict:
                saw_non_dict = True
            if err is not None:
                last_error = err

    if saw_non_dict:
        raise ValidationError("Agent JSON output must be a top-level object.")
    raise ValidationError(f"Agent returned invalid JSON: {last_error}")


async def generate_json_object(
    llm: LLMProvider,
    prompt: str,
    *,
    system_prompt: str,
    metadata: dict[str, Any] | None = None,
    temperature: float = 0.0,
) -> dict[str, Any]:
    """Call ``llm.generate`` expecting a JSON object, repairing once if JSON is invalid."""
    call_meta = dict(metadata or {})
    call_meta.setdefault("response_format", "json_object")

    raw = await llm.generate(
        prompt,
        system_prompt=system_prompt,
        temperature=temperature,
        metadata=call_meta,
    )
    try:
        return parse_json_object(raw)
    except ValidationError as exc:
        repair_prompt = (
            f"{prompt}\n\n"
            f"Your previous response could not be parsed as a valid JSON object ({exc.message}). "
            "Return ONLY a single valid JSON object matching the requested schema, "
            "with no prose, no markdown fences, and properly escaped strings."
        )
        repair_meta = dict(call_meta)
        repair_meta["json_repair"] = True
        repaired_raw = await llm.generate(
            repair_prompt,
            system_prompt=system_prompt,
            temperature=0.0,
            metadata=repair_meta,
        )
        return parse_json_object(repaired_raw)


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
