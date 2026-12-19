"""Цифровые предметы магазина и юбилейные пороги."""
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import game_config as gc
from app.core.errors import AppError
from app.models import ParticipationMilestone, ShopItem, ShopPurchase, User, UserInventory, UserMilestoneReward
from app.services import audit_service


def item_view(db: Session, i: ShopItem) -> dict[str, Any]:
    owners = db.execute(select(func.count(UserInventory.id)).where(UserInventory.shop_item_id == i.id)).scalar_one()
    sold = db.execute(select(func.count(ShopPurchase.id)).where(ShopPurchase.shop_item_id == i.id)).scalar_one()
    return {"id": i.id, "name": i.name, "description": i.description, "category": i.category,
            "price": i.price, "image_url": i.image_url, "is_active": i.is_active, "created_at": i.created_at,
            "owners_count": int(owners), "purchases_count": int(sold)}


def list_items(db: Session, category: str | None, is_active: bool | None) -> list[dict]:
    conds = [ShopItem.merch.is_(None)]
    if category:
        conds.append(ShopItem.category == category)
    if is_active is not None:
        conds.append(ShopItem.is_active.is_(is_active))
    return [item_view(db, i) for i in db.execute(select(ShopItem).where(*conds).order_by(ShopItem.id)).scalars()]


def get_item(db: Session, item_id: int) -> ShopItem:
    i = db.get(ShopItem, item_id)
    if i is None or i.merch:
        raise AppError(404, "ITEM_NOT_FOUND", "Товар не найден")
    return i


def _check_category(category: str | None) -> None:
    if category is not None and category not in gc.PERSONALIZATION_SLOTS:
        raise AppError(400, "INVALID_CATEGORY", "Неизвестный слот персонализации",
                       {"allowed": gc.PERSONALIZATION_SLOTS})


def create_item(db: Session, admin: User, data: dict[str, Any]) -> ShopItem:
    _check_category(data.get("category"))
    i = ShopItem(name=data["name"], description=data.get("description"), category=data.get("category"),
                 price=data["price"], image_url=data.get("image_url"), is_active=data.get("is_active", True))
    db.add(i)
    db.flush()
    audit_service.log(db, admin.id, "shop_item_created", "shop_item", i.id, data)
    db.commit()
    db.refresh(i)
    return i


def update_item(db: Session, admin: User, item_id: int, data: dict[str, Any]) -> ShopItem:
    i = get_item(db, item_id)
    if "category" in data:
        _check_category(data["category"])
    changes = {}
    for f in ("name", "description", "category", "price", "image_url", "is_active"):
        if f in data and getattr(i, f) != data[f]:
            changes[f] = {"from": getattr(i, f), "to": data[f]}
            setattr(i, f, data[f])
    audit_service.log(db, admin.id, "shop_item_updated", "shop_item", i.id, changes)
    db.commit()
    db.refresh(i)
    return i


def delete_item(db: Session, admin: User, item_id: int) -> None:
    i = get_item(db, item_id)
    if db.execute(select(UserInventory.id).where(UserInventory.shop_item_id == i.id).limit(1)).first():
        raise AppError(409, "ITEM_IN_USE", "Предмет уже есть у пользователей — его можно только отключить")
    audit_service.log(db, admin.id, "shop_item_deleted", "shop_item", i.id, {"name": i.name})
    db.delete(i)
    db.commit()


# ------------------------------------------------------------------ milestones

def milestone_view(db: Session, m: ParticipationMilestone) -> dict[str, Any]:
    awarded = db.execute(select(func.count(UserMilestoneReward.id))
                         .where(UserMilestoneReward.milestone_id == m.id)).scalar_one()
    return {"id": m.id, "name": m.name, "required_days": m.required_days, "reward_coins": m.reward_coins,
            "is_active": m.is_active, "awarded_count": int(awarded)}


def list_milestones(db: Session) -> list[dict]:
    rows = db.execute(select(ParticipationMilestone).order_by(ParticipationMilestone.required_days)).scalars()
    return [milestone_view(db, m) for m in rows]


def _get_milestone(db: Session, mid: int) -> ParticipationMilestone:
    m = db.get(ParticipationMilestone, mid)
    if m is None:
        raise AppError(404, "MILESTONE_NOT_FOUND", "Юбилейный порог не найден")
    return m


def _check_days_unique(db: Session, days: int, exclude_id: int | None = None) -> None:
    conds = [ParticipationMilestone.required_days == days]
    if exclude_id:
        conds.append(ParticipationMilestone.id != exclude_id)
    if db.execute(select(ParticipationMilestone.id).where(*conds)).first():
        raise AppError(409, "MILESTONE_EXISTS", "Порог с таким количеством дней уже есть")


def create_milestone(db: Session, admin: User, data: dict[str, Any]) -> ParticipationMilestone:
    _check_days_unique(db, data["required_days"])
    m = ParticipationMilestone(name=data.get("name") or f"{data['required_days']} дней участия",
                               required_days=data["required_days"], reward_coins=data["reward_coins"],
                               is_active=data.get("is_active", True))
    db.add(m)
    db.flush()
    audit_service.log(db, admin.id, "milestone_created", "milestone", m.id, data)
    db.commit()
    db.refresh(m)
    return m


def update_milestone(db: Session, admin: User, mid: int, data: dict[str, Any]) -> ParticipationMilestone:
    m = _get_milestone(db, mid)
    if "required_days" in data:
        _check_days_unique(db, data["required_days"], m.id)
    for f in ("name", "required_days", "reward_coins", "is_active"):
        if f in data:
            setattr(m, f, data[f])
    audit_service.log(db, admin.id, "milestone_updated", "milestone", m.id, data)
    db.commit()
    db.refresh(m)
    return m


def delete_milestone(db: Session, admin: User, mid: int) -> None:
    m = _get_milestone(db, mid)
    if db.execute(select(UserMilestoneReward.id).where(UserMilestoneReward.milestone_id == m.id).limit(1)).first():
        raise AppError(409, "MILESTONE_IN_USE", "Бонус уже выдавался — порог можно только отключить")
    audit_service.log(db, admin.id, "milestone_deleted", "milestone", m.id, {"required_days": m.required_days})
    db.delete(m)
    db.commit()
