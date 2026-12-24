"""SSE streaming endpoints with disconnect detection and server-side cancellation (FR-6)."""

import asyncio
import json
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from src.application.auth import SessionStore
from src.application.orchestrator import D3WorkflowOrchestrator, WorkflowStore, serialize_value
from src.application.rag_qa import GroundedQAService
from src.domain.models import AgentRunStatus, CurriculumRequest, DifficultyLevel, User


class RunCancellationRegistry:
    """Tracks active asyncio workflow tasks so they can be cancelled by ``run_id``."""

    def __init__(self) -> None:
        self._tasks: dict[UUID, asyncio.Task[Any]] = {}

    def register(self, run_id: UUID, task: asyncio.Task[Any]) -> None:
        self._tasks[run_id] = task

    def unregister(self, run_id: UUID) -> None:
        self._tasks.pop(run_id, None)

    def cancel(self, run_id: UUID) -> bool:
        task = self._tasks.get(run_id)
        if task is None or task.done():
            return False
        task.cancel()
        return True


def format_sse(event: str, data: dict[str, Any]) -> str:
    """Format a single Server-Sent Event frame."""
    return f"event: {event}\ndata: {json.dumps(data)}\n\n"


class AskStreamRequest(BaseModel):
    """Input payload for ``POST /api/v1/ask/stream``."""

    question: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)
    course_code: str | None = None
    doc_version: str | None = None
    min_ocr_confidence: float | None = Field(default=None, ge=0.0, le=1.0)
    session_id: UUID | None = None


class WorkflowStreamRequest(BaseModel):
    """Input payload for ``POST /api/v1/workflows/d3/stream``."""

    target_role: str = Field(..., min_length=1)
    course_code: str = Field(..., min_length=1)
    level: DifficultyLevel = DifficultyLevel.INTERMEDIATE
    num_items: int = Field(default=5, ge=1, le=50)
    track: str | None = None
    focus_topics: list[str] = Field(default_factory=list)
    session_id: UUID | None = None


