from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import select

from app.api.v1.endpoints.manager import _scope
from app.core.dependencies import AdminUser, DbSession, ManagerUser
from app.models import User
from app.services import report_service, user_service
from app.utils.time import daterange

router = APIRouter(tags=["Metrics"])


class DayMetrics(BaseModel):
    date: date
    dau: int = 0
    attendance_percent: float | None = None
    tasks_completed: int = 0
    spins: int = 0
    purchases: int = 0
    visits_count: int = 0
    office_time_seconds: int = 0
    missed_weeks: int = 0
    penalty_coins: int = 0
    digital_purchases: int = 0
    physical_purchases: int = 0
    coins_won: int = 0
    physical_prizes: int = 0


def daily(db, date_from, date_to, *, ids=None, user_id=None, office_id=None, department_id=None):
    from app.models import ActivityEvent, CoinTransaction, ShopPurchase, Wallet
    from sqlalchemy import func
    from app.services.attendance_metrics import zone
    from app.utils.time import day_bounds
    from app.services.fortune_wheel_service import EVENT_TYPE
    report_service.period_bounds(date_from, date_to)
    query = select(User).where(User.role == "employee")
    for column, value in ((User.id, user_id), (User.office_id, office_id), (User.department_id, department_id)):
        if value is not None:
            query = query.where(column == value)
    if ids is not None:
        query = query.where(User.id.in_(ids))
    users = list(db.scalars(query))
    for day in daterange(date_from, date_to):
        row = DayMetrics(date=day)
        attended = eligible = 0
        for user in users:
            stat = user_service.statistics(db, user, dates=(day, day))
            start, end = day_bounds(day, zone(db, user))
            purchases = list(db.scalars(select(ShopPurchase).where(
                ShopPurchase.user_id == user.id, ShopPurchase.purchased_at >= start,
                ShopPurchase.purchased_at < end)))
            events = list(db.scalars(select(ActivityEvent.id).where(
                ActivityEvent.user_id == user.id, ActivityEvent.occurred_at >= start,
                ActivityEvent.occurred_at < end,
                ActivityEvent.event_type.in_((EVENT_TYPE, "task_assigned", "task_completed"))).limit(1)))
            attended += stat["attended_days"]
            eligible += stat["eligible_days"]
            row.dau += bool(events or purchases or stat["office_visits"] or stat["tasks_completed"])
            row.tasks_completed += stat["tasks_completed"]
            row.spins += stat["fortune_wheel_spins"]
            row.purchases += len(purchases)
            row.digital_purchases += sum(p.delivery_status is None for p in purchases)
            row.physical_purchases += sum(p.delivery_status is not None for p in purchases)
            row.visits_count += stat["office_visits"]
            row.office_time_seconds += stat["office_time_seconds"]
            row.missed_weeks += stat["missed_weeks"]
            row.penalty_coins += db.scalar(select(func.coalesce(func.sum(-CoinTransaction.amount), 0))
                .join(Wallet).where(Wallet.user_id == user.id, CoinTransaction.source_type == "absence_penalty",
                                    CoinTransaction.created_at >= start, CoinTransaction.created_at < end))
            row.coins_won += stat["fortune_wheel_coins_won"]
            row.physical_prizes += len(stat["fortune_wheel_physical_prizes"])
        row.attendance_percent = round(attended * 100 / eligible, 2) if eligible else None
        yield row


@router.get("/admin/reports/metrics")
def admin_metrics(date_from: date, date_to: date, admin: AdminUser, db: DbSession,
                  user_id: int | None = None, office_id: int | None = None,
                  department_id: int | None = None) -> list[DayMetrics]:
    ids = [] if admin.office_id and office_id not in (None, admin.office_id) else None
    return list(daily(db, date_from, date_to, ids=ids, user_id=user_id,
                      office_id=admin.office_id or office_id, department_id=department_id))


@router.get("/manager/reports/metrics")
def manager_metrics(date_from: date, date_to: date, viewer: ManagerUser, db: DbSession,
                    user_id: int | None = None) -> list[DayMetrics]:
    return list(daily(db, date_from, date_to, ids=_scope(db, viewer), user_id=user_id,
                      office_id=viewer.office_id if viewer.role == "admin" else None))
