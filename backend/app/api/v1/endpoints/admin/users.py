from app.schemas.admin import AdminUserView
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Header, Query, status

from app.core.dependencies import AdminUser, DbSession, Limit, Offset
from app.core.errors import AppError
from app.models import Department, User
from sqlalchemy import select
from app.schemas.admin import (
    AdminUserCreate,
    AdminUserUpdate,
    CoinAdjustment,
    PasswordReset,
    WorkdayRange,
    WorkdaysUpsert,
)
from app.schemas.common import Page
from app.schemas.user import StatisticsResponse
from app.schemas.wallet import CoinTransactionResponse
from app.services import audit_service, coin_service, game_service, hierarchy_service, user_service
from app.services.admin import attendance_admin_service, users_service
from app.utils.time import daterange

router = APIRouter(prefix="/users", tags=["Admin: users"])


@router.get("", response_model=Page[AdminUserView])
def list_users(
    admin: AdminUser, db: DbSession, limit: Limit = 50, offset: Offset = 0,
    q: Annotated[str | None, Query(max_length=100)] = None, role: str | None = None,
    department_id: int | None = None, office_id: int | None = None, is_active: bool | None = None,
) -> dict:
    if admin.office_id and office_id not in (None, admin.office_id):
        return {"items": [], "total": 0, "limit": limit, "offset": offset}
    office_id = admin.office_id or office_id
    items, total = users_service.list_users(db, limit=limit, offset=offset, q=q, role=role,
                                            department_id=department_id, office_id=office_id, is_active=is_active)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


def scoped_user_fields(db, admin, fields, *, creating=False):
    if not admin.office_id:
        return fields
    if "role" in fields and fields["role"] not in ("employee", "manager"):
        raise AppError(403, "GLOBAL_ADMIN_REQUIRED", "Нельзя назначить административные права")
    if fields.get("office_id") not in (None, admin.office_id):
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    if creating or "office_id" in fields:
        fields["office_id"] = admin.office_id
    if fields.get("department_id"):
        department = db.get(Department, fields["department_id"])
        members = select(User.id).where(
            (User.department_id == fields["department_id"]) | (User.id == (department.manager_id if department else None)),
            User.office_id.is_distinct_from(admin.office_id),
        ).limit(1)
        if not department or db.scalar(members) is not None:
            raise AppError(404, "DEPARTMENT_NOT_FOUND", "Отдел не найден")
    return fields


@router.post("", status_code=status.HTTP_201_CREATED)
def create_user(data: AdminUserCreate, admin: AdminUser, db: DbSession) -> dict:
    user = users_service.create_user(db, admin, scoped_user_fields(db, admin, data.model_dump(), creating=True))
    return users_service.user_view(db, user)


@router.get("/{user_id}")
def get_user(user_id: int, admin: AdminUser, db: DbSession) -> dict:
    user = users_service.get_user(db, user_id)
    return {
        **users_service.user_view(db, user),
        "chain_of_command": hierarchy_service.chain_of_command(db, user.id),
        "subordinates_count": len(hierarchy_service.subordinate_user_ids(db, user.id)),
        "department_history": users_service.department_history(db, user.id),
    }


@router.patch("/{user_id}")
def update_user(user_id: int, data: AdminUserUpdate, admin: AdminUser, db: DbSession) -> dict:
    user = users_service.update_user(db, admin, user_id, scoped_user_fields(db, admin, data.model_dump(exclude_unset=True)))
    return users_service.user_view(db, user)


