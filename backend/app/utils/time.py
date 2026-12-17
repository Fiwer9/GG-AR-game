from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from app.core.config import settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def tz(name: str | None = None) -> ZoneInfo:
    return ZoneInfo(name or settings.business_timezone)


def local_date(moment: datetime, tz_name: str | None = None) -> date:
    return moment.astimezone(tz(tz_name)).date()


def day_bounds(day: date, tz_name: str | None = None) -> tuple[datetime, datetime]:
    """Начало и конец (не включительно) локального дня в UTC."""
    zone = tz(tz_name)
    start = datetime.combine(day, time.min, tzinfo=zone)
    end = start + timedelta(days=1)
    return start.astimezone(timezone.utc), end.astimezone(timezone.utc)


def business_today(now: datetime | None = None) -> date:
    return local_date(now or utcnow())


def business_day_bounds(now: datetime | None = None) -> tuple[datetime, datetime]:
    return day_bounds(business_today(now))


def daterange(start: date, end: date):
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)
