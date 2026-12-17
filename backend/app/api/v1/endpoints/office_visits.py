from typing import Annotated

from fastapi import APIRouter, Body, Depends, status


from app.core.dependencies import CurrentUser, DbSession, Limit, Offset, rate_limited
from app.models import Office, OfficeVisit
from app.schemas.common import Page
from app.schemas.office import CheckInRequest, CheckInResponse, CheckOutRequest, OfficeVisitResponse
from app.services import attendance_service

router = APIRouter(tags=["Office visits"])


def legacy():
    from app.core.config import settings
    from app.core.errors import AppError
    if not settings.legacy_visit_api:
        raise AppError(410, "DYNAMIC_QR_REQUIRED", "Используйте /visits/scan")



def visit_view(visit: OfficeVisit, office: Office) -> dict:
    duration = None
    if visit.check_out_at is not None:
        duration = int((visit.check_out_at - visit.check_in_at).total_seconds())
    return {
        "id": visit.id,
        "office": {"id": office.id, "name": office.name, "address": office.address, "timezone": office.timezone},
        "check_in_at": visit.check_in_at,
        "check_out_at": visit.check_out_at,
        "status": visit.status,
        "detection_method": visit.detection_method,
        "duration_seconds": duration,
    }


@router.post(
    "/office-visits/check-in",
    response_model=CheckInResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limited("qr_scan", 30))],
)
def check_in(data: CheckInRequest, user: CurrentUser, db: DbSession) -> dict:
    legacy()
    r = attendance_service.check_in(db, user.id, data.qr_code)
    return {
        "visit": visit_view(r.visit, r.office),
        "is_new_participation_day": r.is_new_participation_day,
        "participation_days": r.participation_days,
        "auto_closed_visit_ids": r.closed_visit_ids,
        "milestone_rewards": [m.__dict__ for m in r.milestone_rewards],
    }


@router.post("/office-visits/check-out", response_model=OfficeVisitResponse)
def check_out(
    user: CurrentUser,
    db: DbSession,
    data: Annotated[CheckOutRequest | None, Body()] = None,
) -> dict:
    legacy()
    visit = attendance_service.check_out(db, user.id, data.qr_code if data else None)
    return visit_view(visit, db.get(Office, visit.office_id))


@router.get("/me/office-visits", response_model=Page[OfficeVisitResponse])
def list_my_visits(user: CurrentUser, db: DbSession, limit: Limit = 20, offset: Offset = 0) -> dict:
    rows, total = attendance_service.list_visits(db, user.id, limit, offset)
    return {"items": [visit_view(v, o) for v, o in rows], "total": total, "limit": limit, "offset": offset}
