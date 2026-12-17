from datetime import date
from enum import Enum

from pydantic import BaseModel, ConfigDict, Field


class AbsenceReason(str, Enum):
    VACATION = "vacation"
    SICK_LEAVE = "sick_leave"
    BUSINESS_TRIP = "business_trip"
    PERSONAL_LEAVE = "personal_leave"
    OTHER = "other"


class AttendanceStatus(str, Enum):
    AVAILABLE = "available"
    EXCUSED = "excused"
    UNKNOWN = "unknown"


class AttendanceCheckRequest(BaseModel):
    user_id: int = Field(gt=0)
    date: date


class AttendanceCheckResponse(BaseModel):
    model_config = ConfigDict(use_enum_values=True)

    user_id: int
    date: date
    is_excused: bool | None
    reason: AbsenceReason | None
    status: AttendanceStatus
