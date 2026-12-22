"""Persistent session history endpoints (FR-7)."""

from collections.abc import Callable
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.application.auth import SessionStore
from src.domain.models import User, UserRole


class SessionSummaryResponse(BaseModel):
    """Summary metadata for a single persistent session."""

    session_id: str
    user_id: str
    title: str
    created_at: str
    updated_at: str


class SessionMessageResponse(BaseModel):
    """Single message turn persisted inside a session."""

    message_id: str
    role: str
    content: str
    run_id: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str


class SessionDetailResponse(SessionSummaryResponse):
    """Full session record including ordered message turns."""

    messages: list[SessionMessageResponse] = Field(default_factory=list)


def build_sessions_router(
    *,
    session_store: SessionStore,
    require_authenticated: Callable[..., User],
) -> APIRouter:
    """Create the ``/api/v1/sessions`` router."""
    router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])

    @router.get("", response_model=list[SessionSummaryResponse])
    async def list_sessions(
        user: Annotated[User, Depends(require_authenticated)],
    ) -> list[SessionSummaryResponse]:
        """List sessions owned by the caller (lead instructors see all)."""
        owner_filter = None if user.role == UserRole.LEAD_INSTRUCTOR else user.id
        sessions = session_store.list_sessions(user_id=owner_filter)
        return [
            SessionSummaryResponse(
                session_id=str(s.id),
                user_id=str(s.user_id),
                title=s.title,
                created_at=s.created_at.isoformat(),
                updated_at=s.updated_at.isoformat(),
            )
            for s in sessions
        ]

    @router.get("/{session_id}", response_model=SessionDetailResponse)
    async def get_session(
        session_id: UUID,
        user: Annotated[User, Depends(require_authenticated)],
    ) -> SessionDetailResponse:
        """Return a session and its ordered message turns."""
        session = session_store.get_session(session_id)
        if session is None:
            raise HTTPException(status_code=404, detail=f"Session '{session_id}' not found.")
        if user.role != UserRole.LEAD_INSTRUCTOR and session.user_id != user.id:
            raise HTTPException(status_code=403, detail="Not authorized to view this session.")

        messages = session_store.get_messages(session_id)
        return SessionDetailResponse(
            session_id=str(session.id),
            user_id=str(session.user_id),
            title=session.title,
            created_at=session.created_at.isoformat(),
            updated_at=session.updated_at.isoformat(),
            messages=[
                SessionMessageResponse(
                    message_id=str(m.id),
                    role=m.role,
                    content=m.content,
                    run_id=str(m.run_id) if m.run_id is not None else None,
                    metadata=m.metadata,
                    created_at=m.created_at.isoformat(),
                )
                for m in messages
            ],
        )

    return router
