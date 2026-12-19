from typing import Literal

from fastapi import APIRouter

from app.core.dependencies import CurrentUser, DbSession
from app.schemas.user import ProfileResponse, StatisticsResponse, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/me", tags=["Profile"])


@router.get("", response_model=ProfileResponse)
def get_me(user: CurrentUser, db: DbSession) -> dict:
    return user_service.profile(db, user)


@router.patch("", response_model=ProfileResponse)
def update_me(data: UserUpdate, user: CurrentUser, db: DbSession) -> dict:
    user_service.update_profile(db, user, data)
    return user_service.profile(db, user)


@router.get("/statistics", response_model=StatisticsResponse)
def get_statistics(user: CurrentUser, db: DbSession, period: Literal["week", "month", "all"] = "all") -> dict:
    return user_service.statistics(db, user, period)

