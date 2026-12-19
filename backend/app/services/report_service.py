"""Отчёты и продуктовая аналитика (ТЗ v4, п. 4.16, 4.18).

Все отчёты строятся по первичным событиям (office_visits, task_assignments,
task_completions, coin_transactions, activity_events). Период задаётся датами
[date_from, date_to] включительно в business_timezone. Выгрузка — CSV (UTF-8 с BOM,
разделитель «;» — открывается в Excel).
"""
import csv
import io
from collections import defaultdict
from datetime import date, timedelta
from typing import Any, Iterable

from sqlalchemy import Date, cast, func, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.models import (
    ActivityEvent, AttendanceWeek,
    CoinTransaction,
    Department,
    EmployeeWorkday,
    Office,
    OfficeVisit,
    TaskAssignment,
    TaskCompletion,
    User,
    Wallet,
)
from app.services import fortune_wheel_service, settings_service
from app.utils.time import business_today, day_bounds

MAX_DAYS = 366
EXCUSED_STATUSES = ("vacation", "sick_leave", "remote")


def period_bounds(date_from: date, date_to: date):
    if date_to < date_from:
        raise AppError(400, "INVALID_PERIOD", "date_to раньше date_from")
    if (date_to - date_from).days >= MAX_DAYS:
        raise AppError(400, "INVALID_PERIOD", f"Период не может превышать {MAX_DAYS} дней")
    return day_bounds(date_from)[0], day_bounds(date_to)[1]


def _full_name(u: User) -> str:
    return " ".join(p for p in (u.last_name, u.first_name, u.patronymic) if p)


def _user_filter(column, user_ids: set[int] | None):
    return [column.in_(user_ids)] if user_ids is not None else []


# ------------------------------------------------------------------ visits

def visits_report(
    db: Session, date_from: date, date_to: date, *, user_ids: set[int] | None = None,
    office_id: int | None = None, department_id: int | None = None, status: str | None = None,
) -> list[dict[str, Any]]:
    start, end = period_bounds(date_from, date_to)
    conds = [OfficeVisit.check_in_at >= start, OfficeVisit.check_in_at < end,
             *_user_filter(OfficeVisit.user_id, user_ids)]
    if office_id:
        conds.append(OfficeVisit.office_id == office_id)
    if department_id:
        conds.append(User.department_id == department_id)
    if status == "open":
        conds.append(OfficeVisit.status == "open")
    elif status == "missing_exit":
        conds.append(OfficeVisit.status == "missing_exit")
    elif status == "closed":
        conds.append(OfficeVisit.check_out_at.is_not(None))
    rows = db.execute(
        select(OfficeVisit, User, Office, Department)
        .join(User, User.id == OfficeVisit.user_id)
        .join(Office, Office.id == OfficeVisit.office_id)
        .outerjoin(Department, Department.id == User.department_id)
        .where(*conds)
        .order_by(OfficeVisit.check_in_at, OfficeVisit.id)
    ).all()
    result = []
    for v, u, o, d in rows:
        duration = int((v.check_out_at - v.check_in_at).total_seconds()) if v.check_out_at else None
        result.append({
            "visit_id": v.id, "user_id": u.id, "full_name": _full_name(u), "email": u.email,
            "department": d.name if d else None, "office_id": o.id, "office": o.name,
            "check_in_at": v.check_in_at, "check_out_at": v.check_out_at, "duration_seconds": duration,
            "status": "closed" if v.check_out_at else v.status, "record_status": v.status,
            "detection_method": v.detection_method,
        })
    return result


# ------------------------------------------------------------------ per-user summary

def _weeks(date_from: date, date_to: date) -> list[tuple[date, date]]:
    """Календарные недели (пн–вс), полностью или частично попадающие в период."""
    start = date_from - timedelta(days=date_from.weekday())
    weeks = []
    while start <= date_to:
        weeks.append((start, start + timedelta(days=6)))
        start += timedelta(days=7)
    return weeks


