"""Колесо фортуны.

В схеме БД нет таблицы FortuneWheelSpin, поэтому для MVP:
- каждое вращение фиксируется в activity_events (event_type='fortune_wheel_spin',
  metadata: request_id, spin_number, local_date, price_paid, prize, tx ids,
  delivery_status для реальных призов);
- оплата — CoinTransaction(spend, source_type='fortune_wheel_spin');
- выигрыш коинов — CoinTransaction(earn, source_type='fortune_wheel_prize'),
  не входит в дневной игровой лимит.
Параметры (лимит попыток, шкала цен, требование присутствия в офисе, призы с
весами и лимитами количества) настраиваются администратором — settings_service.

Правила ТЗ v4:
- доступно только при подтверждённом нахождении в офисе: сегодня (по часовому
  поясу офиса) есть открытый визит, зарегистрированный входным QR;
- не более max_spins_per_day попыток в календарный день по времени основного офиса;
- цена растёт по шкале prices до понедельника или крупного приза;
- приз с исчерпанным количеством (quantity_limit за период) не выпадает;
- цифровой предмет (shop_item), который уже есть у пользователя, не выпадает.
"""
import random
from datetime import date, datetime, timedelta
from app.models import User
from app.core.config import settings
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import game_config as gc
from app.core.errors import SPIN_NOT_AVAILABLE, AppError
from app.models import ActivityEvent, Office, OfficeVisit, ShopItem, UserInventory
from app.services import coin_service, settings_service
from app.services.locks import lock_user
from app.services.settings_service import WheelPrizeSettings, WheelSettings
from app.utils.time import business_day_bounds, business_today, day_bounds, local_date, utcnow

EVENT_TYPE = "fortune_wheel_spin"
OFFICE_PRESENCE_REQUIRED = "OFFICE_PRESENCE_REQUIRED"
_rng = random.SystemRandom()


def _calendar(db, user_id):
    user = db.get(User, user_id)
    name = db.get(Office, user.office_id).timezone if user.office_id else settings.business_timezone
    today = local_date(utcnow(), name)
    monday = today - timedelta(days=today.weekday())
    return today, day_bounds(today, name), day_bounds(monday, name)[0], day_bounds(monday + timedelta(days=7), name)[0]


def _price_index(db, user_id):
    start = _calendar(db, user_id)[2]
    events = db.scalars(select(ActivityEvent.event_metadata).where(
        ActivityEvent.user_id == user_id, ActivityEvent.event_type == EVENT_TYPE,
        ActivityEvent.occurred_at >= start).order_by(ActivityEvent.id.desc()))
    index = 1
    for event in events:
        prize = event["prize"]
        if prize.get("resets_price", prize["id"] in ("hoodie", "day_off", "parking")):
            break
        index += 1
    return index


def _spins_today(db: Session, user_id: int) -> int:
    start, end = _calendar(db, user_id)[1]
    return int(db.execute(
        select(func.count(ActivityEvent.id)).where(
            ActivityEvent.user_id == user_id,
            ActivityEvent.event_type == EVENT_TYPE,
            ActivityEvent.occurred_at >= start,
            ActivityEvent.occurred_at < end,
        )
    ).scalar_one())


def is_in_office(db: Session, user_id: int) -> bool:
    row = db.execute(
        select(OfficeVisit, Office)
        .join(Office, Office.id == OfficeVisit.office_id)
        .where(
            OfficeVisit.user_id == user_id,
            OfficeVisit.status == "open",
            OfficeVisit.check_out_at.is_(None),
        )
    ).first()
    if row is None:
        return False
    visit, office = row
    now = utcnow()
    return local_date(visit.check_in_at, office.timezone) == local_date(now, office.timezone)


def _period_start(prize: WheelPrizeSettings) -> datetime | None:
    if prize.limit_period == "year":
        return day_bounds(date(business_today().year, 1, 1))[0]
    return None


def prize_usage(db: Session, prize: WheelPrizeSettings, *, office_id: int | None = None) -> int:
    conds = [
        ActivityEvent.event_type == EVENT_TYPE,
        ActivityEvent.event_metadata["prize"]["id"].astext == prize.id,
    ]
    if office_id:
        conds.append(ActivityEvent.user_id.in_(select(User.id).where(User.office_id == office_id)))
    start = _period_start(prize)
    if start is not None:
        conds.append(ActivityEvent.occurred_at >= start)
    return int(db.execute(select(func.count(ActivityEvent.id)).where(*conds)).scalar_one())


