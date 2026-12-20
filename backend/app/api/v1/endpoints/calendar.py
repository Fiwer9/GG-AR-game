from fastapi import APIRouter
from pydantic import BaseModel, Field, model_validator
from sqlalchemy import select

from app.api.v1.endpoints.manager import _ensure_can_view
from app.core.dependencies import AdminUser, CurrentUser, DbSession, ManagerUser
from app.core.errors import AppError
from app.models import Reminder
from app.services import schedule
from app.services.admin.attendance_admin_service import list_workdays
from app.services.locks import lock_user
from app.utils.time import utcnow

router = APIRouter(tags=["Attendance calendar"])
CLOCK = r"^([01][0-9]|2[0-3]):[0-5][0-9]$"


class Preferences(BaseModel):
    enabled: bool = False
    start: str = Field("09:00", pattern=CLOCK)
    end: str = Field("18:00", pattern=CLOCK)

    @model_validator(mode="after")
    def valid(self):
        if self.start >= self.end:
            raise ValueError("Начало должно быть раньше окончания")
        return self


@router.get("/me/reminders")
def preferences(user: CurrentUser) -> Preferences:
    return user.reminders or Preferences()


@router.put("/me/reminders")
def configure(data: Preferences, user: CurrentUser, db: DbSession) -> Preferences:
    user.reminders = data.model_dump()
    db.commit()
    return data


@router.get("/me/notifications")
def notifications(user: CurrentUser, db: DbSession):
    lock_user(db, user.id)
    schedule.remind(db, user, utcnow())
    db.commit()
    rows = db.scalars(select(Reminder).filter_by(user_id=user.id, read=False)
                      .order_by(Reminder.id.desc()).limit(100))
    return [{"id": r.id, "kind": r.kind, "day": r.day, "created_at": r.created_at} for r in rows]


@router.post("/me/notifications/{notification_id}/read", status_code=204)
def mark_read(notification_id: int, user: CurrentUser, db: DbSession) -> None:
    row = db.get(Reminder, notification_id)
    if not row or row.user_id != user.id:
        raise AppError(404, "NOT_FOUND", "Уведомление не найдено")
    row.read = True
    db.commit()


def report(db, uid):
    return {"weeks": schedule.history(db, uid),
            "absences": [d for d in list_workdays(db, uid, None, None)
                         if d["attendance_status"] in schedule.EXCUSED_STATUSES]}


@router.get("/me/attendance")
def mine(user: CurrentUser, db: DbSession):
    return report(db, user.id)


@router.get("/manager/employees/{user_id}/attendance")
def employee(user_id: int, viewer: ManagerUser, db: DbSession):
    return report(db, _ensure_can_view(db, viewer, user_id).id)


@router.get("/admin/users/{user_id}/attendance")
def admin_report(user_id: int, admin: AdminUser, db: DbSession):
    from app.services.admin.users_service import get_user
    return report(db, get_user(db, user_id).id)


class Keys(BaseModel):
    p256dh: str = Field(pattern=r"^[A-Za-z0-9_-]{87}={0,1}$")
    auth: str = Field(pattern=r"^[A-Za-z0-9_-]{22}={0,2}$")


class Subscription(BaseModel):
    endpoint: str = Field(max_length=1800, pattern=r"^https://(fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|([a-z0-9-]+\.)?push\.apple\.com|[a-z0-9-]+\.notify\.windows\.com)/[^\s#]+$")
    keys: Keys


@router.get("/me/push-key")
def public_key(user: CurrentUser):
    from app.services import push
    return {"public_key": push.settings.vapid_public_key if push.enabled() else None}


@router.post("/me/push-subscriptions")
def subscribe(data: Subscription, user: CurrentUser, db: DbSession):
    from app.models.mvp import PushSubscription
    from app.services import push
    if not push.enabled():
        raise AppError(503, "PUSH_DISABLED", "Используйте уведомления на сайте")
    lock_user(db, user.id)
    row = db.scalar(select(PushSubscription).filter_by(endpoint=data.endpoint))
    if row and row.user_id != user.id:
        raise AppError(409, "SUBSCRIPTION_IN_USE", "Обновите подписку в браузере")
    if not row:
        row = PushSubscription(user_id=user.id, endpoint=data.endpoint, created_at=utcnow())
        db.add(row)
    row.auth, row.p256dh = data.keys.auth, data.keys.p256dh
    db.commit()
    return {"id": row.id}


@router.delete("/me/push-subscriptions/{subscription_id}", status_code=204)
def unsubscribe(subscription_id: int, user: CurrentUser, db: DbSession) -> None:
    from app.models.mvp import PushSubscription
    row = db.get(PushSubscription, subscription_id)
    if row and row.user_id == user.id:
        db.delete(row)
        db.commit()
