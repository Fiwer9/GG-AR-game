"""Office-local calendar. Callers hold the user lock until commit."""
import logging
from datetime import timedelta

from sqlalchemy import select

from app.core.config import settings
from app.infrastructure.database.session import SessionLocal
from app.models import AttendanceWeek, EmployeeWorkday, Office, OfficeVisit, Reminder, User
from app.services import coin_service
from app.services.locks import lock_user
from app.services.report_service import EXCUSED_STATUSES
from app.utils.time import day_bounds, local_date, tz, utcnow

DAY = timedelta(days=1)
WEEK = 7 * DAY
log = logging.getLogger(__name__)


def zone(db, user):
    return db.get(Office, user.office_id).timezone if user.office_id else settings.business_timezone


def excused(db, uid, start):
    days = db.scalars(select(EmployeeWorkday.work_date).where(
        EmployeeWorkday.user_id == uid, EmployeeWorkday.work_date >= start,
        EmployeeWorkday.work_date < start + WEEK,
        EmployeeWorkday.attendance_status.in_(EXCUSED_STATUSES)))
    return len(set(days)) == 7


def settle(db, user, now, pilot):
    name = zone(db, user)
    today = local_date(now, name)
    first = max(pilot, local_date(user.created_at, name))
    start = first + DAY * (-first.weekday() % 7)
    previous = db.scalar(select(AttendanceWeek).where(AttendanceWeek.user_id == user.id)
                         .order_by(AttendanceWeek.week_start.desc()).limit(1))
    streak = previous.streak if previous else 0
    if previous:
        start = max(start, previous.week_start + WEEK)
    while start + 9 * DAY <= today:
        visit = db.scalar(select(OfficeVisit.id).where(
            OfficeVisit.user_id == user.id, OfficeVisit.check_in_at >= day_bounds(start, name)[0],
            OfficeVisit.check_in_at < day_bounds(start + WEEK, name)[0]).limit(1))
        assessed = charged = 0
        if visit:
            status, streak = "present", 0
        elif excused(db, user.id, start):
            status = "excused"
        else:
            status = "missed"
            streak += 1
            assessed = streak * 10
            charged = min(assessed, coin_service.get_or_create_wallet(db, user.id, for_update=True).balance)
        row = AttendanceWeek(user_id=user.id, week_start=start, status=status,
                             streak=streak, assessed=assessed, charged=charged)
        db.add(row)
        db.flush()
        if charged:
            coin_service.debit(db, user.id, charged, reason=f"Пропуск недели {start}",
                               source_type="absence_penalty", source_id=row.id,
                               idempotency_key=f"penalty:{user.id}:{start}")
        start += WEEK


def refund(db, user, now):
    today = local_date(now, zone(db, user))
    for row in db.scalars(select(AttendanceWeek).where(
            AttendanceWeek.user_id == user.id, AttendanceWeek.status == "missed",
            AttendanceWeek.week_start >= today - 20 * DAY).with_for_update()):
        if not excused(db, user.id, row.week_start):
            continue
        row.status, row.refunded_at = "refunded", now
        row.streak = max(0, row.streak - 1)
        if row.charged:
            coin_service.credit(db, user.id, row.charged, source_type="absence_refund", source_id=row.id,
                                reason=f"Возврат за неделю {row.week_start}",
                                idempotency_key=f"refund:{user.id}:{row.week_start}")


def history(db, uid):
    return list(db.scalars(select(AttendanceWeek).where(AttendanceWeek.user_id == uid)
                           .order_by(AttendanceWeek.week_start.desc())))


def summary(db, uid):
    rows = history(db, uid)
    return {"missed_weeks": sum(w.status == "missed" for w in rows),
            "penalty_coins": sum(w.charged for w in rows),
            "refunded_coins": sum(w.charged for w in rows if w.refunded_at)}


def remind(db, user, now):
    prefs = user.reminders or {}
    if not prefs.get("enabled"):
        return
    name = zone(db, user)
    moment = now.astimezone(tz(name))
    day = moment.date()
    clock = moment.strftime("%H:%M")
    if clock < prefs["start"]:
        return
    kind = "exit" if clock >= prefs["end"] else "entry"
    visit = db.scalar(select(OfficeVisit).where(OfficeVisit.user_id == user.id,
                      OfficeVisit.check_in_at >= day_bounds(day, name)[0])
                      .order_by(OfficeVisit.check_in_at.desc()).limit(1))
    if (kind == "entry" and visit) or (kind == "exit" and (not visit or visit.status != "open")):
        return
    if db.scalar(select(Reminder.id).filter_by(user_id=user.id, day=day, kind=kind)) is None:
        db.add(Reminder(user_id=user.id, day=day, kind=kind, created_at=now))
        db.flush()


def tick():
    now = utcnow()
    pilot = settings.penalties_start
    with SessionLocal() as db:
        query = select(User.id).where(User.is_active)
        if not pilot:
            query = query.where(User.reminders.is_not(None))
        ids = db.scalars(query).all()
    for uid in ids:
        try:
            with SessionLocal.begin() as db:
                user = lock_user(db, uid)
                if not user.is_active:
                    continue
                if pilot and user.role == "employee":
                    settle(db, user, now, pilot)
                remind(db, user, now)
        except Exception:
            log.exception("Schedule failed for user %s", uid)
    from app.services.push import dispatch
    dispatch()