def _available_prizes(db: Session, user_id: int, cfg: WheelSettings) -> list[WheelPrizeSettings]:
    owned = set(db.execute(select(UserInventory.shop_item_id).where(UserInventory.user_id == user_id)).scalars())
    office_id = db.get(User, user_id).office_id
    result = []
    for p in cfg.prizes:
        if not p.is_active:
            continue
        if p.quantity_limit is not None and prize_usage(db, p, office_id=office_id) >= p.quantity_limit:
            continue
        if p.type == "physical" and p.shop_item_id is not None:
            item = db.get(ShopItem, p.shop_item_id)
            if (not item or not item.is_active or not item.merch or item.merch["stock"] <= 0
                    or item.office_id not in (None, office_id)):
                continue
        if p.type == "shop_item":
            if p.shop_item_id is None:
                candidates = db.scalars(select(ShopItem.id).where(
                    ShopItem.is_active, ShopItem.merch.is_(None), ShopItem.office_id.is_(None),
                    ShopItem.id.not_in(owned), ShopItem.price > 0)).all()
                if candidates:
                    result.append(p.model_copy(update={"shop_item_id": _rng.choice(candidates)}))
                continue
            item = db.get(ShopItem, p.shop_item_id)
            if item is None or not item.is_active or item.merch or item.office_id not in (None, office_id) or p.shop_item_id in owned:
                continue
        result.append(p)
    return result


def state(db: Session, user_id: int) -> dict[str, Any]:
    cfg = settings_service.get(db).fortune_wheel
    spins = _spins_today(db, user_id)
    next_number = spins + 1
    limit_left = max(0, cfg.max_spins_per_day - spins)
    price = cfg.price_for(_price_index(db, user_id)) if limit_left else None
    balance = coin_service.get_or_create_wallet(db, user_id).balance
    in_office = is_in_office(db, user_id)
    office_ok = in_office or not cfg.require_office_presence
    _, resets_at = _calendar(db, user_id)[1]
    prizes = _available_prizes(db, user_id, cfg)
    return {
        "spins_today": spins,
        "next_spin_number": next_number if limit_left else None,
        "next_spin_price": price,
        "is_free": price == 0,
        "max_spins_per_day": cfg.max_spins_per_day,
        "spins_left_today": limit_left,
        "price_scale": cfg.prices,
        "requires_office_presence": cfg.require_office_presence,
        "in_office": in_office,
        "balance": balance,
        "can_spin": bool(prizes) and bool(limit_left) and office_ok and balance >= (price or 0),
        "reset_period": "daily",
        "price_resets_at": _calendar(db, user_id)[3],
        "resets_at": resets_at,
        "prizes": [p.model_dump(exclude={"shop_item_id"}) | {"shop_item_id": p.shop_item_id if p.id != "digital" else None}
                   for p in prizes],
    }


def _response(event: ActivityEvent, balance: int, replayed: bool) -> dict[str, Any]:
    m = event.event_metadata
    return {
        "spin_id": event.id,
        "request_id": m["request_id"],
        "spin_number": m["spin_number"],
        "price_paid": m["price_paid"],
        "prize": m["prize"],
        "delivery_status": m.get("delivery_status"),
        "balance": m.get("balance_after", balance),
        "spun_at": event.occurred_at,
        "replayed": replayed,
    }


