from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    CoinTransaction,
    Department,
    OfficeVisit,
    ParticipationMilestone,
    ShopPurchase,
    TaskAssignment,
    TaskCompletion,
    User,
    UserInventory,
    UserMilestoneReward,
)
from app.schemas.user import UserUpdate
from app.services import attendance_service, coin_service, fortune_wheel_service, shop_service


def _avatar_url(equipped: list) -> str | None:
    # В схеме нет поля аватара; для MVP аватар = изображение экипированного предмета avatar_frame.
    for inv, item in equipped:
        if item.category == "avatar_frame":
            return item.image_url
    return None


def profile(db: Session, user: User) -> dict[str, Any]:
    department = db.get(Department, user.department_id) if user.department_id else None
    equipped = shop_service.equipped(db, user.id)
    wallet = coin_service.get_or_create_wallet(db, user.id)
    db.commit()
    full_name = " ".join(p for p in (user.last_name, user.first_name, user.patronymic) if p)
    return {
        "id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "patronymic": user.patronymic,
        "full_name": full_name,
        "role": user.role,
        "is_active": user.is_active,
        "office_id": user.office_id,
        "department": (
            {"id": department.id, "name": department.name, "manager_id": department.manager_id}
            if department else None
        ),
        "ar_avatar": user.avatar,
        "avatar_url": _avatar_url(equipped),
        "equipped_items": [
            {"inventory_item_id": inv.id, "shop_item_id": item.id, "name": item.name,
             "slot": item.category, "image_url": item.image_url}
            for inv, item in equipped
        ],
        "wallet": {"balance": wallet.balance},
    }


def update_profile(db: Session, user: User, data: UserUpdate) -> User:
    for field, value in data.model_dump(exclude_unset=True).items():
        if field in ("first_name", "last_name") and value is None:
            continue
        setattr(user, field, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(user)
    return user


def statistics(db: Session, user: User) -> dict[str, Any]:
    wallet = coin_service.get_or_create_wallet(db, user.id)
    earned = db.execute(
        select(func.coalesce(func.sum(CoinTransaction.amount), 0)).where(
            CoinTransaction.wallet_id == wallet.id, CoinTransaction.amount > 0)
    ).scalar_one()
    spent = db.execute(
        select(func.coalesce(func.sum(-CoinTransaction.amount), 0)).where(
            CoinTransaction.wallet_id == wallet.id, CoinTransaction.amount < 0)
    ).scalar_one()
    tasks_completed = db.execute(
        select(func.count(TaskCompletion.id))
        .join(TaskAssignment, TaskAssignment.id == TaskCompletion.assignment_id)
        .where(TaskAssignment.user_id == user.id, TaskCompletion.status == "completed")
    ).scalar_one()
    items_purchased = db.execute(
        select(func.count(UserInventory.id)).where(UserInventory.user_id == user.id)
    ).scalar_one()
    paid_purchases = db.execute(
        select(func.count(ShopPurchase.id)).where(ShopPurchase.user_id == user.id)
    ).scalar_one()
    visits = db.execute(select(func.count(OfficeVisit.id)).where(OfficeVisit.user_id == user.id)).scalar_one()
    office_time = db.execute(
        select(func.coalesce(func.sum(func.extract("epoch", OfficeVisit.check_out_at - OfficeVisit.check_in_at)), 0))
        .where(OfficeVisit.user_id == user.id, OfficeVisit.check_out_at.is_not(None))
    ).scalar_one()
    milestones = db.execute(
        select(UserMilestoneReward, ParticipationMilestone)
        .join(ParticipationMilestone, ParticipationMilestone.id == UserMilestoneReward.milestone_id)
        .where(UserMilestoneReward.user_id == user.id)
        .order_by(ParticipationMilestone.required_days)
    ).all()
    db.commit()
    from app.services.schedule import summary
    return {
        **summary(db, user.id),
        "coins_earned_total": int(earned),
        "coins_spent_total": int(spent),
        "tasks_completed": int(tasks_completed),
        "items_purchased": int(items_purchased),
        "paid_purchases": int(paid_purchases),
        "participation_days": attendance_service.participation_days(db, user.id),
        "office_visits": int(visits),
        "office_time_seconds": int(office_time),
        # Определение game_time_seconds в ТЗ не согласовано -> null (допускается ТЗ, п.10.2).
        "game_time_seconds": None,
        "milestone_rewards": [
            {"milestone_id": m.id, "name": m.name, "required_days": m.required_days,
             "reward_coins": m.reward_coins, "awarded_at": r.awarded_at}
            for r, m in milestones
        ],
        "daily_game_coin_limit": coin_service.daily_limit(db),
        **fortune_wheel_service.user_summary(db, user.id),
    }
