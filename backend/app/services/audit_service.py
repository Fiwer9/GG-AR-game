"""Журнал действий администратора.

Без новой таблицы: записи хранятся в activity_events с event_type 'admin.<action>'
(user_id — администратор, metadata — объект, изменения и причина).
"""
from contextvars import ContextVar
from datetime import datetime
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import String, and_, cast, func, or_, select
from sqlalchemy.orm import Session

from app.models import ActivityEvent, GamePoint, Office, OfficeVisit, QrDevice, ShopItem, ShopPurchase, User

PREFIX = "admin."
request_context: ContextVar[str | None] = ContextVar("request_id", default=None)


def log(
    db: Session,
    admin_id: int,
    action: str,
    target_type: str,
    target_id: int | str | None,
    details: dict[str, Any] | None = None,
    reason: str | None = None,
) -> ActivityEvent:
    """Добавляет запись в текущую транзакцию (commit выполняет вызывающий код)."""
    details = details or {}
    models = {"user": User, "game_point": GamePoint, "office_visit": OfficeVisit,
              "qr_device": QrDevice, "shop_item": ShopItem}
    office_id = None
    if target_type == "office":
        office_id = target_id
    elif target_type in models and target_id is not None:
        row = db.get(models[target_type], target_id)
        office_id = row.office_id if row else None
    elif target_type == "shop_purchase" and target_id is not None:
        purchase = db.get(ShopPurchase, target_id)
        item = db.get(ShopItem, purchase.shop_item_id) if purchase else None
        office_id = item.office_id if item else None
    elif details.get("user_id"):
        target = db.get(User, details["user_id"])
        office_id = target.office_id if target else None
    if office_id is None and target_type in {"task", "milestone", "department", "shop_item"}:
        offices = list(db.scalars(select(Office.id).limit(2)))
        office_id = offices[0] if len(offices) == 1 else None
    event = ActivityEvent(
        user_id=admin_id,
        event_type=f"{PREFIX}{action}",
        event_metadata=jsonable_encoder({
            "request_id": request_context.get(),
            "office_id": office_id,
            "target_type": target_type,
            "target_id": target_id,
            "details": details or {},
            "reason": reason,
        }),
    )
    db.add(event)
    db.flush()
    return event


def list_entries(
    db: Session,
    *,
    limit: int,
    offset: int,
    admin_id: int | None = None,
    office_id: int | None = None,
    action: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> tuple[list[dict[str, Any]], int]:
    conds = [ActivityEvent.event_type.like(f"{PREFIX}%")]
    if office_id:
        metadata = ActivityEvent.event_metadata
        recorded = metadata["office_id"].astext
        kind, target = metadata["target_type"].astext, metadata["target_id"].astext
        legacy = [and_(kind == "office", target == str(office_id))]
        for label, model in (("user", User), ("office_visit", OfficeVisit), ("game_point", GamePoint),
                             ("qr_device", QrDevice), ("shop_item", ShopItem)):
            local = select(cast(model.id, String)).where(model.office_id == office_id)
            legacy.append(and_(kind == label, target.in_(local)))
        legacy.append(and_(kind.in_(("task", "milestone", "department", "shop_item")),
                           ActivityEvent.user_id.in_(select(User.id).where(User.office_id == office_id))))
        conds.append(or_(recorded == str(office_id), and_(recorded.is_(None), or_(*legacy))))
    if admin_id:
        conds.append(ActivityEvent.user_id == admin_id)
    if action:
        conds.append(ActivityEvent.event_type == f"{PREFIX}{action}")
    if target_type:
        conds.append(ActivityEvent.event_metadata["target_type"].astext == target_type)
    if target_id:
        conds.append(ActivityEvent.event_metadata["target_id"].astext == str(target_id))
    if date_from:
        conds.append(ActivityEvent.occurred_at >= date_from)
    if date_to:
        conds.append(ActivityEvent.occurred_at < date_to)
    total = db.execute(select(func.count(ActivityEvent.id)).where(*conds)).scalar_one()
    rows = db.execute(
        select(ActivityEvent, User.email)
        .join(User, User.id == ActivityEvent.user_id)
        .where(*conds)
        .order_by(ActivityEvent.occurred_at.desc(), ActivityEvent.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    items = []
    for e, email in rows:
        m = e.event_metadata or {}
        items.append({
            "id": e.id,
            "admin_id": e.user_id,
            "admin_email": email,
            "action": e.event_type[len(PREFIX):],
            "request_id": m.get("request_id"),
            "target_type": m.get("target_type"),
            "target_id": m.get("target_id"),
            "details": m.get("details") or {"changes": m.get("changes")},
            "reason": m.get("reason"),
            "occurred_at": e.occurred_at,
        })
    return items, int(total)
