"""Concrete LLMProvider and EmbeddingProvider adapters with explicit fallback chains.

Fallback chain:
    primary hosted (OpenAI-compatible API) -> local Ollama -> explicit ExternalProviderError

For deterministic CI and offline tests without API keys or a running Ollama service,
``HashEmbeddingProvider`` implements ``EmbeddingProvider`` locally using SHA-256 hashing.
"""

from __future__ import annotations

import hashlib
import logging
import math
import re
from collections.abc import Sequence
from typing import Any

import httpx

from src.domain.errors import ExternalProviderError
from src.domain.ports import EmbeddingProvider, LLMProvider

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]+")


def _extract_error_detail(response: httpx.Response) -> str:
    try:
        body = response.json()
        if isinstance(body, dict) and "error" in body:
            return str(body["error"])
    except ValueError:
        pass
    return response.text[:200] or f"HTTP {response.status_code}"


class OpenAICompatibleLLMProvider:
    """Calls any OpenAI-compatible ``/chat/completions`` endpoint using ``httpx``."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        model: str,
        timeout_seconds: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._client = client

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Generate a completion via the configured OpenAI-compatible API."""
        if not self.api_key:
            raise ExternalProviderError(
                "Hosted LLM provider API key is not configured (set LLM_API_KEY or OPENAI_API_KEY)."
            )

        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        wants_json = bool(metadata and metadata.get("response_format") == "json_object")
        if wants_json:
            payload["response_format"] = {"type": "json_object"}

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/chat/completions"

        async def _post(body: dict[str, Any]) -> httpx.Response:
            if self._client is not None:
                return await self._client.post(
                    url,
                    json=body,
                    headers=headers,
                    timeout=self.timeout_seconds,
                )
            async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                return await client.post(url, json=body, headers=headers)

        try:
            response = await _post(payload)
            if (
                wants_json
                and response.status_code == 400
                and "response_format" in _extract_error_detail(response).lower()
            ):
                fallback_payload = dict(payload)
                fallback_payload.pop("response_format", None)
                response = await _post(fallback_payload)
        except httpx.HTTPError as exc:
            raise ExternalProviderError(f"Hosted LLM request failed: {exc}") from exc

        if response.status_code >= 400:
            detail = _extract_error_detail(response)
            raise ExternalProviderError(
                f"Hosted LLM returned HTTP {response.status_code}: {detail}"
            )

        try:
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise ExternalProviderError(f"Malformed hosted LLM response payload: {exc}") from exc

        if not isinstance(content, str):
            raise ExternalProviderError("Hosted LLM response content was not a string.")
        return content


class OllamaLLMProvider:
    """Calls a local Ollama ``/api/chat`` endpoint using ``httpx``."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._client = client

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Generate a completion via the configured Ollama instance."""
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        options: dict[str, Any] = {"temperature": temperature}
        if max_tokens is not None:
            options["num_predict"] = max_tokens

        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": options,
        }
        if metadata and metadata.get("response_format") == "json_object":
            payload["format"] = "json"
        url = f"{self.base_url}/api/chat"

        try:
            if self._client is not None:
                response = await self._client.post(url, json=payload, timeout=self.timeout_seconds)
            else:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    response = await client.post(url, json=payload)
        except httpx.HTTPError as exc:
            raise ExternalProviderError(f"Ollama LLM request failed: {exc}") from exc

        if response.status_code >= 400:
            detail = _extract_error_detail(response)
            raise ExternalProviderError(
                f"Ollama LLM returned HTTP {response.status_code}: {detail}"
            )

        try:
            data = response.json()
            content = data["message"]["content"]
        except (ValueError, KeyError, TypeError) as exc:
            raise ExternalProviderError(f"Malformed Ollama LLM response payload: {exc}") from exc

        if not isinstance(content, str):
            raise ExternalProviderError("Ollama LLM response content was not a string.")
        return content


