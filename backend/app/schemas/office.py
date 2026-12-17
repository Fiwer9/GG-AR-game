from datetime import datetime

from pydantic import BaseModel, Field


class CheckInRequest(BaseModel):
    qr_code: str = Field(min_length=1, max_length=255)


class CheckOutRequest(BaseModel):
    qr_code: str | None = Field(default=None, min_length=1, max_length=255)


class OfficeBrief(BaseModel):
    id: int
    name: str
    address: str | None = None
    timezone: str


class OfficeVisitResponse(BaseModel):
    id: int
    office: OfficeBrief
    check_in_at: datetime
    check_out_at: datetime | None
    status: str
    detection_method: str
    duration_seconds: int | None


class MilestoneRewardResponse(BaseModel):
    milestone_id: int
    name: str
    required_days: int
    reward_coins: int


class CheckInResponse(BaseModel):
    visit: OfficeVisitResponse
    is_new_participation_day: bool
    participation_days: int
    auto_closed_visit_ids: list[int]
    milestone_rewards: list[MilestoneRewardResponse]


class OfficeQrResponse(BaseModel):
    office_id: int
    office_name: str
    is_active: bool
    entry_qr_code: str
