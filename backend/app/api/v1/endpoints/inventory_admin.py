from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.api.v1.endpoints.shop import inventory_view
from app.core.dependencies import AdminUser, DbSession
from app.core.errors import AppError
from app.models import ShopItem, User, UserInventory
from app.schemas.shop import InventoryItemResponse
from app.services import audit_service, shop_service
from app.services.locks import lock_user

router = APIRouter(prefix="/admin/users/{user_id}/inventory", tags=["Admin: inventory"])


class Reason(BaseModel):
    reason: str = Field(min_length=1, max_length=500)


class Grant(Reason):
    shop_item_id: int


@router.get("")
def inventory(user_id: int, admin: AdminUser, db: DbSession) -> list[InventoryItemResponse]:
    if not db.get(User, user_id):
        raise AppError(404, "USER_NOT_FOUND", "Сотрудник не найден")
    return [inventory_view(inv, item) for inv, item in shop_service.inventory(db, user_id)]


@router.post("", status_code=201)
def grant(user_id: int, data: Grant, admin: AdminUser, db: DbSession) -> InventoryItemResponse:
    if not db.get(User, user_id):
        raise AppError(404, "USER_NOT_FOUND", "Сотрудник не найден")
    user = lock_user(db, user_id)
    item = db.get(ShopItem, data.shop_item_id)
    if not item or item.merch or not item.is_active or item.office_id not in (None, user.office_id):
        raise AppError(404, "ITEM_NOT_FOUND", "Цифровой предмет недоступен")
    if item.id in shop_service.owned_item_ids(db, user_id):
        raise AppError(409, "ALREADY_OWNED", "Предмет уже выдан")
    inv = UserInventory(user_id=user_id, shop_item_id=item.id)
    db.add(inv)
    db.flush()
    audit_service.log(db, admin.id, "inventory_granted", "inventory", inv.id,
                      {"user_id": user_id, "shop_item_id": item.id}, data.reason)
    result = inventory_view(inv, item)
    db.commit()
    return result


@router.delete("/{inventory_item_id}", status_code=204)
def revoke(user_id: int, inventory_item_id: int, data: Reason, admin: AdminUser, db: DbSession) -> None:
    if not db.get(User, user_id):
        raise AppError(404, "USER_NOT_FOUND", "Сотрудник не найден")
    lock_user(db, user_id)
    inv = db.get(UserInventory, inventory_item_id)
    if not inv or inv.user_id != user_id:
        raise AppError(404, "INVENTORY_ITEM_NOT_FOUND", "Предмет не найден")
    audit_service.log(db, admin.id, "inventory_revoked", "inventory", inv.id,
                      {"user_id": user_id, "shop_item_id": inv.shop_item_id}, data.reason)
    db.delete(inv)
    db.commit()
