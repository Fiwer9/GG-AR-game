
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    first_name: str
    last_name: str
    patronymic: str | None
    department_id: int | None
    office_id: int | None
    role: str
    is_active: bool


class UserUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    patronymic: str | None = Field(default=None, max_length=100)


class DepartmentBrief(BaseModel):
    id: int
    name: str
    manager_id: int | None


class EquippedItem(BaseModel):
    inventory_item_id: int
    shop_item_id: int
    name: str
    slot: str | None
    image_url: str | None


class WalletBrief(BaseModel):
    balance: int


class ProfileResponse(BaseModel):
    id: int
    email: EmailStr
    first_name: str
    last_name: str
    patronymic: str | None
    full_name: str
    role: str
    is_active: bool
    office_id: int | None
    office_name: str | None
    department: DepartmentBrief | None
    ar_avatar: dict | None
    avatar_url: str | None
    equipped_items: list[EquippedItem]
    wallet: WalletBrief


class MilestoneRewardView(BaseModel):
    milestone_id: int
    name: str
    required_days: int
    reward_coins: int
    awarded_at: datetime


class StatisticsResponse(BaseModel):
    date_from: date
    date_to: date
    attendance_percent: float | None
    attended_days: int
    eligible_days: int
    coins_earned_total: int
    coins_spent_total: int
    tasks_completed: int
    items_purchased: int
    paid_purchases: int
    missed_weeks: int
    penalty_coins: int
    refunded_coins: int
    participation_days: int
    office_visits: int
    office_time_seconds: int
    game_time_seconds: int | None
    milestone_rewards: list[MilestoneRewardView]
    daily_game_coin_limit: int
    fortune_wheel_spins: int
    fortune_wheel_coins_spent: int
    fortune_wheel_coins_won: int
    fortune_wheel_items_won: int
    fortune_wheel_physical_prizes: list[dict]
