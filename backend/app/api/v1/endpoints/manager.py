from app.schemas.admin import AdminUserView
"""Кабинет руководителя: статистика сотрудников своей структуры подчинения (ТЗ v4, п. 4.19).

Руководитель видит только сотрудников отделов, которыми руководит, и (рекурсивно)
структуры подчинённых руководителей. Администратор видит всех.
"""
from fastapi import APIRouter

from app.api.v1.endpoints.admin.common import (
    SUMMARY_COLUMNS,
    VISIT_COLUMNS,
    DateFrom,
    DateTo,
    Fmt,
    csv_response,
)
from app.core.dependencies import DbSession, Limit, ManagerUser, Offset
from app.core.errors import AppError
from app.models import User
from app.schemas.common import Page
from app.schemas.user import StatisticsResponse
from app.services import hierarchy_service, report_service, user_service
from app.services.admin import users_service

router = APIRouter(prefix="/manager", tags=["Manager"])


def _scope(db, viewer: User) -> set[int] | None:
    if viewer.role != "admin":
        return hierarchy_service.subordinate_user_ids(db, viewer.id)
    if viewer.office_id is None:
        return None
    from sqlalchemy import select
    return set(db.scalars(select(User.id).where(User.office_id == viewer.office_id)))


def _ensure_can_view(db, viewer: User, user_id: int) -> User:
    target = db.get(User, user_id)
    scope = _scope(db, viewer)
    if target is None or (scope is not None and user_id not in scope) or viewer.id == user_id:
        raise AppError(404, "USER_NOT_FOUND", "Сотрудник не найден в вашей структуре")
    return target


@router.get("/employees", response_model=Page[AdminUserView])
def employees(viewer: ManagerUser, db: DbSession, limit: Limit = 50, offset: Offset = 0,
              q: str | None = None) -> dict:
    items, total = users_service.list_users(db, limit=limit, offset=offset, q=q, only_ids=_scope(db, viewer))
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/employees/{user_id}/statistics", response_model=StatisticsResponse)
def employee_statistics(user_id: int, viewer: ManagerUser, db: DbSession) -> dict:
    return user_service.statistics(db, _ensure_can_view(db, viewer, user_id))


@router.get("/reports/visits")
def visits(viewer: ManagerUser, db: DbSession, date_from: DateFrom, date_to: DateTo,
           user_id: int | None = None, format: Fmt = "json"):
    scope = _scope(db, viewer)
    if user_id is not None:
        _ensure_can_view(db, viewer, user_id)
        scope = {user_id}
    rows = report_service.visits_report(db, date_from, date_to, user_ids=scope)
    if format == "csv":
        return csv_response(rows, VISIT_COLUMNS, f"team_visits_{date_from}_{date_to}.csv")
    return rows


@router.get("/reports/users-summary")
def summary(viewer: ManagerUser, db: DbSession, date_from: DateFrom, date_to: DateTo, format: Fmt = "json"):
    rows = report_service.users_summary(db, date_from, date_to, user_ids=_scope(db, viewer))
    if format == "csv":
        return csv_response(rows, SUMMARY_COLUMNS, f"team_summary_{date_from}_{date_to}.csv")
    return rows
