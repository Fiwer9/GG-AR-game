from collections import defaultdict
from datetime import timedelta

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


def attendance_batch(db, users, start, end, timezone, *, include_today=False):
    if not users:
        return {}
    ids = [user.id for user in users]
    today = local_date(utcnow(), timezone)
    last = min(end, today if include_today else today - timedelta(days=1))
    workdays = defaultdict(dict)
    visits = defaultdict(set)
    if start <= last:
        for row in db.scalars(select(EmployeeWorkday).where(
                EmployeeWorkday.user_id.in_(ids), EmployeeWorkday.work_date.between(start, last))):
            workdays[row.user_id][row.work_date] = row
        for uid, moment in db.execute(select(OfficeVisit.user_id, OfficeVisit.check_in_at).where(
                OfficeVisit.user_id.in_(ids), OfficeVisit.check_in_at >= day_bounds(start, timezone)[0],
                OfficeVisit.check_in_at < day_bounds(last, timezone)[1])):
            visits[uid].add(local_date(moment, timezone))
    results = {}
    for user in users:
        eligible = set()
        first = max(start, local_date(user.created_at, timezone))
        for day in daterange(first, last):
            planned = workdays[user.id].get(day)
            is_workday = planned.is_workday if planned else day.weekday() < 5
            if is_workday and (not planned or planned.attendance_status not in EXCUSED):
                eligible.add(day)
        attended = eligible & visits[user.id]
        results[user.id] = {
            "attended_days": len(attended), "eligible_days": len(eligible),
            "attendance_percent": round(len(attended) * 100 / len(eligible), 2) if eligible else None,
        }
    return results


def attendance(db, user, start, end, timezone, *, include_today=False):
    return attendance_batch(db, [user], start, end, timezone, include_today=include_today)[user.id]
