"""FastAPI dependencies for Bearer authentication and server-enforced RBAC (FR-8)."""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.application.auth import AuthService
from src.domain.errors import ValidationError
from src.domain.models import User, UserRole

_bearer_scheme = HTTPBearer(auto_error=False)


def build_auth_dependencies(
    auth_service: AuthService,
) -> tuple[Callable[..., User], Callable[..., User], Callable[..., User]]:
    """Build ``(get_current_user, require_viewer_or_instructor, require_lead_instructor)``."""

    def get_current_user(
        credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer_scheme)],
    ) -> User:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(
                status_code=401,
                detail="Authentication required (Bearer token missing).",
            )
        try:
            return auth_service.get_user_from_token(credentials.credentials)
        except ValidationError as exc:
            raise HTTPException(status_code=401, detail=exc.message) from exc

    def _require_roles(*allowed_roles: UserRole) -> Callable[..., User]:
        allowed_set = frozenset(allowed_roles)

        def _checker(user: Annotated[User, Depends(get_current_user)]) -> User:
            if user.role not in allowed_set:
                raise HTTPException(
                    status_code=403,
                    detail=(
                        f"Role '{user.role.value}' is not authorized for this action. "
                        f"Required: {sorted(r.value for r in allowed_set)}."
                    ),
                )
            return user

        return _checker

    require_any_authenticated = _require_roles(UserRole.VIEWER, UserRole.LEAD_INSTRUCTOR)
    require_lead_instructor = _require_roles(UserRole.LEAD_INSTRUCTOR)
    return get_current_user, require_any_authenticated, require_lead_instructor
