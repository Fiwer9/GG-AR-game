from datetime import date, timedelta

from sqlalchemy import select

from app.models import EmployeeWorkday, OfficeVisit
from app.services.schedule import zone
from app.utils.time import daterange, day_bounds, local_date, utcnow

EXCUSED = {"vacation", "sick_leave", "remote"}


def period(db, user, name):
    timezone = zone(db, user)
    today = local_date(utcnow(), timezone)
    joined = local_date(user.created_at, timezone)
    start = {"week": today - timedelta(days=today.weekday()), "month": today.replace(day=1)}.get(name, joined)
    return start, today, timezone


def attendance(db, user, start, end, timezone):
    first = max(start, local_date(user.created_at, timezone))
    today = local_date(utcnow(), timezone)
    last = min(end, today - timedelta(days=1))
    workdays = {row.work_date: row for row in db.scalars(select(EmployeeWorkday).where(
        EmployeeWorkday.user_id == user.id, EmployeeWorkday.work_date.between(first, last)))}
    eligible = set()
    for day in daterange(first, last):
        planned = workdays.get(day)
        is_workday = planned.is_workday if planned else day.weekday() < 5
        if is_workday and (not planned or planned.attendance_status not in EXCUSED):
            eligible.add(day)
    visits = db.scalars(select(OfficeVisit.check_in_at).where(
        OfficeVisit.user_id == user.id, OfficeVisit.check_in_at >= day_bounds(first, timezone)[0],
        OfficeVisit.check_in_at < day_bounds(last, timezone)[1]))
    attended = eligible & {local_date(at, timezone) for at in visits}
    return {"attended_days": len(attended), "eligible_days": len(eligible),
            "attendance_percent": round(len(attended) * 100 / len(eligible), 2) if eligible else None}
