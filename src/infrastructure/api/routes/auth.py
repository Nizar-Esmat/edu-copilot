"""Authentication endpoints for login and current-user inspection (FR-8)."""

from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from src.application.auth import AuthService
from src.domain.errors import ValidationError
from src.domain.models import User


class LoginRequest(BaseModel):
    """Credentials payload for ``POST /api/v1/auth/login``."""

    email: str = Field(..., min_length=3)
    password: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    """Safe user projection (never exposes password hash)."""

    id: str
    email: str
    full_name: str
    role: str


class LoginResponse(BaseModel):
    """Signed Bearer token response returned by ``POST /api/v1/auth/login``."""

    access_token: str
    token_type: str = "bearer"
    user: UserResponse


def build_auth_router(
    *,
    auth_service: AuthService,
    get_current_user: Callable[..., User],
) -> APIRouter:
    """Create the ``/api/v1/auth`` router."""
    router = APIRouter(prefix="/api/v1/auth", tags=["auth"])

    @router.post("/login", response_model=LoginResponse)
    async def login(payload: LoginRequest) -> LoginResponse:
        """Authenticate a user and return a signed HS256 Bearer token."""
        try:
            user, token = auth_service.authenticate(payload.email, payload.password)
        except ValidationError as exc:
            raise HTTPException(status_code=401, detail=exc.message) from exc
        return LoginResponse(
            access_token=token,
            user=UserResponse(
                id=str(user.id),
                email=user.email,
                full_name=user.full_name,
                role=user.role.value,
            ),
        )

    @router.get("/me", response_model=UserResponse)
    async def me(user: Annotated[User, Depends(get_current_user)]) -> UserResponse:
        """Return the currently authenticated user's profile and role."""
        return UserResponse(
            id=str(user.id),
            email=user.email,
            full_name=user.full_name,
            role=user.role.value,
        )

    return router
