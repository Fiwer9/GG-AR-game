from fastapi import APIRouter
from sqlalchemy import select

from app.core.dependencies import CurrentUser, DbSession
from app.core.errors import AppError
from app.models import EmployeeWorkday
from app.schemas.attendance import AttendanceCheckRequest, AttendanceCheckResponse
from app.services.hierarchy_service import can_view_user
from app.services.report_service import EXCUSED_STATUSES

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.post("/check", response_model=AttendanceCheckResponse)
def check_user_attendance(request: AttendanceCheckRequest, user: CurrentUser, db: DbSession):
    if not can_view_user(db, user, request.user_id):
        raise AppError(403, "FORBIDDEN", "Нет доступа")
    row = db.scalar(select(EmployeeWorkday).filter_by(user_id=request.user_id, work_date=request.date))
    status = row.attendance_status if row else "unknown"
    excused = status in EXCUSED_STATUSES
    return {"user_id": request.user_id, "date": request.date,
            "is_excused": None if status == "unknown" else excused,
            "reason": ("other" if status == "remote" else status) if excused else None,
            "status": "unknown" if status == "unknown" else ("excused" if excused else "available")}
