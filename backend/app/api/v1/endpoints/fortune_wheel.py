from typing import Annotated

from fastapi import APIRouter, Body, Depends, Header

from app.core.dependencies import CurrentUser, DbSession, rate_limited
from app.core.errors import AppError
from app.schemas.fortune_wheel import SpinRequest, SpinResponse, WheelStateResponse
from app.services import fortune_wheel_service

router = APIRouter(prefix="/fortune-wheel", tags=["Fortune wheel"])


@router.get("/state", response_model=WheelStateResponse)
def wheel_state(user: CurrentUser, db: DbSession) -> dict:
    result = fortune_wheel_service.state(db, user.id)
    db.commit()
    return result


@router.post("/spins", response_model=SpinResponse, dependencies=[Depends(rate_limited("spin", 10))])
def spin(
    user: CurrentUser,
    db: DbSession,
    data: Annotated[SpinRequest | None, Body()] = None,
    idempotency_key: Annotated[str | None, Header(alias="Idempotency-Key", max_length=100)] = None,
) -> dict:
    request_id = (data.request_id if data else None) or idempotency_key
    if not request_id:
        raise AppError(400, "REQUEST_ID_REQUIRED", "Передайте request_id в теле или заголовок Idempotency-Key")
    return fortune_wheel_service.spin(db, user.id, request_id)
