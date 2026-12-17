import json
import logging
from datetime import timedelta

from pywebpush import WebPushException, webpush
from sqlalchemy import select

from app.core.config import settings
from app.infrastructure.database.session import SessionLocal
from app.models import Reminder, User
from app.models.mvp import PushSubscription
from app.utils.time import utcnow


def enabled():
    return bool(settings.vapid_public_key and settings.vapid_private_key and settings.vapid_subject)


def dispatch():
    if not enabled():
        return
    # Claim in a short transaction. The in-app inbox remains available on delivery errors.
    with SessionLocal.begin() as db:
        rows = db.scalars(select(Reminder).where(
            ~Reminder.read, ~Reminder.push_attempted, Reminder.created_at >= utcnow() - timedelta(minutes=15)
        ).order_by(Reminder.id).limit(100).with_for_update(skip_locked=True)).all()
        batch = [(r.id, r.user_id, r.kind) for r in rows]
        for r in rows:
            r.push_attempted = True
    for rid, uid, kind in batch:
        with SessionLocal.begin() as db:
            user = db.get(User, uid)
            if not user or not user.is_active or not (user.reminders or {}).get("enabled"):
                continue
            for sub in db.scalars(select(PushSubscription).filter_by(user_id=uid)):
                try:
                    webpush(subscription_info={"endpoint": sub.endpoint,
                                               "keys": {"auth": sub.auth, "p256dh": sub.p256dh}},
                            data=json.dumps({"id": rid, "kind": kind}), timeout=5, ttl=900,
                            vapid_private_key=settings.vapid_private_key,
                            vapid_claims={"sub": settings.vapid_subject})
                    sub.last_used_at = utcnow()
                except WebPushException as exc:
                    if getattr(exc.response, "status_code", None) in (404, 410):
                        db.delete(sub)
                    else:
                        logging.warning("Push declined for subscription %s", sub.id)
                except Exception:
                    logging.warning("Push unavailable for subscription %s", sub.id)
