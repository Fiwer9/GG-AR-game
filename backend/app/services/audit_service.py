"""Журнал действий администратора.

Без новой таблицы: записи хранятся в activity_events с event_type 'admin.<action>'
(user_id — администратор, metadata — объект, изменения и причина).
"""
from contextvars import ContextVar
from datetime import datetime
from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import ActivityEvent, User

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
    event = ActivityEvent(
        user_id=admin_id,
        event_type=f"{PREFIX}{action}",
        event_metadata=jsonable_encoder({
            "request_id": request_context.get(),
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
    action: str | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
) -> tuple[list[dict[str, Any]], int]:
    conds = [ActivityEvent.event_type.like(f"{PREFIX}%")]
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
