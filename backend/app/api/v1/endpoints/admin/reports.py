from fastapi import APIRouter

from app.api.v1.endpoints.admin.common import (
    ACTIVITY_COLUMNS,
    SUMMARY_COLUMNS,
    VISIT_COLUMNS,
    DateFrom,
    DateTo,
    Fmt,
    csv_response,
)
from app.core.dependencies import AdminUser, DbSession
from app.services import report_service

router = APIRouter(prefix="/reports", tags=["Admin: reports"])


@router.get("/visits")
def visits_report(admin: AdminUser, db: DbSession, date_from: DateFrom, date_to: DateTo,
                  user_id: int | None = None, office_id: int | None = None,
                  department_id: int | None = None, format: Fmt = "json"):
    """Период A–B: сотрудники, посещения, время входа и выхода, длительность."""
    conflicting = admin.office_id and office_id not in (None, admin.office_id)
    office_id = admin.office_id or office_id
    rows = [] if conflicting else report_service.visits_report(db, date_from, date_to, user_ids={user_id} if user_id else None,
                                        office_id=office_id, department_id=department_id)
    if format == "csv":
        return csv_response(rows, VISIT_COLUMNS, f"visits_{date_from}_{date_to}.csv")
    return rows


@router.get("/users-summary")
def users_summary(admin: AdminUser, db: DbSession, date_from: DateFrom, date_to: DateTo,
                  user_id: int | None = None, department_id: int | None = None, format: Fmt = "json"):
    """Сводка по сотрудникам за период: посещения, часы в офисе, недели без посещений, коины, задания."""
    from sqlalchemy import select
    from app.models import User
    allowed = {user_id} if user_id else None
    if admin.office_id:
        local_ids = set(db.scalars(select(User.id).where(User.office_id == admin.office_id)))
        allowed = local_ids if allowed is None else allowed & local_ids
    rows = report_service.users_summary(db, date_from, date_to, user_ids=allowed,
                                        department_id=department_id)
    if format == "csv":
        return csv_response(rows, SUMMARY_COLUMNS, f"users_summary_{date_from}_{date_to}.csv")
    return rows


@router.get("/activity")
def activity_report(admin: AdminUser, db: DbSession, date_from: DateFrom, date_to: DateTo, format: Fmt = "json"):
    """Продуктовая аналитика по дням: DAU, посещения, задания, коины, прокрутки колеса."""
    data = report_service.activity_report(db, date_from, date_to, office_id=admin.office_id)
    if format == "csv":
        return csv_response(data["days"], ACTIVITY_COLUMNS, f"activity_{date_from}_{date_to}.csv")
    return data
