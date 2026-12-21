"""Configuration helpers for LLM and embedding provider adapters."""

from __future__ import annotations

import os
from dataclasses import dataclass

from src.infrastructure.persistence.config import get_embedding_dimension

DEFAULT_LLM_BASE_URL = "https://api.openai.com/v1"
DEFAULT_LLM_MODEL = "gpt-4o-mini"
DEFAULT_EMBEDDING_MODEL = "text-embedding-3-small"
DEFAULT_OLLAMA_BASE_URL = "http://localhost:11434"
DEFAULT_OLLAMA_LLM_MODEL = "llama3.2:3b"
DEFAULT_OLLAMA_EMBEDDING_MODEL = "nomic-embed-text"
DEFAULT_TIMEOUT_SECONDS = 30.0


def _optional_env(name: str, default: str | None = None) -> str | None:
    raw = os.getenv(name)
    if raw is None:
        return default
    stripped = raw.strip()
    if not stripped or stripped.lower() == "none":
        return None
    return stripped


@dataclass(frozen=True, slots=True)
class LLMSettings:
    """Resolved environment configuration for LLM and embedding providers."""

    llm_provider: str = "openai"
    llm_fallback_provider: str | None = "ollama"
    llm_base_url: str = DEFAULT_LLM_BASE_URL
    llm_api_key: str | None = None
    llm_model: str = DEFAULT_LLM_MODEL

    embedding_provider: str = "hash"
    embedding_fallback_provider: str | None = "ollama"
    embedding_base_url: str = DEFAULT_LLM_BASE_URL
    embedding_api_key: str | None = None
    embedding_model: str = DEFAULT_EMBEDDING_MODEL
    embedding_dimension: int = 384

    ollama_base_url: str = DEFAULT_OLLAMA_BASE_URL
    ollama_llm_model: str = DEFAULT_OLLAMA_LLM_MODEL
    ollama_embedding_model: str = DEFAULT_OLLAMA_EMBEDDING_MODEL
    request_timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_env(cls) -> LLMSettings:
        """Load provider settings from environment variables."""
        raw_timeout = os.getenv("LLM_TIMEOUT_SECONDS", str(DEFAULT_TIMEOUT_SECONDS)).strip()
        try:
            timeout = float(raw_timeout)
        except ValueError as exc:
            raise ValueError(f"Invalid LLM_TIMEOUT_SECONDS value: {raw_timeout!r}") from exc
        if timeout <= 0:
            raise ValueError(f"LLM_TIMEOUT_SECONDS must be positive, got {timeout}")

        llm_api_key = _optional_env("LLM_API_KEY") or _optional_env("OPENAI_API_KEY")
        llm_base_url = os.getenv("LLM_BASE_URL", DEFAULT_LLM_BASE_URL).strip().rstrip("/")
        embedding_api_key = _optional_env("EMBEDDING_API_KEY") or llm_api_key
        embedding_base_url = os.getenv("EMBEDDING_BASE_URL", llm_base_url).strip().rstrip("/")

        llm_provider = os.getenv("LLM_PROVIDER", "openai").strip().lower()
        llm_fallback = _optional_env("LLM_FALLBACK_PROVIDER", "ollama")
        embedding_provider = os.getenv("EMBEDDING_PROVIDER", "hash").strip().lower()
        embedding_fallback = _optional_env("EMBEDDING_FALLBACK_PROVIDER", "ollama")

        return cls(
            llm_provider=llm_provider,
            llm_fallback_provider=llm_fallback.lower() if llm_fallback else None,
            llm_base_url=llm_base_url,
            llm_api_key=llm_api_key,
            llm_model=os.getenv("LLM_MODEL", DEFAULT_LLM_MODEL).strip(),
            embedding_provider=embedding_provider,
            embedding_fallback_provider=(
                embedding_fallback.lower() if embedding_fallback else None
            ),
            embedding_base_url=embedding_base_url,
            embedding_api_key=embedding_api_key,
            embedding_model=os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL).strip(),
            embedding_dimension=get_embedding_dimension(),
            ollama_base_url=(
                os.getenv("OLLAMA_BASE_URL", DEFAULT_OLLAMA_BASE_URL).strip().rstrip("/")
            ),
            ollama_llm_model=os.getenv("OLLAMA_LLM_MODEL", DEFAULT_OLLAMA_LLM_MODEL).strip(),
            ollama_embedding_model=(
                os.getenv("OLLAMA_EMBEDDING_MODEL", DEFAULT_OLLAMA_EMBEDDING_MODEL).strip()
            ),
            request_timeout_seconds=timeout,
        )
