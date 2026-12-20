from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.dependencies import AdminUser, CurrentUser, DbSession
from app.core.errors import AppError
from app.models import ShopItem, ShopPurchase
from app.schemas.shop import ShopItemResponse
from app.services import audit_service, merch_service, report_service, settings_service
from app.utils.time import utcnow
from app.services.locks import lock_user

router = APIRouter(tags=["Merchandise"])


class CatalogUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field("Мерч", min_length=1, max_length=200)
    description: str | None = None
    image_url: str | None = None
    price: int = Field(0, ge=0, le=1_000_000)
    condition: str = Field("", max_length=500)
    metric: Literal["tasks_completed", "participation_days"] = "tasks_completed"
    required: int = Field(0, ge=0)
    stock: int = Field(0, ge=0, le=1_000_000)
    revision: int | None = Field(None, ge=0)
    is_active: bool = True


class CatalogCreate(CatalogUpdate):
    name: str = Field(min_length=1, max_length=200)
    office_id: int | None = None


class CatalogCard(ShopItemResponse):
    office_id: int | None
    condition: str
    metric: str
    required: int
    stock: int
    revision: int
    progress: int | None = None
    is_owned: bool = False
    can_purchase: bool = False


class Delivery(BaseModel):
    id: int
    user_id: int
    shop_item_id: int
    name: str
    created_at: datetime
    delivery_status: str


class DeliveryUpdate(BaseModel):
    delivery_status: Literal["pending", "delivered", "cancelled"]
    reason: str = Field(min_length=1, max_length=500)


def catalog(db, office_id, admin=False):
    query = select(ShopItem).where(ShopItem.merch.is_not(None), ShopItem.deleted_at.is_(None))
    if not admin or office_id:
        query = query.where(ShopItem.office_id == office_id) if admin else query.where(
            ShopItem.office_id.is_(None) | (ShopItem.office_id == office_id))
    if not admin:
        query = query.where(ShopItem.is_active)
    return db.scalars(query.order_by(ShopItem.id))


@router.get("/shop/achievements")
def achievements(user: CurrentUser, db: DbSession) -> list[CatalogCard]:
    cards = [merch_service.card(db, item, user) for item in catalog(db, user.office_id)]
    db.commit()
    return cards


@router.get("/admin/achievements")
def admin_catalog(admin: AdminUser, db: DbSession) -> list[CatalogCard]:
    return [merch_service.card(db, item) for item in catalog(db, None, True)]


@router.post("/admin/achievements", status_code=201)
def create_achievement(data: CatalogCreate, admin: AdminUser, db: DbSession) -> CatalogCard:
    from app.models import Office
    office_id = data.office_id
    if office_id is not None and not db.get(Office, office_id):
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    item = ShopItem(category="Мерч", office_id=office_id, name=data.name, description=data.description,
                    image_url=data.image_url, price=data.price, is_active=data.is_active,
                    merch=data.model_dump(include={"metric", "condition", "required", "stock"}) | {"revision": 0})
    db.add(item)
    db.flush()
    audit_service.log(db, admin.id, "merch_created", "shop_item", item.id)
    db.commit()
    return merch_service.card(db, item)


@router.patch("/admin/achievements/{item_id}")
def update_achievement(item_id: int, data: CatalogUpdate, admin: AdminUser, db: DbSession) -> CatalogCard:
    item = db.scalar(select(ShopItem).where(ShopItem.id == item_id).with_for_update())
    if not item or not item.merch or item.deleted_at is not None:
        raise AppError(404, "ITEM_NOT_FOUND", "Товар не найден")
    fields = data.model_dump(exclude_unset=True, exclude={"revision"})
    if "stock" in fields and data.revision != item.merch["revision"]:
        raise AppError(409, "STALE_STOCK", "Остаток изменился. Обновите карточку товара")
    changes = fields.copy()
    for field in ("name", "description", "image_url", "price", "is_active"):
        if field in fields:
            setattr(item, field, fields.pop(field))
    item.merch = item.merch | fields | {"revision": item.merch["revision"] + 1}
    audit_service.log(db, admin.id, "merch_updated", "shop_item", item.id, changes)
    db.commit()
    return merch_service.card(db, item)


@router.delete("/admin/achievements/{item_id}", status_code=204)
def delete_achievement(item_id: int, admin: AdminUser, db: DbSession) -> None:
    """Скрыть мерч из каталога с сохранением оплаченных заказов."""
    settings_service.lock_settings(db)
    item = db.scalar(select(ShopItem).where(ShopItem.id == item_id).with_for_update())
    if not item or not item.merch or item.deleted_at is not None:
        raise AppError(404, "ITEM_NOT_FOUND", "Товар не найден")
    prizes = [prize.label for prize in settings_service.get(db).fortune_wheel.prizes
              if prize.is_active and prize.shop_item_id == item.id]
    if prizes:
        raise AppError(409, "MERCH_USED_AS_PRIZE",
                       f"Товар используется в призе «{prizes[0]}». Сначала замените или отключите этот приз.",
                       {"prizes": prizes})
    item.deleted_at = utcnow()
    item.is_active = False
    audit_service.log(db, admin.id, "merch_deleted", "shop_item", item.id, {"name": item.name})
    db.commit()


def delivery_view(purchase, item):
    return {"id": purchase.id, "user_id": purchase.user_id, "shop_item_id": item.id,
            "name": item.name, "created_at": purchase.purchased_at, "delivery_status": purchase.delivery_status}


@router.get("/admin/deliveries")
def deliveries(date_from: date, date_to: date, admin: AdminUser, db: DbSession,
               delivery_status: Literal["pending", "delivered", "cancelled"] | None = None) -> list[Delivery]:
    start, end = report_service.period_bounds(date_from, date_to)
    query = select(ShopPurchase, ShopItem).join(ShopItem).where(
        ShopPurchase.delivery_status.is_not(None), ShopPurchase.purchased_at >= start,
        ShopPurchase.purchased_at < end)
    if delivery_status:
        query = query.where(ShopPurchase.delivery_status == delivery_status)
    return [delivery_view(p, i) for p, i in db.execute(query.order_by(ShopPurchase.id.desc()))]


@router.patch("/admin/deliveries/{delivery_id}")
def change_delivery(delivery_id: int, data: DeliveryUpdate, admin: AdminUser, db: DbSession) -> Delivery:
    row = db.get(ShopPurchase, delivery_id)
    item = db.get(ShopItem, row.shop_item_id) if row else None
    if not row or not row.delivery_status:
        raise AppError(404, "DELIVERY_NOT_FOUND", "Выдача не найдена")
    lock_user(db, row.user_id)
    db.refresh(row, with_for_update=True)
    if merch_service.change_delivery(db, row, data.delivery_status):
        audit_service.log(db, admin.id, "merch_delivery", "shop_purchase", row.id,
                          {"delivery_status": data.delivery_status}, data.reason)
    db.commit()
    return delivery_view(row, item)