def build_streaming_router(
    *,
    qa_service_factory: Callable[[], GroundedQAService],
    orchestrator_factory: Callable[[], D3WorkflowOrchestrator],
    store: WorkflowStore,
    session_store: SessionStore,
    cancellation_registry: RunCancellationRegistry,
    require_authenticated: Callable[..., User],
    require_lead_instructor: Callable[..., User],
) -> APIRouter:
    """Create SSE streaming and run cancellation endpoints."""
    router = APIRouter(prefix="/api/v1", tags=["streaming"])

    @router.post("/ask/stream")
    async def ask_stream(
        request: Request,
        payload: AskStreamRequest,
        user: Annotated[User, Depends(require_authenticated)],
    ) -> StreamingResponse:
        """Stream grounded QA citations and answer tokens over SSE."""

        async def _event_stream() -> AsyncIterator[str]:
            qa_service = qa_service_factory()
            task = asyncio.create_task(
                qa_service.ask(
                    payload.question,
                    top_k=payload.top_k,
                    course_code=payload.course_code,
                    doc_version=payload.doc_version,
                    min_ocr_confidence=payload.min_ocr_confidence,
                )
            )
            try:
                while not task.done():
                    if await request.is_disconnected():
                        task.cancel()
                        return
                    await asyncio.sleep(0.02)

                result = await task
                for cite in result.citations:
                    if await request.is_disconnected():
                        return
                    yield format_sse(
                        "chunk_retrieved",
                        {
                            "chunk_id": str(cite.chunk_id),
                            "source_path": cite.source_path,
                            "section_title": cite.section_title,
                            "page_number": cite.page_number,
                            "quote_snippet": cite.quote_snippet,
                            "ocr_confidence": cite.ocr_confidence,
                        },
                    )

                words = result.answer.split(" ")
                for idx, word in enumerate(words):
                    if await request.is_disconnected():
                        return
                    piece = word if idx == 0 else f" {word}"
                    yield format_sse("token", {"token": piece})
                    await asyncio.sleep(0)

                session = (
                    session_store.get_session(payload.session_id)
                    if payload.session_id is not None
                    else None
                )
                if session is None:
                    session = session_store.create_session(
                        user.id,
                        title=payload.question[:80],
                    )
                session_store.append_message(
                    session.id,
                    role="user",
                    content=payload.question,
                    metadata={"type": "rag_question_stream"},
                )
                session_store.append_message(
                    session.id,
                    role="assistant",
                    content=result.answer,
                    metadata={"type": "rag_answer_stream", "refused": result.refused},
                )
                yield format_sse(
                    "done",
                    {
                        "session_id": str(session.id),
                        "refused": result.refused,
                        "retrieved_chunk_count": result.retrieved_chunk_count,
                        "top_score": result.top_score,
                    },
                )
            except asyncio.CancelledError:
                task.cancel()
                raise
            finally:
                if not task.done():
                    task.cancel()

        return StreamingResponse(
            _event_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @router.post("/workflows/d3/stream")
    async def workflow_d3_stream(
        request: Request,
        payload: WorkflowStreamRequest,
        user: Annotated[User, Depends(require_lead_instructor)],
    ) -> StreamingResponse:
        """Stream D3 workflow progress events over SSE with disconnect cancellation."""

        async def _event_stream() -> AsyncIterator[str]:
            stream_run_key = uuid4()
            curriculum_req = CurriculumRequest(
                target_role=payload.target_role,
                course_code=payload.course_code,
                level=payload.level,
                num_items=payload.num_items,
                track=payload.track,
                focus_topics=tuple(payload.focus_topics),
            )
            yield format_sse(
                "agent_started",
                {
                    "agent_role": "orchestrator",
                    "action": "start_d3_pipeline",
                    "stream_key": str(stream_run_key),
                    "course_code": payload.course_code,
                },
            )

            orchestrator = orchestrator_factory()
            task = asyncio.create_task(orchestrator.run(curriculum_req))
            cancellation_registry.register(stream_run_key, task)
            try:
                while not task.done():
                    if await request.is_disconnected():
                        task.cancel()
                        yield format_sse("cancelled", {"reason": "client_disconnected"})
                        return
                    await asyncio.sleep(0.02)

                snapshot = await task
                for trace in snapshot.step_traces:
                    if await request.is_disconnected():
                        return
                    yield format_sse(
                        "agent_started",
                        {
                            "run_id": str(snapshot.run.id),
                            "agent_role": trace.agent_role.value,
                            "action": trace.action,
                            "status": trace.status,
                        },
                    )
                    for tool_name in trace.tool_calls:
                        yield format_sse(
                            "tool_called",
                            {
                                "run_id": str(snapshot.run.id),
                                "agent_role": trace.agent_role.value,
                                "tool": tool_name,
                            },
                        )
                    for chunk_id in trace.metadata.get("chunk_ids", []):
                        yield format_sse(
                            "chunk_retrieved",
                            {
                                "run_id": str(snapshot.run.id),
                                "agent_role": trace.agent_role.value,
                                "chunk_id": str(chunk_id),
                            },
                        )

                if snapshot.approval_request is not None:
                    yield format_sse(
                        "approval_required",
                        {
                            "run_id": str(snapshot.run.id),
                            "approval_id": str(snapshot.approval_request.id),
                            "summary": snapshot.approval_request.summary,
                            "status": snapshot.approval_request.status.value,
                        },
                    )

                session = (
                    session_store.get_session(payload.session_id)
                    if payload.session_id is not None
                    else None
                )
                if session is None:
                    session = session_store.create_session(
                        user.id,
                        title=f"D3 Stream: {payload.course_code} ({payload.target_role})",
                    )
                session_store.append_message(
                    session.id,
                    role="user",
                    content=(
                        f"Stream D3 workflow for {payload.target_role} "
                        f"({payload.course_code}, {payload.level.value})."
                    ),
                    run_id=snapshot.run.id,
                )
                session_store.append_message(
                    session.id,
                    role="assistant",
                    content=(
                        snapshot.run.response
                        or f"Workflow {snapshot.run.status.value} (run_id={snapshot.run.id})."
                    ),
                    run_id=snapshot.run.id,
                )

                yield format_sse(
                    "done",
                    {
                        "run_id": str(snapshot.run.id),
                        "session_id": str(session.id),
                        "status": snapshot.run.status.value,
                        "degraded": snapshot.degraded,
                        "approval_id": (
                            str(snapshot.approval_request.id)
                            if snapshot.approval_request is not None
                            else None
                        ),
                        "validation_report": (
                            serialize_value(snapshot.validation_report)
                            if snapshot.validation_report is not None
                            else None
                        ),
                    },
                )
            except asyncio.CancelledError:
                task.cancel()
                yield format_sse("cancelled", {"reason": "server_cancelled"})
                return
            finally:
                cancellation_registry.unregister(stream_run_key)
                if not task.done():
                    task.cancel()

        return StreamingResponse(
            _event_stream(),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )

    @router.post("/runs/{run_id}/cancel")
    async def cancel_run(
        run_id: UUID,
        _user: Annotated[User, Depends(require_lead_instructor)],
    ) -> dict[str, Any]:
        """Cancel an active server-side run task and mark its persisted state cancelled."""
        task_cancelled = cancellation_registry.cancel(run_id)
        run = store.get_run(run_id)
        if not task_cancelled and run is None:
            raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found.")

        if run is not None:
            now = datetime.now(UTC)
            run.status = AgentRunStatus.CANCELLED
            run.updated_at = now
            run.completed_at = now
            run.metadata["cancelled_by_user"] = True
            store.save_run(run)

        return {
            "run_id": str(run_id),
            "status": AgentRunStatus.CANCELLED.value,
            "task_cancelled": task_cancelled,
        }

    return router