@router.post("/{user_id}/password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(user_id: int, data: PasswordReset, admin: AdminUser, db: DbSession) -> None:
    users_service.reset_password(db, admin, user_id, data.password)


@router.get("/{user_id}/statistics", response_model=StatisticsResponse)
def user_statistics(user_id: int, admin: AdminUser, db: DbSession) -> dict:
    return user_service.statistics(db, users_service.get_user(db, user_id))


@router.get("/{user_id}/wallet")
def user_wallet(user_id: int, admin: AdminUser, db: DbSession, limit: Limit = 50, offset: Offset = 0) -> dict:
    users_service.get_user(db, user_id)
    wallet = coin_service.get_or_create_wallet(db, user_id)
    items, total = coin_service.list_transactions(db, user_id, limit, offset)
    db.commit()
    return {
        "user_id": user_id,
        "balance": wallet.balance,
        "game_coins_earned_today": coin_service.limited_earned_today(db, wallet.id),
        "transactions": {"items": [CoinTransactionResponse.model_validate(t).model_dump() for t in items],
                         "total": total, "limit": limit, "offset": offset},
    }


@router.post("/{user_id}/coin-adjustments", status_code=status.HTTP_201_CREATED)
def adjust_balance(user_id: int, data: CoinAdjustment, admin: AdminUser, db: DbSession,
                   idempotency_key: str | None = Header(None, min_length=1, max_length=100)) -> dict:
    from app.core.errors import AppError
    from app.services.locks import lock_user
    users_service.get_user(db, user_id)
    lock_user(db, user_id)
    key = f"adjust:{admin.id}:{user_id}:{idempotency_key}" if idempotency_key else None
    tx = coin_service.find_by_key(db, key) if key else None
    if tx:
        if tx.amount != data.amount or tx.reason != data.reason:
            raise AppError(409, "IDEMPOTENCY_KEY_CONFLICT", "Ключ уже использован для другой корректировки")
        return {"transaction": CoinTransactionResponse.model_validate(tx).model_dump(),
                "balance": coin_service.get_or_create_wallet(db, user_id).balance}
    tx = coin_service.adjust(db, user_id, data.amount, reason=data.reason, admin_id=admin.id,
                             idempotency_key=key)
    audit_service.log(db, admin.id, "coins_adjusted", "user", user_id,
                      {"amount": data.amount, "transaction_id": tx.id}, data.reason)
    db.commit()
    return {"transaction": CoinTransactionResponse.model_validate(tx).model_dump(),
            "balance": coin_service.get_or_create_wallet(db, user_id).balance}


@router.get("/{user_id}/game-activity", response_model=Page[dict])
def user_game_activity(user_id: int, admin: AdminUser, db: DbSession, limit: Limit = 50, offset: Offset = 0) -> dict:
    users_service.get_user(db, user_id)
    items, total = game_service.activity(db, user_id, limit, offset)
    return {"items": items, "total": total, "limit": limit, "offset": offset}


@router.get("/{user_id}/workdays")
def list_workdays(user_id: int, admin: AdminUser, db: DbSession,
                  date_from: date | None = None, date_to: date | None = None) -> list[dict]:
    return attendance_admin_service.list_workdays(db, user_id, date_from, date_to)


@router.put("/{user_id}/workdays")
def upsert_workdays(user_id: int, data: WorkdaysUpsert, admin: AdminUser, db: DbSession) -> list[dict]:
    return attendance_admin_service.upsert_workdays(
        db, admin, user_id, [i.model_dump(exclude_unset=True) | {"work_date": i.work_date} for i in data.items],
        data.reason)


@router.post("/{user_id}/absences")
def set_absence_period(user_id: int, data: WorkdayRange, admin: AdminUser, db: DbSession) -> list[dict]:
    """Согласованный период отсутствия (отпуск, больничный, удалённая работа) — по дням."""
    days = list(daterange(data.date_from, data.date_to))
    if not days or len(days) > 366:
        from app.core.errors import AppError
        raise AppError(400, "INVALID_PERIOD", "Некорректный период (до 366 дней)")
    items = [{"work_date": d, "attendance_status": data.attendance_status, "absence_reason": data.absence_reason,
              "is_workday": data.is_workday} for d in days]
    return attendance_admin_service.upsert_workdays(db, admin, user_id, items, data.absence_reason)


@router.delete("/{user_id}/workdays/{work_date}", status_code=status.HTTP_204_NO_CONTENT)
def delete_workday(user_id: int, work_date: date, admin: AdminUser, db: DbSession) -> None:
    attendance_admin_service.delete_workday(db, admin, user_id, work_date)
