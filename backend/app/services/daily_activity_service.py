from datetime import date

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import DailyActivity

_COUNTERS = {
    "tasks_completed",
    "coins_earned",
    "coins_spent",
    "office_visits_count",
    "game_time_seconds",
    "site_time_seconds",
    "sessions_count",
}


def bump(db: Session, user_id: int, activity_date: date, **increments: int) -> None:
    """Атомарно увеличивает счётчики агрегата DailyActivity (upsert)."""
    values = {k: v for k, v in increments.items() if v}
    unknown = set(values) - _COUNTERS
    if unknown:
        raise ValueError(f"Unknown DailyActivity counters: {unknown}")
    if not values:
        return
    table = DailyActivity.__table__
    stmt = insert(table).values(user_id=user_id, activity_date=activity_date, **values)
    stmt = stmt.on_conflict_do_update(
        constraint="uq_daily_activity_user_date",
        set_={k: table.c[k] + stmt.excluded[k] for k in values},
    )
    db.execute(stmt)