def users_summary(
    db: Session, date_from: date, date_to: date, *, user_ids: set[int] | None = None,
    department_id: int | None = None,
) -> list[dict[str, Any]]:
    start, end = period_bounds(date_from, date_to)
    uconds = [*_user_filter(User.id, user_ids)]
    if department_id:
        uconds.append(User.department_id == department_id)
    users = db.execute(select(User, Department).outerjoin(Department, Department.id == User.department_id)
                       .where(*uconds).order_by(User.last_name, User.first_name)).all()
    ids = [u.id for u, _ in users]
    if not ids:
        return []

    from app.services.attendance_service import _local_visit_date_expr
    local_day = _local_visit_date_expr()
    visit_rows = db.execute(
        select(OfficeVisit.user_id, local_day, OfficeVisit.check_in_at, OfficeVisit.check_out_at, OfficeVisit.status)
        .join(Office, Office.id == OfficeVisit.office_id)
        .where(OfficeVisit.user_id.in_(ids), OfficeVisit.check_in_at >= start, OfficeVisit.check_in_at < end)
    ).all()
    visits = defaultdict(list)
    open_counts = defaultdict(int)
    missing = defaultdict(int)
    for uid, d, cin, cout, state in visit_rows:
        open_counts[uid] += state == "open"
        missing[uid] += state == "missing_exit"
        visits[uid].append((d, cin, cout))

    tx_rows = db.execute(
        select(Wallet.user_id,
               func.coalesce(func.sum(CoinTransaction.amount).filter(CoinTransaction.amount > 0), 0),
               func.coalesce(func.sum(-CoinTransaction.amount).filter(CoinTransaction.amount < 0), 0))
        .join(CoinTransaction, CoinTransaction.wallet_id == Wallet.id)
        .where(Wallet.user_id.in_(ids), CoinTransaction.created_at >= start, CoinTransaction.created_at < end)
        .group_by(Wallet.user_id)
    ).all()
    coins = {uid: (int(e), int(s)) for uid, e, s in tx_rows}

    tasks = dict(db.execute(
        select(TaskAssignment.user_id, func.count(TaskCompletion.id))
        .join(TaskCompletion, TaskCompletion.assignment_id == TaskAssignment.id)
        .where(TaskAssignment.user_id.in_(ids), TaskCompletion.status == "completed",
               TaskCompletion.completed_at >= start, TaskCompletion.completed_at < end)
        .group_by(TaskAssignment.user_id)
    ).all())
    spins = dict(db.execute(
        select(ActivityEvent.user_id, func.count(ActivityEvent.id))
        .where(ActivityEvent.user_id.in_(ids), ActivityEvent.event_type == fortune_wheel_service.EVENT_TYPE,
               ActivityEvent.occurred_at >= start, ActivityEvent.occurred_at < end)
        .group_by(ActivityEvent.user_id)
    ).all())
    excused = defaultdict(set)
    for uid, wd in db.execute(
        select(EmployeeWorkday.user_id, EmployeeWorkday.work_date)
        .where(EmployeeWorkday.user_id.in_(ids), EmployeeWorkday.work_date >= date_from - timedelta(days=6),
               EmployeeWorkday.work_date <= date_to,
               EmployeeWorkday.attendance_status.in_(EXCUSED_STATUSES))
    ).all():
        excused[uid].add(wd)

    totals = defaultdict(lambda: [0, 0])
    for week in db.scalars(select(AttendanceWeek).where(
            AttendanceWeek.user_id.in_(ids), AttendanceWeek.week_start >= date_from - timedelta(days=6),
            AttendanceWeek.week_start <= date_to)):
        totals[week.user_id][0] += week.charged
        if week.refunded_at:
            totals[week.user_id][1] += week.charged
    weeks = _weeks(date_from, date_to)
    today = business_today()
    result = []
    from app.services import attendance_metrics
    from app.services.schedule import zone
    for u, d in users:
        vs = visits.get(u.id, [])
        days = {x[0] for x in vs}
        closed = [(cout - cin).total_seconds() for _, cin, cout in vs if cout]
        missed, missed_excused = 0, 0
        for ws, we in weeks:
            if we >= today:
                continue  # неделя ещё не завершена
            if any(ws <= day <= we for day in days):
                continue
            if all(ws + timedelta(days=i) in excused[u.id] for i in range(7) if date_from <= ws + timedelta(days=i) <= date_to):
                missed_excused += 1
            else:
                missed += 1
        earned, spent = coins.get(u.id, (0, 0))
        result.append({
            **attendance_metrics.attendance(db, u, date_from, date_to, zone(db, u)),
            "user_id": u.id, "full_name": _full_name(u), "email": u.email,
            "department": d.name if d else None, "is_active": u.is_active,
            "visits_count": len(vs), "participation_days": len(days),
            "office_time_seconds": int(sum(closed)), "open_visits": open_counts[u.id],
            "missing_exits": missing[u.id], "penalty_coins": totals[u.id][0], "refunded_coins": totals[u.id][1],
            "weeks_without_visit": missed, "weeks_without_visit_excused": missed_excused,
            "coins_earned": earned, "coins_spent": spent,
            "tasks_completed": int(tasks.get(u.id, 0)), "fortune_wheel_spins": int(spins.get(u.id, 0)),
        })
    return result


# ------------------------------------------------------------------ product analytics