def spin(db: Session, user_id: int, request_id: str) -> dict[str, Any]:
    lock_user(db, user_id)

    existing = db.execute(
        select(ActivityEvent).where(
            ActivityEvent.user_id == user_id,
            ActivityEvent.event_type == EVENT_TYPE,
            ActivityEvent.event_metadata["request_id"].astext == request_id,
        )
    ).scalar_one_or_none()
    if existing is not None:
        balance = coin_service.get_or_create_wallet(db, user_id).balance
        db.commit()
        return _response(existing, balance, True)

    cfg = settings_service.get(db).fortune_wheel
    if cfg.require_office_presence and not is_in_office(db, user_id):
        raise AppError(409, OFFICE_PRESENCE_REQUIRED,
                       "Колесо доступно только в офисе: отсканируйте входной QR-код")
    spins = _spins_today(db, user_id)
    if spins >= cfg.max_spins_per_day:
        raise AppError(409, SPIN_NOT_AVAILABLE, "Лимит вращений на сегодня исчерпан",
                       {"max_spins_per_day": cfg.max_spins_per_day})
    spin_number = spins + 1
    price = cfg.price_for(_price_index(db, user_id))

    # Serialize the wheel and lock physical SKUs in ID order against purchases.
    db.execute(select(func.pg_advisory_xact_lock(718202612)))
    sku_ids = {p.shop_item_id for p in cfg.prizes if p.type == "physical" and p.shop_item_id}
    if sku_ids:
        list(db.scalars(select(ShopItem).where(ShopItem.id.in_(sku_ids)).order_by(ShopItem.id)
                        .with_for_update().execution_options(populate_existing=True)))
    prizes = _available_prizes(db, user_id, cfg)
    if not prizes:
        raise AppError(409, SPIN_NOT_AVAILABLE, "Нет доступных призов")

    spend_tx = None
    if price > 0:
        spend_tx = coin_service.debit(
            db, user_id, price,
            reason=f"Колесо фортуны: вращение №{spin_number}",
            source_type=gc.SOURCE_WHEEL_SPIN,
            idempotency_key=f"wheel:{user_id}:{request_id}:spend",
        )

    prize = _rng.choices(prizes, weights=[p.weight for p in prizes], k=1)[0]
    prize_tx = None
    inventory_id = None
    delivery_status = None
    if prize.type == "coins":
        prize_tx = coin_service.credit(
            db, user_id, prize.value,
            reason=f"Колесо фортуны: приз «{prize.label}»",
            source_type=gc.SOURCE_WHEEL_PRIZE,
            idempotency_key=f"wheel:{user_id}:{request_id}:prize",
        ).transaction
    elif prize.type == "shop_item":
        inv = UserInventory(user_id=user_id, shop_item_id=prize.shop_item_id, is_equipped=False)
        db.add(inv)
        db.flush()
        inventory_id = inv.id
    elif prize.type == "physical":
        delivery_status = "pending"
        if prize.shop_item_id:
            item = db.get(ShopItem, prize.shop_item_id)
            item.merch = item.merch | {"stock": item.merch["stock"] - 1,
                                      "revision": item.merch["revision"] + 1}

    event = ActivityEvent(
        user_id=user_id,
        event_type=EVENT_TYPE,
        occurred_at=utcnow(),
        event_metadata={
            "request_id": request_id,
            "spin_number": spin_number,
            "local_date": _calendar(db, user_id)[0].isoformat(),
            "price_paid": price,
            "balance_after": coin_service.get_or_create_wallet(db, user_id).balance,
            "prize": {"id": prize.id, "type": prize.type, "value": prize.value, "label": prize.label,
                      "section": prize.section, "shop_item_id": prize.shop_item_id, "resets_price": prize.resets_price or prize.id in ("hoodie", "day_off", "parking")},
            "spend_transaction_id": spend_tx.id if spend_tx else None,
            "prize_transaction_id": prize_tx.id if prize_tx else None,
            "inventory_item_id": inventory_id,
            "delivery_status": delivery_status,
        },
    )
    db.add(event)
    db.flush()
    if spend_tx is not None:
        spend_tx.source_id = event.id
    if prize_tx is not None:
        prize_tx.source_id = event.id
    db.commit()
    db.refresh(event)
    balance = coin_service.get_or_create_wallet(db, user_id).balance
    return _response(event, balance, False)


def user_summary(db: Session, user_id: int, within=lambda column: ()) -> dict[str, Any]:
    events = db.execute(
        select(ActivityEvent).where(ActivityEvent.user_id == user_id, ActivityEvent.event_type == EVENT_TYPE,
                                    *within(ActivityEvent.occurred_at))
    ).scalars().all()
    prizes = [e.event_metadata.get("prize", {}) for e in events]
    return {
        "fortune_wheel_spins": len(events),
        "fortune_wheel_coins_spent": sum(int(e.event_metadata.get("price_paid", 0)) for e in events),
        "fortune_wheel_coins_won": sum(int(p.get("value", 0)) for p in prizes if p.get("type") == "coins"),
        "fortune_wheel_items_won": sum(1 for p in prizes if p.get("type") == "shop_item"),
        "fortune_wheel_physical_prizes": [
            {"spin_id": e.id, "label": e.event_metadata["prize"]["label"],
             "delivery_status": e.event_metadata.get("delivery_status"), "won_at": e.occurred_at}
            for e in events if e.event_metadata.get("prize", {}).get("type") == "physical"
        ],
    }


DELIVERY_STATUSES = ("pending", "delivered", "cancelled")


def set_delivery_status(db: Session, spin_id: int, status: str) -> tuple[ActivityEvent, str | None]:
    """Статус выдачи реального приза (администратор). Возвращает событие и прежний статус."""
    event = db.scalar(select(ActivityEvent).where(ActivityEvent.id == spin_id).with_for_update())
    if event is None or event.event_type != EVENT_TYPE:
        raise AppError(404, "SPIN_NOT_FOUND", "Вращение не найдено")
    meta = dict(event.event_metadata or {})
    if meta.get("prize", {}).get("type") != "physical":
        raise AppError(409, "NOT_A_PHYSICAL_PRIZE", "Статус выдачи есть только у реальных призов")
    previous = meta.get("delivery_status")
    if previous == status:
        return event, previous
    if previous != "pending" or status == "pending":
        raise AppError(409, "INVALID_DELIVERY_TRANSITION", "Статус выдачи уже окончательный")
    if status == "cancelled" and meta["prize"].get("shop_item_id"):
        item = db.scalar(select(ShopItem).where(ShopItem.id == meta["prize"]["shop_item_id"]).with_for_update())
        if item and item.merch:
            item.merch = item.merch | {"stock": item.merch["stock"] + 1,
                                      "revision": item.merch["revision"] + 1}
    meta["delivery_status"] = status
    meta["delivery_updated_at"] = utcnow().isoformat()
    event.event_metadata = meta
    return event, previous
