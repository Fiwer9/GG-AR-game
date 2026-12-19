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


def office_admin(request: Request, db: DbSession, user: Annotated[User, Depends(require_roles("admin"))]) -> User:
    from app.core.config import settings
    from sqlalchemy import select
    from app.models import GamePoint, Office, OfficeVisit, QrDevice
    if user.office_id is None:
        if settings.global_admin_enabled:
            return user
        raise AppError(403, "OFFICE_REQUIRED", "Администратору нужен закреплённый офис")
    path = request.url.path.removeprefix("/api/v1/admin")
    section = path.split("/")[1]
    shared_sections = {"departments", "tasks", "shop-items", "milestones", "settings", "audit-log"}
    if section in shared_sections or path == "/fortune-wheel/prizes":
        offices = list(db.scalars(select(Office.id).limit(2)))
        if offices != [user.office_id]:
            raise AppError(403, "GLOBAL_ADMIN_REQUIRED", "Общий раздел доступен администратору системы")

    params = request.path_params
    targets = {"user_id": User, "point_id": GamePoint, "visit_id": OfficeVisit, "device_id": QrDevice}
    for key, model in targets.items():
        if key in params:
            raw_id = str(params[key])
            if not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 10 or int(raw_id) > 2147483647:
                raise AppError(422, "INVALID_ID", "Некорректный идентификатор")
            target_id = int(raw_id)
            if request.method != "GET":
                target = db.get(model, target_id, with_for_update=True)
            else:
                target = db.get(model, target_id)
            if not target or target.office_id != user.office_id:
                raise AppError(404, "NOT_FOUND", "Объект недоступен в этом офисе")
            if model is User and request.method != "GET" and target.role == "admin":
                raise AppError(403, "GLOBAL_ADMIN_REQUIRED", "Изменение доступа выполняет администратор системы")
            return user
    if "office_id" in params:
        if str(params["office_id"]) != str(user.office_id):
            raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
        return user
    if section in shared_sections:
        return user
    if path in {"/users", "/game-points"} or path == "/offices/entry-qr-codes":
        return user
    if path.startswith("/fortune-wheel/") or path == "/reports/activity":
        return user
    if path in {"/reports/metrics", "/achievements", "/deliveries"} or path.startswith(("/achievements/", "/deliveries/")):
        return user
    if path == "/office-visits" and request.method == "POST":
        return user
    if path in {"/users", "/offices", "/reports/visits", "/reports/users-summary", "/office-visits", "/qr-devices"} and request.method == "GET":
        return user
    raise AppError(403, "GLOBAL_ADMIN_REQUIRED", "Операция доступна администратору системы")


def manager_scope(user: Annotated[User, Depends(require_roles("manager", "admin"))]) -> User:
    from app.core.config import settings
    if user.role == "admin" and user.office_id is None and not settings.global_admin_enabled:
        raise AppError(403, "OFFICE_REQUIRED", "Администратору нужен закреплённый офис")
    return user


AdminUser = Annotated[User, Depends(office_admin)]
ManagerUser = Annotated[User, Depends(manager_scope)]