def activity_report(db: Session, date_from: date, date_to: date, *, office_id: int | None = None) -> dict[str, Any]:
    start, end = period_bounds(date_from, date_to)
    tzname = settings.business_timezone

    office_users = select(User.id).where(User.office_id == office_id) if office_id else None

    def scope(column):
        return (column.in_(office_users),) if office_users is not None else ()

    def by_day(model_ts, user_col, *conds, extra_join=None):
        day = cast(func.timezone(tzname, model_ts), Date)
        stmt = select(day, user_col)
        if extra_join is not None:
            stmt = stmt.select_from(extra_join)
        return db.execute(stmt.where(model_ts >= start, model_ts < end, *scope(user_col), *conds)).all()

    users_per_day: dict[date, set[int]] = defaultdict(set)
    counters: dict[date, dict[str, int]] = defaultdict(lambda: defaultdict(int))

    for d, uid in by_day(OfficeVisit.check_in_at, OfficeVisit.user_id, *((OfficeVisit.office_id == office_id,) if office_id else ())):
        users_per_day[d].add(uid)
        counters[d]["office_visits"] += 1
    for d, uid in by_day(TaskAssignment.assigned_at, TaskAssignment.user_id):
        users_per_day[d].add(uid)
        counters[d]["tasks_assigned"] += 1
    for d, uid in by_day(TaskCompletion.completed_at, TaskAssignment.user_id, TaskCompletion.status == "completed",
                         extra_join=TaskCompletion.__table__.join(
                             TaskAssignment.__table__, TaskAssignment.id == TaskCompletion.assignment_id)):
        counters[d]["tasks_completed"] += 1
    day = cast(func.timezone(tzname, CoinTransaction.created_at), Date)
    for d, uid, amount in db.execute(
        select(day, Wallet.user_id, CoinTransaction.amount).join(Wallet, Wallet.id == CoinTransaction.wallet_id)
        .where(CoinTransaction.created_at >= start, CoinTransaction.created_at < end, *scope(Wallet.user_id))
    ).all():
        users_per_day[d].add(uid)
        counters[d]["coins_earned" if amount > 0 else "coins_spent"] += abs(int(amount))
    for d, uid in by_day(ActivityEvent.occurred_at, ActivityEvent.user_id,
                         ActivityEvent.event_type == fortune_wheel_service.EVENT_TYPE):
        users_per_day[d].add(uid)
        counters[d]["fortune_wheel_spins"] += 1

    days = []
    cur = date_from
    while cur <= date_to:
        c = counters.get(cur, {})
        days.append({"date": cur, "dau": len(users_per_day.get(cur, set())),
                     **{k: int(c.get(k, 0)) for k in ("office_visits", "tasks_assigned", "tasks_completed",
                                                      "coins_earned", "coins_spent", "fortune_wheel_spins")}})
        cur += timedelta(days=1)
    all_users = set().union(*users_per_day.values()) if users_per_day else set()
    return {"date_from": date_from, "date_to": date_to, "active_users": len(all_users),
            "avg_dau": round(sum(x["dau"] for x in days) / len(days), 2) if days else 0, "days": days}


# ------------------------------------------------------------------ fortune wheel

def wheel_spins(db: Session, date_from: date, date_to: date, *, user_id: int | None = None,
                prize_type: str | None = None, delivery_status: str | None = None,
                office_id: int | None = None) -> list[dict[str, Any]]:
    start, end = period_bounds(date_from, date_to)
    conds = [ActivityEvent.event_type == fortune_wheel_service.EVENT_TYPE,
             ActivityEvent.occurred_at >= start, ActivityEvent.occurred_at < end]
    if office_id:
        conds.append(User.office_id == office_id)
    if user_id:
        conds.append(ActivityEvent.user_id == user_id)
    if prize_type:
        conds.append(ActivityEvent.event_metadata["prize"]["type"].astext == prize_type)
    if delivery_status:
        conds.append(ActivityEvent.event_metadata["delivery_status"].astext == delivery_status)
    rows = db.execute(select(ActivityEvent, User).join(User, User.id == ActivityEvent.user_id)
                      .where(*conds).order_by(ActivityEvent.occurred_at.desc())).all()
    return [{"spin_id": e.id, "user_id": u.id, "full_name": _full_name(u), "email": u.email,
             "spun_at": e.occurred_at, "spin_number": e.event_metadata.get("spin_number"),
             "price_paid": e.event_metadata.get("price_paid"), "prize_id": e.event_metadata["prize"]["id"],
             "prize_type": e.event_metadata["prize"]["type"], "prize_label": e.event_metadata["prize"]["label"],
             "prize_value": e.event_metadata["prize"].get("value"),
             "delivery_status": e.event_metadata.get("delivery_status")} for e, u in rows]


def wheel_prize_stock(db: Session, *, office_id: int | None = None) -> list[dict[str, Any]]:
    cfg = settings_service.get(db).fortune_wheel
    result = []
    for p in cfg.prizes:
        used = fortune_wheel_service.prize_usage(db, p, office_id=office_id)
        result.append({"id": p.id, "type": p.type, "label": p.label, "is_active": p.is_active,
                       "weight": p.weight, "quantity_limit": p.quantity_limit, "limit_period": p.limit_period,
                       "awarded": used,
                       "remaining": None if p.quantity_limit is None else max(0, p.quantity_limit - used)})
    return result


# ------------------------------------------------------------------ CSV

def to_csv(rows: Iterable[dict[str, Any]], columns: list[tuple[str, str]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow([title for _, title in columns])
    for row in rows:
        values = []
        for key, _ in columns:
            v = row.get(key)
            if isinstance(v, str) and (v.lstrip().startswith(("=", "+", "-", "@")) or v.startswith(("\t", "\r", "\n"))):
                v = "'" + v
            values.append(v.isoformat() if hasattr(v, "isoformat") else ("" if v is None else v))
        writer.writerow(values)
    return ("﻿" + buf.getvalue()).encode("utf-8")
