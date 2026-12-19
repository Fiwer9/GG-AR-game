from datetime import datetime

from pydantic import BaseModel


class ShopItemResponse(BaseModel):
    id: int
    name: str
    description: str | None
    category: str | None
    price: int
    image_url: str | None
    is_active: bool
    is_owned: bool
    can_purchase: bool


class PurchaseRequest(BaseModel):
    shop_item_id: int


class InventoryItemResponse(BaseModel):
    id: int
    shop_item_id: int
    name: str
    description: str | None
    category: str | None
    image_url: str | None
    acquired_at: datetime
    is_equipped: bool


class PurchaseResponse(BaseModel):
    purchase_id: int | None
    shop_item_id: int
    price_paid: int
    balance: int
    inventory_item: InventoryItemResponse | None
    delivery_status: str | None = None
    replayed: bool


class InventoryPatchRequest(BaseModel):
    is_equipped: bool
