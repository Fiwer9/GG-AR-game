"""Администрирование посещений: просмотр, ручная корректировка, ручные визиты, отсутствия.

Корректировка визита: время входа/выхода меняется, статус -> 'corrected',
причина обязательна и фиксируется в журнале действий администратора.
Отсутствия (отпуск/больничный и т.п.) ведутся вручную в employee_workdays
(source='admin') — используются при расчёте и возврате штрафов.
"""
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import EmployeeWorkday, Office, OfficeVisit, User
from app.services import attendance_service, audit_service
from app.services.locks import lock_user
from app.utils.time import utcnow


def _visit(db: Session, visit_id: int) -> OfficeVisit:
    v = db.get(OfficeVisit, visit_id)
    if v is None:
        raise AppError(404, "VISIT_NOT_FOUND", "Посещение не найдено")
    return v


def _snapshot(v: OfficeVisit) -> dict[str, Any]:
    return {"office_id": v.office_id, "check_in_at": v.check_in_at, "check_out_at": v.check_out_at,
            "status": v.status}


def correct_visit(db: Session, admin: User, visit_id: int, data: dict[str, Any]) -> OfficeVisit:
    v = _visit(db, visit_id)
    lock_user(db, v.user_id)
    before = _snapshot(v)
    check_in = data.get("check_in_at") or v.check_in_at
    check_out = data.get("check_out_at") if "check_out_at" in data else v.check_out_at
    if check_out is None:
        raise AppError(400, "CHECK_OUT_REQUIRED", "Для корректировки укажите время выхода")
    if check_out < check_in:
        raise AppError(400, "INVALID_PERIOD", "Время выхода раньше времени входа")
    if check_out > utcnow():
        raise AppError(400, "INVALID_PERIOD", "Время выхода в будущем")
    if "office_id" in data and data["office_id"] != v.office_id:
        if db.get(Office, data["office_id"]) is None:
            raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
        v.office_id = data["office_id"]
    v.check_in_at = check_in
    v.check_out_at = check_out
    v.status = "corrected"
    audit_service.log(db, admin.id, "visit_corrected", "office_visit", v.id,
                      {"user_id": v.user_id, "before": before, "after": _snapshot(v)}, data["reason"])
    db.commit()
    db.refresh(v)
    return v


def create_visit(db: Session, admin: User, data: dict[str, Any]) -> OfficeVisit:
    user = db.get(User, data["user_id"])
    office = db.get(Office, data["office_id"])
    if user is None or user.deleted_at is not None:
        raise AppError(404, "USER_NOT_FOUND", "Пользователь не найден")
    if office is None:
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    if data["check_out_at"] < data["check_in_at"] or data["check_out_at"] > utcnow():
        raise AppError(400, "INVALID_PERIOD", "Некорректный период посещения")
    lock_user(db, user.id)
    v = OfficeVisit(user_id=user.id, office_id=office.id, check_in_at=data["check_in_at"],
                    check_out_at=data["check_out_at"], detection_method="admin", status="corrected")
    db.add(v)
    db.flush()
    days = attendance_service.participation_days(db, user.id)
    rewards = attendance_service.award_milestones(db, user.id, days)
    audit_service.log(db, admin.id, "visit_created", "office_visit", v.id,
                      {"user_id": user.id, "after": _snapshot(v),
                       "milestones_awarded": [r.required_days for r in rewards]}, data["reason"])
    db.commit()
    db.refresh(v)
    return v


# ------------------------------------------------------------------ workdays / absences

def workday_view(w: EmployeeWorkday) -> dict[str, Any]:
    return {"id": w.id, "user_id": w.user_id, "work_date": w.work_date, "is_workday": w.is_workday,
            "planned_start": w.planned_start, "planned_end": w.planned_end,
            "attendance_status": w.attendance_status, "absence_reason": w.absence_reason,
            "source": w.source, "created_at": w.created_at}


def list_workdays(db: Session, user_id: int, date_from: date | None, date_to: date | None) -> list[dict]:
    conds = [EmployeeWorkday.user_id == user_id]
    if date_from:
        conds.append(EmployeeWorkday.work_date >= date_from)
    if date_to:
        conds.append(EmployeeWorkday.work_date <= date_to)
    rows = db.execute(select(EmployeeWorkday).where(*conds).order_by(EmployeeWorkday.work_date)).scalars()
    return [workday_view(w) for w in rows]


def upsert_workdays(db: Session, admin: User, user_id: int, items: list[dict[str, Any]], reason: str | None) -> list[dict]:
    user = db.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise AppError(404, "USER_NOT_FOUND", "Пользователь не найден")
    user = lock_user(db, user_id)
    result = []
    for item in items:
        w = db.execute(select(EmployeeWorkday).where(EmployeeWorkday.user_id == user_id,
                                                     EmployeeWorkday.work_date == item["work_date"])).scalar_one_or_none()
        if w is None:
            w = EmployeeWorkday(user_id=user_id, work_date=item["work_date"], source="admin")
            db.add(w)
        for f in ("is_workday", "planned_start", "planned_end", "attendance_status", "absence_reason"):
            if f in item:
                setattr(w, f, item[f])
        w.source = "admin"
        db.flush()
        result.append(w)
    from app.services.schedule import refund
    refund(db, user, utcnow())
    audit_service.log(db, admin.id, "workdays_updated", "user", user_id,
                      {"dates": [str(i["work_date"]) for i in items]}, reason)
    db.commit()
    return [workday_view(w) for w in result]


def delete_workday(db: Session, admin: User, user_id: int, work_date: date) -> None:
    w = db.execute(select(EmployeeWorkday).where(EmployeeWorkday.user_id == user_id,
                                                 EmployeeWorkday.work_date == work_date)).scalar_one_or_none()
    if w is None:
        raise AppError(404, "WORKDAY_NOT_FOUND", "Запись не найдена")
    audit_service.log(db, admin.id, "workday_deleted", "user", user_id, {"work_date": str(work_date)})
    db.delete(w)
    db.commit()


