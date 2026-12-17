from datetime import datetime

from pydantic import BaseModel, Field


class WheelPrizeView(BaseModel):
    id: str
    type: str
    value: int
    label: str
    shop_item_id: int | None = None
    section: int | None = None
    weight: int | None = None


class WheelStateResponse(BaseModel):
    spins_today: int
    next_spin_number: int | None
    next_spin_price: int | None
    is_free: bool
    max_spins_per_day: int
    spins_left_today: int
    price_scale: list[int]
    requires_office_presence: bool
    in_office: bool
    balance: int
    can_spin: bool
    reset_period: str
    resets_at: datetime
    price_resets_at: datetime
    prizes: list[WheelPrizeView]


class SpinRequest(BaseModel):
    request_id: str | None = Field(default=None, min_length=1, max_length=100)


class SpinResponse(BaseModel):
    spin_id: int
    request_id: str
    spin_number: int
    price_paid: int
    prize: WheelPrizeView
    delivery_status: str | None = None
    balance: int
    spun_at: datetime
    replayed: bool
