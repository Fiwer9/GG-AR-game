
from fastapi import APIRouter, status

from app.api.v1.endpoints.admin.common import VISIT_COLUMNS, DateFrom, DateTo, Fmt, csv_response
from app.api.v1.endpoints.office_visits import visit_view
from app.core.dependencies import AdminUser, DbSession
from app.models import Office
from app.schemas.admin import VisitCorrection, VisitCreate
from app.services import report_service
from app.services.admin import attendance_admin_service as svc

router = APIRouter(prefix="/office-visits", tags=["Admin: office visits"])


@router.get("")
def list_visits(
    admin: AdminUser, db: DbSession, date_from: DateFrom, date_to: DateTo,
    user_id: int | None = None, office_id: int | None = None, department_id: int | None = None,
    status: str | None = None, format: Fmt = "json",
):
    """История посещений за период (status: open — незакрытые, closed — завершённые, missing_exit — без выхода)."""
    if admin.office_id:
        office_id = office_id if office_id and office_id != admin.office_id else admin.office_id
    rows = [] if admin.office_id and office_id != admin.office_id else report_service.visits_report(db, date_from, date_to, user_ids={user_id} if user_id else None,
                                        office_id=office_id, department_id=department_id, status=status)
    if format == "csv":
        return csv_response(rows, VISIT_COLUMNS, f"visits_{date_from}_{date_to}.csv")
    return rows


@router.post("", status_code=status.HTTP_201_CREATED)
def create_visit(data: VisitCreate, admin: AdminUser, db: DbSession) -> dict:
    """Ручное добавление посещения (например, QR не сработал). Причина обязательна."""
    if admin.office_id:
        from app.core.errors import AppError
        from app.models import User
        target = db.get(User, data.user_id)
        if data.office_id != admin.office_id or not target or target.office_id != admin.office_id:
            raise AppError(403, "OUTSIDE_OFFICE", "Посещение относится к другому офису")
    v = svc.create_visit(db, admin, data.model_dump())
    return visit_view(v, db.get(Office, v.office_id))


@router.patch("/{visit_id}")
def correct_visit(visit_id: int, data: VisitCorrection, admin: AdminUser, db: DbSession) -> dict:
    """Корректировка/закрытие визита: время входа/выхода, офис. Статус -> corrected."""
    if admin.office_id and data.office_id not in (None, admin.office_id):
        from app.core.errors import AppError
        raise AppError(403, "OUTSIDE_OFFICE", "Посещение относится к другому офису")
    v = svc.correct_visit(db, admin, visit_id, data.model_dump(exclude_unset=True))
    return visit_view(v, db.get(Office, v.office_id))


