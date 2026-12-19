"""Магазин цифровых предметов и инвентарь.

- Покупка однократна (уникальность user_id + shop_item_id в user_inventory).
- Списание, ShopPurchase и UserInventory создаются в одной транзакции.
- Idempotency-Key (необязательный заголовок): повтор запроса возвращает ту же покупку.
- Бесплатные предметы (price = 0): в схеме ShopPurchase требует transaction_id,
  а CoinTransaction не допускает amount = 0, поэтому бесплатный предмет
  добавляется в инвентарь без записи о покупке (purchase_id = NULL).
- Экипировка: слот = ShopItem.category; в слоте активен один предмет.
"""
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core import game_config as gc
from app.core.errors import ITEM_ALREADY_OWNED, AppError
from app.models import User, CoinTransaction, ShopItem, ShopPurchase, UserInventory
from app.services import coin_service
from app.services.locks import lock_user


@dataclass
class PurchaseResult:
    item: ShopItem
    inventory: UserInventory
    purchase: ShopPurchase | None
    balance: int
    replayed: bool


def owned_item_ids(db: Session, user_id: int) -> set[int]:
    return set(db.execute(select(UserInventory.shop_item_id).where(UserInventory.user_id == user_id)).scalars())


def list_items(db: Session, user_id: int, category: str | None) -> list[dict]:
    stmt = select(ShopItem).where(ShopItem.is_active.is_(True), ShopItem.merch.is_(None))
    if category:
        stmt = stmt.where(ShopItem.category == category)
    items = db.execute(stmt.order_by(ShopItem.price, ShopItem.id)).scalars().all()
    owned = owned_item_ids(db, user_id)
    balance = coin_service.get_or_create_wallet(db, user_id).balance
    return [
        {
            "id": i.id,
            "name": i.name,
            "description": i.description,
            "category": i.category,
            "price": i.price,
            "image_url": i.image_url,
            "is_active": i.is_active,
            "is_owned": i.id in owned,
            "can_purchase": i.id not in owned and balance >= i.price,
        }
        for i in items
    ]


def _replay(db: Session, user_id: int, tx: CoinTransaction) -> PurchaseResult:
    purchase = db.execute(select(ShopPurchase).where(ShopPurchase.transaction_id == tx.id)).scalar_one()
    if purchase.user_id != user_id:
        raise AppError(409, "IDEMPOTENCY_KEY_CONFLICT", "Idempotency-Key уже использован")
    inv = db.scalar(select(UserInventory).where(UserInventory.purchase_id == purchase.id))
    if inv is None:
        raise AppError(409, "INVENTORY_REVOKED", "Предмет ранее куплен и отозван")
    item = db.get(ShopItem, purchase.shop_item_id)
    balance = coin_service.get_or_create_wallet(db, user_id).balance
    return PurchaseResult(item, inv, purchase, balance, True)


def purchase(db: Session, user_id: int, shop_item_id: int, idempotency_key: str | None) -> PurchaseResult:
    lock_user(db, user_id)
    tx_key = f"shop:{user_id}:{idempotency_key}" if idempotency_key else None
    if tx_key:
        existing = coin_service.find_by_key(db, tx_key)
        if existing is not None:
            result = _replay(db, user_id, existing)
            if result.item.id != shop_item_id:
                raise AppError(409, "IDEMPOTENCY_KEY_CONFLICT", "Idempotency-Key уже использован для другого товара")
            return result

    item = db.get(ShopItem, shop_item_id)
    if item is None or not item.is_active or item.office_id not in (None, db.get(User, user_id).office_id):
        raise AppError(404, "ITEM_NOT_FOUND", "Товар не найден или недоступен")
    if shop_item_id in owned_item_ids(db, user_id):
        raise AppError(409, ITEM_ALREADY_OWNED, "Предмет уже есть в инвентаре")

    purchase_row = None
    if item.price > 0:
        tx = coin_service.debit(
            db,
            user_id,
            item.price,
            reason=f"Покупка «{item.name}»",
            source_type=gc.SOURCE_SHOP,
            source_id=item.id,
            idempotency_key=tx_key,
        )
        purchase_row = ShopPurchase(user_id=user_id, shop_item_id=item.id, price_paid=item.price, transaction_id=tx.id)
        db.add(purchase_row)
        db.flush()

    inv = UserInventory(
        user_id=user_id,
        shop_item_id=item.id,
        purchase_id=purchase_row.id if purchase_row else None,
        is_equipped=False,
    )
    db.add(inv)
    db.flush()
    db.refresh(inv)
    balance = coin_service.get_or_create_wallet(db, user_id).balance
    return PurchaseResult(item, inv, purchase_row, balance, False)


def inventory(db: Session, user_id: int) -> list[tuple[UserInventory, ShopItem]]:
    rows = db.execute(
        select(UserInventory, ShopItem)
        .join(ShopItem, ShopItem.id == UserInventory.shop_item_id)
        .where(UserInventory.user_id == user_id)
        .order_by(UserInventory.acquired_at.desc(), UserInventory.id.desc())
    ).all()
    return [(inv, item) for inv, item in rows]


def equipped(db: Session, user_id: int) -> list[tuple[UserInventory, ShopItem]]:
    return [(inv, item) for inv, item in inventory(db, user_id) if inv.is_equipped]


def set_equipped(db: Session, user_id: int, inventory_item_id: int, is_equipped: bool) -> tuple[UserInventory, ShopItem]:
    lock_user(db, user_id)
    inv = db.get(UserInventory, inventory_item_id)
    if inv is None or inv.user_id != user_id:
        raise AppError(404, "INVENTORY_ITEM_NOT_FOUND", "Предмет отсутствует в инвентаре")
    item = db.get(ShopItem, inv.shop_item_id)
    if is_equipped:
        if item.category not in gc.PERSONALIZATION_SLOTS:
            raise AppError(409, "ITEM_NOT_EQUIPPABLE", "Предмет нельзя экипировать: не задан слот персонализации",
                           {"allowed_slots": gc.PERSONALIZATION_SLOTS})
        same_slot_items = select(ShopItem.id).where(ShopItem.category == item.category)
        db.execute(
            update(UserInventory)
            .where(
                UserInventory.user_id == user_id,
                UserInventory.id != inv.id,
                UserInventory.shop_item_id.in_(same_slot_items),
                UserInventory.is_equipped.is_(True),
            )
            .values(is_equipped=False)
        )
    inv.is_equipped = is_equipped
    db.commit()
    db.refresh(inv)
    return inv, item