class FallbackLLMProvider:
    """Executes an ordered chain of LLM providers (e.g., hosted -> Ollama -> domain error)."""

    def __init__(self, providers: Sequence[tuple[str, LLMProvider]]) -> None:
        if not providers:
            raise ValueError("FallbackLLMProvider requires at least one provider.")
        self.providers = tuple(providers)

    async def generate(
        self,
        prompt: str,
        *,
        system_prompt: str | None = None,
        temperature: float = 0.0,
        max_tokens: int | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> str:
        """Try each provider in order, raising ``ExternalProviderError`` if all fail."""
        failures: list[str] = []
        for name, provider in self.providers:
            try:
                return await provider.generate(
                    prompt,
                    system_prompt=system_prompt,
                    temperature=temperature,
                    max_tokens=max_tokens,
                    metadata=metadata,
                )
            except ExternalProviderError as exc:
                logger.warning("LLM provider '%s' failed; trying next fallback: %s", name, exc)
                failures.append(f"{name}: {exc.message}")

        summary = "; ".join(failures)
        raise ExternalProviderError(f"All configured LLM providers failed ({summary}).")


class OpenAICompatibleEmbeddingProvider:
    """Calls any OpenAI-compatible ``/embeddings`` endpoint using ``httpx``."""

    def __init__(
        self,
        *,
        base_url: str,
        api_key: str | None,
        model: str,
        timeout_seconds: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._client = client

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a batch of texts, preserving input order."""
        if not texts:
            return []
        if not self.api_key:
            raise ExternalProviderError(
                "Hosted embedding provider API key is not configured "
                "(set EMBEDDING_API_KEY, LLM_API_KEY, or OPENAI_API_KEY)."
            )

        payload: dict[str, Any] = {
            "model": self.model,
            "input": list(texts),
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/embeddings"

        try:
            if self._client is not None:
                response = await self._client.post(
                    url,
                    json=payload,
                    headers=headers,
                    timeout=self.timeout_seconds,
                )
            else:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    response = await client.post(url, json=payload, headers=headers)
        except httpx.HTTPError as exc:
            raise ExternalProviderError(f"Hosted embedding request failed: {exc}") from exc

        if response.status_code >= 400:
            detail = _extract_error_detail(response)
            raise ExternalProviderError(
                f"Hosted embedding API returned HTTP {response.status_code}: {detail}"
            )

        try:
            items = sorted(response.json()["data"], key=lambda item: int(item["index"]))
            vectors = [[float(value) for value in item["embedding"]] for item in items]
        except (ValueError, KeyError, TypeError) as exc:
            raise ExternalProviderError(
                f"Malformed hosted embedding response payload: {exc}"
            ) from exc

        if len(vectors) != len(texts):
            raise ExternalProviderError(
                f"Hosted embedding API returned {len(vectors)} vectors for {len(texts)} inputs."
            )
        return vectors

    async def embed_query(self, query: str) -> list[float]:
        """Embed a single search query."""
        return (await self.embed_texts([query]))[0]


class OllamaEmbeddingProvider:
    """Calls a local Ollama ``/api/embed`` endpoint using ``httpx``."""

    def __init__(
        self,
        *,
        base_url: str,
        model: str,
        timeout_seconds: float = 30.0,
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self._client = client

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a batch of texts via Ollama, preserving input order."""
        if not texts:
            return []

        payload: dict[str, Any] = {
            "model": self.model,
            "input": list(texts),
        }
        url = f"{self.base_url}/api/embed"

        try:
            if self._client is not None:
                response = await self._client.post(url, json=payload, timeout=self.timeout_seconds)
            else:
                async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
                    response = await client.post(url, json=payload)
        except httpx.HTTPError as exc:
            raise ExternalProviderError(f"Ollama embedding request failed: {exc}") from exc

        if response.status_code >= 400:
            detail = _extract_error_detail(response)
            raise ExternalProviderError(
                f"Ollama embedding API returned HTTP {response.status_code}: {detail}"
            )

        try:
            raw_embeddings = response.json()["embeddings"]
            vectors = [[float(value) for value in vec] for vec in raw_embeddings]
        except (ValueError, KeyError, TypeError) as exc:
            raise ExternalProviderError(
                f"Malformed Ollama embedding response payload: {exc}"
            ) from exc

        if len(vectors) != len(texts):
            raise ExternalProviderError(
                f"Ollama embedding API returned {len(vectors)} vectors for {len(texts)} inputs."
            )
        return vectors

    async def embed_query(self, query: str) -> list[float]:
        """Embed a single search query."""
        return (await self.embed_texts([query]))[0]


class HashEmbeddingProvider:
    """Deterministic SHA-256 hash-based embedder for offline CI and unit tests."""

    def __init__(self, *, dimension: int = 384) -> None:
        if dimension <= 0:
            raise ValueError(f"Embedding dimension must be positive, got {dimension}")
        self.dimension = dimension

    def _embed_single(self, text: str) -> list[float]:
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return [0.0] * self.dimension

        vector = [0.0] * self.dimension
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).digest()
            bucket = int.from_bytes(digest[:4], byteorder="big") % self.dimension
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            weight = 1.0 + (digest[5] / 255.0)
            vector[bucket] += sign * weight

        norm = math.sqrt(sum(value * value for value in vector))
        if norm == 0.0:
            return vector
        return [round(value / norm, 6) for value in vector]

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Embed a batch of texts deterministically without network access."""
        return [self._embed_single(text) for text in texts]

    async def embed_query(self, query: str) -> list[float]:
        """Embed a single search query deterministically."""
        return self._embed_single(query)


class FallbackEmbeddingProvider:
    """Executes an ordered chain of embedding providers before raising ``ExternalProviderError``."""

    def __init__(self, providers: Sequence[tuple[str, EmbeddingProvider]]) -> None:
        if not providers:
            raise ValueError("FallbackEmbeddingProvider requires at least one provider.")
        self.providers = tuple(providers)

    async def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        """Try each provider in order, raising ``ExternalProviderError`` if all fail."""
        failures: list[str] = []
        for name, provider in self.providers:
            try:
                return await provider.embed_texts(texts)
            except ExternalProviderError as exc:
                logger.warning(
                    "Embedding provider '%s' failed; trying next fallback: %s",
                    name,
                    exc,
                )
                failures.append(f"{name}: {exc.message}")

        summary = "; ".join(failures)
        raise ExternalProviderError(f"All configured embedding providers failed ({summary}).")

    async def embed_query(self, query: str) -> list[float]:
        """Embed a single query using the configured fallback chain."""
        return (await self.embed_texts([query]))[0]
