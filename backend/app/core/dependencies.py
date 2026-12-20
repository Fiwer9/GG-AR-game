from collections.abc import Generator
from typing import Annotated

import jwt
from fastapi import Depends, Query, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.rate_limit import check_rate_limit
from app.core.security import decode_access_token
from app.infrastructure.database.session import SessionLocal
from app.models import User

bearer_scheme = HTTPBearer(auto_error=False)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


DbSession = Annotated[Session, Depends(get_db)]


def _unauthorized(message: str = "Требуется авторизация") -> AppError:
    return AppError(401, "UNAUTHORIZED", message, headers={"WWW-Authenticate": "Bearer"})


def authenticated_user(
    db: DbSession,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized()
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except jwt.ExpiredSignatureError:
        raise _unauthorized("Срок действия токена истёк")
    except (jwt.PyJWTError, KeyError, ValueError):
        raise _unauthorized("Недействительный токен")

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Пользователь не найден или деактивирован")
    if payload.get("ver", 0) != user.token_version:
        raise _unauthorized()
    if user.temporary_until:
        from app.utils.time import utcnow
        if user.temporary_until <= utcnow():
            raise _unauthorized("Временный пароль истёк")
    return user


ActivationUser = Annotated[User, Depends(authenticated_user)]


def get_current_user(user: ActivationUser) -> User:
    if user.temporary_until:
        raise AppError(403, "PASSWORD_CHANGE_REQUIRED", "Установите постоянный пароль")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: str):
    def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise AppError(403, "FORBIDDEN", "Недостаточно прав")
        return user

    return checker


def rate_limited(action: str, limit: int, window_seconds: int = 60):
    """Ограничение частоты для авторизованного пользователя."""

    def dependency(request: Request, user: CurrentUser) -> None:
        check_rate_limit(f"{action}:{user.id}", limit, window_seconds)

    return dependency


Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


AdminUser = Annotated[User, Depends(require_roles("admin"))]
ManagerUser = Annotated[User, Depends(require_roles("manager", "admin"))]
