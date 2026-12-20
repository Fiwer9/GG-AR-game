"""Настройки игровой экономики, изменяемые администратором во время работы.

В схеме БД нет таблицы настроек, поэтому для MVP каждая правка сохраняется
событием activity_events (event_type='admin.settings_updated', metadata.settings =
полный снимок настроек). Действует последний снимок; значения по умолчанию —
из app/core/game_config.py и переменных окружения. Одновременно это журнал
изменений настроек.
"""
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import game_config as gc
from app.core.config import settings as env
from app.core.errors import AppError
from app.models import ActivityEvent, Office, ShopItem, User
from app.services.audit_service import request_context

EVENT_TYPE = "admin.settings_updated"


class RewardSettings(BaseModel):
    question: int = Field(gc.QUESTION_CORRECT_REWARD, ge=0, le=1000)
    blitz_per_correct: int = Field(gc.BLITZ_PER_CORRECT_REWARD, ge=0, le=1000)
    blitz_all_correct_bonus: int = Field(gc.BLITZ_ALL_CORRECT_BONUS, ge=0, le=1000)
    route_step: int = Field(gc.ROUTE_STEP_REWARD, ge=0, le=1000)
    route_completion_bonus: int = Field(gc.ROUTE_COMPLETION_BONUS, ge=0, le=1000)
    daily_first_action: int = Field(gc.DAILY_FIRST_ACTION_BONUS, ge=0, le=1000)


class CooldownSettings(BaseModel):
    question: int = Field(gc.DEFAULT_COOLDOWN_DAYS["question"], ge=0, le=3650)
    blitz: int = Field(gc.DEFAULT_COOLDOWN_DAYS["blitz"], ge=0, le=3650)
    route: int = Field(gc.DEFAULT_COOLDOWN_DAYS["route"], ge=0, le=3650)
    other: int = Field(gc.DEFAULT_COOLDOWN_DAYS["other"], ge=0, le=3650)


class WheelPrizeSettings(BaseModel):
    id: str = Field(min_length=1, max_length=50, pattern=r"^[a-z0-9_\-]+$")
    type: Literal["nothing", "coins", "shop_item", "physical"]
    label: str = Field(min_length=1, max_length=200)
    value: int = Field(0, ge=0, le=100000)
    shop_item_id: int | None = None
    weight: int = Field(ge=1, le=1_000_000)
    quantity_limit: int | None = Field(None, ge=0)
    limit_period: Literal["total", "year"] = "total"
    section: int | None = Field(None, ge=1, le=8)
    resets_price: bool = False
    is_active: bool = True

    @model_validator(mode="after")
    def _check(self):
        if self.type == "coins" and self.value <= 0:
            raise ValueError("Для приза coins нужно value > 0")
        if self.type == "shop_item" and not self.shop_item_id and self.id != "digital":
            raise ValueError("Для приза shop_item нужен shop_item_id")
        return self


def _default_prizes() -> list[WheelPrizeSettings]:
    # Weights in tenths of a percent. Section 7 contains two prize types.
    coins = [WheelPrizeSettings(id=f"coins_{value}", type="coins", label=f"{value} Альфа-коинов",
                                weight=weight, value=value, section=i)
             for i, (value, weight) in enumerate(((10, 260), (20, 160), (40, 80), (100, 20)), 1)]
    return coins + [
        WheelPrizeSettings(id="digital", type="shop_item", label="Цифровой предмет", weight=415, section=7),
        *[WheelPrizeSettings(id=key, type="physical", label=label, weight=weight, section=section,
                             quantity_limit=0, limit_period="year", is_active=False, resets_price=section != 7)
          for key, label, weight, section in (
              ("day_off", "Дополнительный выходной", 15, 5), ("parking", "Парковка", 15, 6),
              ("merch", "Мелкий мерч", 30, 7), ("hoodie", "Одежда", 5, 8))]
    ]


