from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.core.errors import AppError
from app.core.dependencies import AdminUser, DbSession, Limit, Offset
from app.schemas.admin import SettingsPatch
from app.schemas.common import Page
from app.services import audit_service, settings_service
from app.utils.time import day_bounds

router = APIRouter(tags=["Admin: settings & audit"])


@router.get("/settings")
def get_settings(admin: AdminUser, db: DbSession) -> dict:
    """Действующие настройки: лимит, награды, периоды неповтора, регистрация, колесо."""
    return settings_service.get(db).model_dump()


@router.patch("/settings")
def patch_settings(data: SettingsPatch, admin: AdminUser, db: DbSession) -> dict:
    """Частичное изменение настроек (вложенные объекты сливаются, списки заменяются)."""
    patch = data.model_dump(exclude_unset=True)
    reason = patch.pop("reason", None)
    if admin.office_id and "self_registration_enabled" in patch:
        current = settings_service.get(db).self_registration_enabled
        if patch.pop("self_registration_enabled") != current:
            raise AppError(403, "GLOBAL_ADMIN_REQUIRED", "Саморегистрацию меняет системный администратор")
    if admin.office_id and not (reason or "").strip():
        raise AppError(422, "REASON_REQUIRED", "Укажите причину изменения правил")
    return settings_service.update(db, admin.id, patch, reason).model_dump()


@router.get("/audit-log", response_model=Page[dict])
def audit_log(
    admin: AdminUser, db: DbSession, limit: Limit = 50, offset: Offset = 0,
    admin_id: int | None = None, action: str | None = None,
    target_type: str | None = None, target_id: str | None = None,
    date_from: Annotated[date | None, Query()] = None, date_to: Annotated[date | None, Query()] = None,
) -> dict:
    """Журнал действий администраторов (включая изменения настроек)."""
    items, total = audit_service.list_entries(
        db, limit=limit, offset=offset, admin_id=admin_id, office_id=admin.office_id, action=action, target_type=target_type,
        target_id=target_id,
        date_from=day_bounds(date_from)[0] if date_from else None,
        date_to=day_bounds(date_to)[1] if date_to else None,
    )
    return {"items": items, "total": total, "limit": limit, "offset": offset}
