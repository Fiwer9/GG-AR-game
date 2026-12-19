"""Схемы запросов административного API (ответы — словари с описанием в OpenAPI)."""
from datetime import date, datetime, time
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

Role = Literal["employee", "manager", "admin"]
TaskType = Literal["question", "blitz", "route", "other"]


# --- users
class AdminUserCreate(BaseModel):
    email: EmailStr
    password: str | None = Field(None, min_length=8, max_length=128)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    patronymic: str | None = Field(default=None, max_length=100)
    role: Role = "employee"
    department_id: int | None = None
    office_id: int | None = None
    is_active: bool = True


class AdminUserUpdate(BaseModel):
    email: EmailStr | None = None
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    patronymic: str | None = Field(default=None, max_length=100)
    role: Role | None = None
    department_id: int | None = None
    office_id: int | None = None
    is_active: bool | None = None
    reason: str | None = Field(default=None, max_length=500)


class PasswordReset(BaseModel):
    password: str = Field(min_length=8, max_length=128)


# --- departments / offices
class DepartmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    description: str | None = None
    manager_id: int | None = None


class DepartmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = None
    manager_id: int | None = None


class OfficeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    address: str | None = Field(default=None, max_length=255)
    timezone: str = Field(default="Europe/Moscow", max_length=64)
    is_active: bool = True


class OfficeUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    address: str | None = Field(default=None, max_length=255)
    timezone: str | None = Field(default=None, max_length=64)
    is_active: bool | None = None


# --- game points / tasks
class GamePointCreate(BaseModel):
    office_id: int
    name: str = Field(min_length=1, max_length=150)
    zone_name: str | None = Field(default=None, max_length=150, description="Помещение/зона: столовая, ресепшн…")
    floor: str | None = Field(default=None, max_length=30)
    is_active: bool = True


class GamePointUpdate(BaseModel):
    office_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=150)
    zone_name: str | None = Field(default=None, max_length=150)
    floor: str | None = Field(default=None, max_length=30)
    is_active: bool | None = None
    regenerate_qr: bool = False


class OptionIn(BaseModel):
    text: str = Field(min_length=1)
    is_correct: bool = False


class QuestionIn(BaseModel):
    text: str = Field(min_length=1)
    question_type: str = "single_choice"
    options: list[OptionIn] = Field(min_length=2, max_length=10)


class RepeatRuleIn(BaseModel):
    cooldown_days: float = Field(ge=0, le=3650)
    max_completions_per_day: int | None = Field(default=None, gt=0)


class RouteStage(BaseModel):
    hint: str = Field(min_length=1, max_length=300)
    instruction: str = Field(min_length=1, max_length=500)


class Presentation(BaseModel):
    theme: str = Field(min_length=1, max_length=100)
    object_id: Literal["coin", "marker", "card"] = "card"
    effect: Literal["sparkles", "confetti", "none"] = "none"
    show_avatar: bool = True
    stages: list[RouteStage] = Field(default_factory=list, max_length=3)


class ContentFields(BaseModel):
    lifecycle: Literal["draft", "published", "disabled", "archived"] | None = None
    presentation: Presentation | None = None


class TaskCreate(ContentFields):
    title: str = Field(min_length=1, max_length=200)
    description: str | None = None
    task_type: TaskType
    reward_coins: int = Field(default=0, ge=0, le=1000,
                              description="0 — награда из общих настроек; >0 — индивидуальная награда")
    is_active: bool = True
    questions: list[QuestionIn] = Field(default_factory=list, max_length=20)
    repeat_rule: RepeatRuleIn | None = None


class TaskUpdate(ContentFields):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    task_type: TaskType | None = None
    reward_coins: int | None = Field(default=None, ge=0, le=1000)
    is_active: bool | None = None
    questions: list[QuestionIn] | None = Field(default=None, max_length=20)
    repeat_rule: RepeatRuleIn | None = None


class TaskLinkRequest(BaseModel):
    game_point_ids: list[int] | None = None
    office_id: int | None = None
    zone_name: str | None = None


