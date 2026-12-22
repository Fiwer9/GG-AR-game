from sqlalchemy import select

from app.core.config import settings
from app.models import Office, OfficeVisit, User
from app.utils.time import day_bounds, local_date, utcnow


def office_for_player(db, user_id, now):
    latest = db.execute(select(OfficeVisit.check_in_at, Office)
                        .join(Office, Office.id == OfficeVisit.office_id)
                        .where(OfficeVisit.user_id == user_id)
                        .order_by(OfficeVisit.check_in_at.desc(), OfficeVisit.id.desc()).limit(1)).first()
    if latest and local_date(latest[0], latest[1].timezone) == local_date(now, latest[1].timezone):
        return latest[1]
    user = db.get(User, user_id)
    if user and user.office_id:
        return db.get(Office, user.office_id)
    offices = list(db.scalars(select(Office).where(Office.is_active).limit(2)))
    return offices[0] if len(offices) == 1 else None


def game_day(db, user_id, now=None):
    now = now or utcnow()
    office = office_for_player(db, user_id, now)
    timezone = office.timezone if office else settings.business_timezone
    date = local_date(now, timezone)
    return office, date, day_bounds(date, timezone)


def has_open_visit(db, user_id, now=None):
    now = now or utcnow()
    office, _, (start, end) = game_day(db, user_id, now)
    return bool(office and office.is_active and db.scalar(select(OfficeVisit.id).where(
        OfficeVisit.user_id == user_id, OfficeVisit.office_id == office.id, OfficeVisit.status == "open",
        OfficeVisit.check_out_at.is_(None), OfficeVisit.check_in_at >= start,
        OfficeVisit.check_in_at < end).limit(1)))
