"""Observability trace query endpoints (FR-9)."""

from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException

from src.domain.models import User
from src.infrastructure.observability.ledger import LLMUsageStore, summarize_usage


def build_traces_router(
    *,
    usage_store: LLMUsageStore,
    require_authenticated: Callable[..., User],
) -> APIRouter:
    """Create the ``/api/v1/traces`` router."""
    router = APIRouter(prefix="/api/v1/traces", tags=["observability"])

    @router.get("/{correlation_id}", response_model=dict[str, Any])
    async def get_trace_by_correlation_id(
        correlation_id: str,
        _user: Annotated[User, Depends(require_authenticated)],
    ) -> dict[str, Any]:
        """Return token/cost summary and ordered LLM/embedding call logs for a trace."""
        entries = usage_store.list_by_correlation_id(correlation_id)
        if not entries:
            raise HTTPException(
                status_code=404,
                detail=f"Trace '{correlation_id}' not found.",
            )
        return {
            "correlation_id": correlation_id,
            "summary": summarize_usage(entries),
            "llm_usage_logs": [entry.to_dict() for entry in entries],
        }

    return router