class RoutePointsRequest(BaseModel):
    game_point_ids: list[int] = Field(min_length=2, max_length=50)


# --- shop / milestones
class ShopItemCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, max_length=100)
    price: int = Field(ge=0)
    image_url: str | None = None
    is_active: bool = True


class ShopItemUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    category: str | None = Field(default=None, max_length=100)
    price: int | None = Field(default=None, ge=0)
    image_url: str | None = None
    is_active: bool | None = None


class MilestoneCreate(BaseModel):
    name: str | None = Field(default=None, max_length=150)
    required_days: int = Field(gt=0)
    reward_coins: int = Field(ge=0)
    is_active: bool = True


class MilestoneUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=150)
    required_days: int | None = Field(default=None, gt=0)
    reward_coins: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


# --- wallet
class CoinAdjustment(BaseModel):
    amount: int = Field(description="Положительное — начисление, отрицательное — списание")
    reason: str = Field(min_length=3, max_length=255)


# --- visits / workdays
class VisitCorrection(BaseModel):
    check_in_at: datetime | None = None
    check_out_at: datetime | None = None
    office_id: int | None = None
    reason: str = Field(min_length=3, max_length=500)


class VisitCreate(BaseModel):
    user_id: int
    office_id: int
    check_in_at: datetime
    check_out_at: datetime
    reason: str = Field(min_length=3, max_length=500)


AttendanceStatus = Literal["unknown", "present", "absent", "remote", "vacation", "sick_leave"]


class WorkdayIn(BaseModel):
    work_date: date
    is_workday: bool = True
    planned_start: time | None = None
    planned_end: time | None = None
    attendance_status: AttendanceStatus = "unknown"
    absence_reason: str | None = None


class WorkdaysUpsert(BaseModel):
    items: list[WorkdayIn] = Field(min_length=1, max_length=400)
    reason: str | None = Field(default=None, max_length=500)


class WorkdayRange(BaseModel):
    date_from: date
    date_to: date
    attendance_status: AttendanceStatus
    absence_reason: str = Field(min_length=3)
    is_workday: bool = True


# --- wheel / settings
class DeliveryStatusUpdate(BaseModel):
    delivery_status: Literal["pending", "delivered", "cancelled"]
    reason: str | None = Field(default=None, max_length=500)


class SettingsPatch(BaseModel):
    """Частичное обновление настроек; вложенные объекты сливаются, списки заменяются целиком."""
    model_config = {"extra": "forbid"}

    self_registration_enabled: bool | None = None
    daily_game_coin_limit: int | None = Field(default=None, ge=0)
    rewards: dict | None = None
    cooldown_days: dict | None = None
    fortune_wheel: dict | None = None
    reason: str | None = Field(default=None, max_length=500)


class NamedReference(BaseModel):
    id: int
    name: str


class AdminUserView(BaseModel):
    id: int
    email: EmailStr
    first_name: str
    last_name: str
    patronymic: str | None
    role: Role
    is_active: bool
    department: NamedReference | None
    office: NamedReference | None
    managed_department_ids: list[int]
    balance: int
    created_at: datetime


class TaskOptionView(BaseModel):
    id: int
    text: str
    is_correct: bool
    position: int


class AdminQuestionView(BaseModel):
    id: int
    text: str
    question_type: str
    position: int
    options: list[TaskOptionView]


class LinkedPointView(NamedReference):
    office_id: int
    zone_name: str | None
    link_active: bool
    route_step: int | None


class RepeatRuleView(BaseModel):
    cooldown_days: float
    max_completions_per_day: int | None


class AdminTaskView(BaseModel):
    id: int
    title: str
    description: str | None
    task_type: TaskType
    lifecycle: str
    presentation: Presentation | None
    reward_coins: int
    is_active: bool
    created_at: datetime
    repeat_rule: RepeatRuleView | None
    questions: list[AdminQuestionView]
    game_points: list[LinkedPointView]
    assignments_count: int