class WheelSettings(BaseModel):
    max_spins_per_day: int = Field(5, ge=1, le=100)
    # Цена n-й попытки с момента сброса = prices[n-1]; если попыток больше, чем цен, — последняя цена.
    prices: list[int] = Field(default_factory=lambda: [10, 20, 40, 70, 110], min_length=1, max_length=100)
    require_office_presence: bool = True
    prizes: list[WheelPrizeSettings] = Field(default_factory=_default_prizes, min_length=1)

    @model_validator(mode="after")
    def _check(self):
        if any(p < 0 for p in self.prices):
            raise ValueError("Цена попытки не может быть отрицательной")
        ids = [p.id for p in self.prizes]
        if len(ids) != len(set(ids)):
            raise ValueError("id призов должны быть уникальны")
        if not any(p.is_active for p in self.prizes):
            raise ValueError("Нужен хотя бы один активный приз")
        return self

    def price_for(self, spin_number: int) -> int:
        return self.prices[min(spin_number, len(self.prices)) - 1]


class RuntimeSettings(BaseModel):
    self_registration_enabled: bool = Field(default_factory=lambda: env.self_registration_enabled)
    daily_game_coin_limit: int = Field(gc.DAILY_GAME_COIN_LIMIT, ge=0, le=100000)
    rewards: RewardSettings = Field(default_factory=RewardSettings)
    cooldown_days: CooldownSettings = Field(default_factory=CooldownSettings)
    fortune_wheel: WheelSettings = Field(default_factory=WheelSettings)


def _deep_merge(base: dict[str, Any], patch: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = _deep_merge(result[key], value)
        else:
            result[key] = value
    return result


def _latest_event(db: Session) -> ActivityEvent | None:
    return db.execute(
        select(ActivityEvent)
        .where(ActivityEvent.event_type == EVENT_TYPE)
        .order_by(ActivityEvent.occurred_at.desc(), ActivityEvent.id.desc())
        .limit(1)
    ).scalar_one_or_none()


def get(db: Session) -> RuntimeSettings:
    event = _latest_event(db)
    if event is None:
        return RuntimeSettings()
    stored = (event.event_metadata or {}).get("settings", {})
    merged = _deep_merge(RuntimeSettings().model_dump(), stored)
    # Existing settings events contain full snapshots, including the previous default.
    if "section" not in merged["fortune_wheel"]["prizes"][0] and merged["fortune_wheel"]["prices"] == [10, 20, 40, 70, 100]:
        merged["fortune_wheel"]["prices"] = [10, 20, 40, 70, 110]
    return RuntimeSettings.model_validate(merged)


def lock_settings(db: Session) -> None:
    db.execute(select(func.pg_advisory_xact_lock(718202622)))


def update(db: Session, admin_id: int, patch: dict[str, Any], reason: str | None) -> RuntimeSettings:
    lock_settings(db)
    current = get(db).model_dump()
    try:
        new = RuntimeSettings.model_validate(_deep_merge(current, patch))
    except ValueError as exc:
        raise AppError(400, "INVALID_SETTINGS", "Некорректные настройки", {"errors": str(exc)})
    if "fortune_wheel" in patch:
        prize_items = {prize.shop_item_id for prize in new.fortune_wheel.prizes
                       if prize.is_active and prize.shop_item_id}
        deleted_item = db.scalar(select(ShopItem.id).where(
            ShopItem.id.in_(prize_items), ShopItem.deleted_at.is_not(None)).limit(1))
        if deleted_item is not None:
            raise AppError(409, "PRIZE_ITEM_DELETED", "Замените удалённый товар в настройках приза")
    updated = new.model_dump()
    details = {key: {"from": current[key], "to": updated[key]} for key in patch if current[key] != updated[key]}
    actor = db.get(User, admin_id)
    offices = list(db.scalars(select(Office.id).limit(2)))
    office_id = actor.office_id if actor and actor.office_id else (offices[0] if len(offices) == 1 else None)
    db.add(ActivityEvent(
        user_id=admin_id,
        event_type=EVENT_TYPE,
        event_metadata={"settings": new.model_dump(), "changes": patch, "reason": reason,
                        "details": details, "office_id": office_id, "request_id": request_context.get(),
                        "target_type": "settings", "target_id": office_id},
    ))
    db.commit()
    return new
