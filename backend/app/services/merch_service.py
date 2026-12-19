from sqlalchemy import func, select

from app.core.errors import AppError
from app.models import ShopItem, ShopPurchase, TaskAssignment, TaskCompletion
from app.services import attendance_service, coin_service
from app.services.locks import lock_user


def card(db, item, user=None):
    data = {field: getattr(item, field) for field in (
        "id", "name", "category", "description", "image_url", "price", "is_active", "office_id")}
    data.update(item.merch)
    if user is not None:
        if data["metric"] == "participation_days":
            progress = attendance_service.participation_days(db, user.id)
        else:
            progress = db.scalar(select(func.count(TaskCompletion.id)).join(TaskAssignment).where(
                TaskAssignment.user_id == user.id, TaskCompletion.status == "completed"))
        owned = db.scalar(select(ShopPurchase.id).where(
            ShopPurchase.user_id == user.id, ShopPurchase.shop_item_id == item.id,
            ShopPurchase.delivery_status.in_(("pending", "delivered"))).limit(1)) is not None
        balance = coin_service.get_or_create_wallet(db, user.id).balance
        data.update(progress=progress, is_owned=owned, can_purchase=(
            item.is_active and progress >= data["required"] and data["stock"] > 0
            and not owned and balance >= item.price))
    return data


def buy(db, user, item, key):
    if not key or not key.strip():
        raise AppError(422, "IDEMPOTENCY_KEY_REQUIRED", "Передайте Idempotency-Key")
    item = db.scalar(select(ShopItem).where(ShopItem.id == item.id).with_for_update()
                     .execution_options(populate_existing=True))
    if not item.is_active or item.office_id not in (None, user.office_id):
        raise AppError(404, "ITEM_NOT_FOUND", "Товар недоступен")
    view = card(db, item, user)
    for blocked, code, message in (
        (view["is_owned"], "ALREADY_OWNED", "Товар уже заказан"),
        (view["progress"] < view["required"], "LOCKED", "Условие получения не выполнено"),
        (view["stock"] < 1, "OUT_OF_STOCK", "Товар закончился"),
    ):
        if blocked:
            raise AppError(409, code, message)
    tx = coin_service.debit(db, user.id, item.price, reason=f"Покупка «{item.name}»",
                            source_type="shop_item", source_id=item.id,
                            idempotency_key=f"shop:{user.id}:{key}") if item.price else None
    item.merch = item.merch | {"stock": view["stock"] - 1, "revision": view["revision"] + 1}
    purchase = ShopPurchase(user_id=user.id, shop_item_id=item.id, price_paid=item.price,
                            transaction_id=tx.id if tx else None, delivery_status="pending")
    db.add(purchase)
    db.flush()
    return {"purchase_id": purchase.id, "shop_item_id": item.id, "price_paid": purchase.price_paid,
            "balance": coin_service.get_or_create_wallet(db, user.id).balance,
            "inventory_item": None, "delivery_status": "pending", "replayed": False}


def change_delivery(db, purchase, status):
    if purchase.delivery_status == status:
        return False
    if purchase.delivery_status != "pending" or status == "pending":
        raise AppError(409, "INVALID_DELIVERY_TRANSITION", "Статус выдачи уже окончательный")
    if status == "cancelled":
        item = db.scalar(select(ShopItem).where(ShopItem.id == purchase.shop_item_id).with_for_update())
        item.merch = item.merch | {"stock": item.merch["stock"] + 1, "revision": item.merch["revision"] + 1}
        if purchase.price_paid:
            coin_service.credit(db, purchase.user_id, purchase.price_paid, reason="Возврат за отмену заказа",
                                source_type="merch_refund", source_id=purchase.id,
                                idempotency_key=f"merch_refund:{purchase.id}")
    purchase.delivery_status = status
    return True
