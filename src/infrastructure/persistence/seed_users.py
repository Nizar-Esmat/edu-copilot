"""Seed helper for demo RBAC accounts in PostgreSQL (FR-8)."""

from __future__ import annotations

import os

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from src.application.auth import (
    DEFAULT_INSTRUCTOR_EMAIL,
    DEFAULT_VIEWER_EMAIL,
    hash_password,
)
from src.domain.models import UserRole
from src.infrastructure.persistence.models import UserRecord


def seed_demo_users(
    session_factory: sessionmaker[Session],
    *,
    instructor_password: str | None = None,
    viewer_password: str | None = None,
) -> list[str]:
    """Idempotently insert the 2 demo RBAC accounts using env-configured passwords.

    Reads ``DEMO_INSTRUCTOR_PASSWORD`` and ``DEMO_VIEWER_PASSWORD`` from the
    environment when explicit passwords are not provided. Never hardcodes real
    credentials in source control.
    """
    inst_pw = instructor_password or os.getenv("DEMO_INSTRUCTOR_PASSWORD")
    view_pw = viewer_password or os.getenv("DEMO_VIEWER_PASSWORD")
    if not inst_pw or not view_pw:
        raise ValueError(
            "DEMO_INSTRUCTOR_PASSWORD and DEMO_VIEWER_PASSWORD must be set to seed demo users."
        )

    specs = (
        (
            DEFAULT_INSTRUCTOR_EMAIL,
            "Lead Instructor (Demo)",
            UserRole.LEAD_INSTRUCTOR.value,
            inst_pw,
        ),
        (
            DEFAULT_VIEWER_EMAIL,
            "Course Viewer (Demo)",
            UserRole.VIEWER.value,
            view_pw,
        ),
    )

    created: list[str] = []
    with session_factory() as db:
        for email, full_name, role, password in specs:
            existing = db.scalar(select(UserRecord).where(UserRecord.email == email))
            if existing is None:
                db.add(
                    UserRecord(
                        email=email,
                        full_name=full_name,
                        role=role,
                        password_hash=hash_password(password),
                        is_active=True,
                    )
                )
                created.append(email)
        db.commit()
    return created
