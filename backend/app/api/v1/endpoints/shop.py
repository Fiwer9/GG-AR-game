from fastapi.encoders import jsonable_encoder
from app.models.shop_purchase import PurchaseReceipt
from app.core.errors import AppError
from app.services import merch_service
from app.services.locks import lock_user
from typing import Annotated

from fastapi import APIRouter, Header, Query, Response, status

from app.core.dependencies import CurrentUser, DbSession
from app.models import ShopItem, UserInventory
from app.schemas.shop import (
    InventoryItemResponse,
    InventoryPatchRequest,
    PurchaseRequest,
    PurchaseResponse,
    ShopItemResponse,
)
from app.services import shop_service

router = APIRouter(tags=["Shop"])


def inventory_view(inv: UserInventory, item: ShopItem) -> dict:
    return {
        "id": inv.id,
        "shop_item_id": item.id,
        "name": item.name,
        "description": item.description,
        "category": item.category,
        "image_url": item.image_url,
        "acquired_at": inv.acquired_at,
        "is_equipped": inv.is_equipped,
    }


@router.get("/shop/items", response_model=list[ShopItemResponse])
def list_items(
    user: CurrentUser,
    db: DbSession,
    category: Annotated[str | None, Query(max_length=100)] = None,
) -> list[dict]:
    items = shop_service.list_items(db, user.id, category)
    db.commit()
    return items


@router.post("/shop/purchases", response_model=PurchaseResponse, status_code=status.HTTP_201_CREATED)
def purchase(
    data: PurchaseRequest,
    user: CurrentUser,
    db: DbSession,
    response: Response,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=100)] = None,
) -> dict:
    user = lock_user(db, user.id)
    receipt = db.get(PurchaseReceipt, (user.id, idempotency_key)) if idempotency_key else None
    if receipt:
        if receipt.response["shop_item_id"] != data.shop_item_id:
            raise AppError(409, "IDEMPOTENCY_KEY_CONFLICT", "Ключ уже использован для другого товара")
        response.status_code = 200
        return receipt.response | {"replayed": True}
    item = db.get(ShopItem, data.shop_item_id)
    if item and item.merch:
        result = merch_service.buy(db, user, item, idempotency_key)
    else:
        result = digital_purchase(data, user, db, response, idempotency_key)
    if idempotency_key:
        db.add(PurchaseReceipt(user_id=user.id, key=idempotency_key, response=jsonable_encoder(result)))
    db.commit()
    return result


def digital_purchase(data, user, db, response, idempotency_key):
    r = shop_service.purchase(db, user.id, data.shop_item_id, idempotency_key)
    if r.replayed:
        response.status_code = status.HTTP_200_OK
    return {
        "purchase_id": r.purchase.id if r.purchase else None,
        "shop_item_id": r.item.id,
        "price_paid": r.purchase.price_paid if r.purchase else 0,
        "balance": r.balance,
        "inventory_item": inventory_view(r.inventory, r.item),
        "replayed": r.replayed,
    }


@router.get("/me/inventory", response_model=list[InventoryItemResponse])
def my_inventory(user: CurrentUser, db: DbSession) -> list[dict]:
    return [inventory_view(inv, item) for inv, item in shop_service.inventory(db, user.id)]


@router.patch("/me/inventory/{inventory_item_id}", response_model=InventoryItemResponse)
def patch_inventory(inventory_item_id: int, data: InventoryPatchRequest, user: CurrentUser, db: DbSession) -> dict:
    inv, item = shop_service.set_equipped(db, user.id, inventory_item_id, data.is_equipped)
    return inventory_view(inv, item)
