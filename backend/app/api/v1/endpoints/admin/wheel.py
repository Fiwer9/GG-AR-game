from fastapi import APIRouter
from app.core.errors import AppError
from app.models import ActivityEvent, User

from app.api.v1.endpoints.admin.common import SPIN_COLUMNS, DateFrom, DateTo, Fmt, csv_response
from app.core.dependencies import AdminUser, DbSession
from app.schemas.admin import DeliveryStatusUpdate
from app.services import audit_service, fortune_wheel_service, report_service

router = APIRouter(prefix="/fortune-wheel", tags=["Admin: fortune wheel"])


@router.get("/spins")
def list_spins(admin: AdminUser, db: DbSession, date_from: DateFrom, date_to: DateTo,
               user_id: int | None = None, prize_type: str | None = None,
               delivery_status: str | None = None, format: Fmt = "json"):
    """Результаты вращений; prize_type=physical&delivery_status=pending — призы к выдаче."""
    rows = report_service.wheel_spins(db, date_from, date_to, user_id=user_id, prize_type=prize_type,
                                      delivery_status=delivery_status, office_id=admin.office_id)
    if format == "csv":
        return csv_response(rows, SPIN_COLUMNS, f"wheel_spins_{date_from}_{date_to}.csv")
    return rows


@router.patch("/spins/{spin_id}")
def update_delivery(spin_id: int, data: DeliveryStatusUpdate, admin: AdminUser, db: DbSession) -> dict:
    """Отметить выдачу (или отмену) реального приза."""
    if admin.office_id:
        spin = db.get(ActivityEvent, spin_id)
        owner = db.get(User, spin.user_id, with_for_update=True) if spin else None
        if not owner or owner.office_id != admin.office_id:
            raise AppError(404, "SPIN_NOT_FOUND", "Вращение не найдено")
        if not (data.reason or "").strip():
            raise AppError(422, "REASON_REQUIRED", "Укажите причину изменения статуса")
    event, previous = fortune_wheel_service.set_delivery_status(db, spin_id, data.delivery_status)
    audit_service.log(db, admin.id, "wheel_prize_delivery", "fortune_wheel_spin", spin_id,
                      {"from": previous, "to": data.delivery_status, "user_id": event.user_id}, data.reason)
    db.commit()
    return {"spin_id": spin_id, "user_id": event.user_id, "prize": event.event_metadata["prize"],
            "delivery_status": data.delivery_status}


@router.get("/prizes")
def prize_stock(admin: AdminUser, db: DbSession) -> list[dict]:
    """Призы колеса: вес, лимит количества, выдано, остаток."""
    return report_service.wheel_prize_stock(db, office_id=admin.office_id)
