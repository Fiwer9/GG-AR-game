from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from app.api.v1.endpoints.admin.common import qr_response
from app.core.dependencies import AdminUser, DbSession
from app.core.errors import AppError
from app.schemas.admin import (
    AdminTaskView,
    GamePointCreate,
    GamePointUpdate,
    RoutePointsRequest,
    TaskCreate,
    TaskLinkRequest,
    TaskUpdate,
)
from app.services.admin import game_content_service as svc

router = APIRouter(tags=["Admin: game points & tasks"])


@router.get("/game-points")
def list_points(admin: AdminUser, db: DbSession, office_id: int | None = None,
                zone_name: str | None = None, is_active: bool | None = None) -> list[dict]:
    if admin.office_id and office_id not in (None, admin.office_id):
        return []
    return svc.list_points(db, admin.office_id or office_id, zone_name, is_active)


@router.post("/game-points", status_code=status.HTTP_201_CREATED)
def create_point(data: GamePointCreate, admin: AdminUser, db: DbSession) -> dict:
    if admin.office_id and data.office_id not in (None, admin.office_id):
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    return svc.point_view(db, svc.create_point(db, admin, data.model_dump()))


@router.get("/game-points/{point_id}")
def get_point(point_id: int, admin: AdminUser, db: DbSession) -> dict:
    return svc.point_view(db, svc.get_point(db, point_id))


@router.patch("/game-points/{point_id}")
def update_point(point_id: int, data: GamePointUpdate, admin: AdminUser, db: DbSession) -> dict:
    if admin.office_id and data.office_id not in (None, admin.office_id):
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    return svc.point_view(db, svc.update_point(db, admin, point_id, data.model_dump(exclude_unset=True)))


@router.get("/game-points/{point_id}/qr", response_class=Response)
def point_qr_image(point_id: int, admin: AdminUser, db: DbSession,
                   format: Annotated[Literal["svg", "png"], Query()] = "svg") -> Response:
    p = svc.get_point(db, point_id)
    return qr_response(p.qr_code, format, f"game-point-{p.id}")


@router.get("/tasks", response_model=list[AdminTaskView])
def list_tasks(admin: AdminUser, db: DbSession, task_type: str | None = None,
               is_active: bool | None = None, q: str | None = None) -> list[dict]:
    return svc.list_tasks(db, task_type, is_active, q)


@router.post("/tasks", status_code=status.HTTP_201_CREATED, response_model=AdminTaskView)
def create_task(data: TaskCreate, admin: AdminUser, db: DbSession) -> dict:
    return svc.task_view(db, svc.create_task(db, admin, data.model_dump()))


@router.get("/tasks/{task_id}", response_model=AdminTaskView)
def get_task(task_id: int, admin: AdminUser, db: DbSession) -> dict:
    return svc.task_view(db, svc.get_task(db, task_id))


@router.patch("/tasks/{task_id}", response_model=AdminTaskView)
def update_task(task_id: int, data: TaskUpdate, admin: AdminUser, db: DbSession) -> dict:
    """Обновить игру с прежним ID. Выданные назначения сохраняют свои условия."""
    return svc.task_view(db, svc.update_task(db, admin, task_id, data.model_dump(exclude_unset=True)))


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: int, admin: AdminUser, db: DbSession) -> None:
    """Скрыть игру из каталога и новых выдач с сохранением истории."""
    svc.delete_task(db, admin, task_id)


@router.post("/tasks/{task_id}/game-points")
def link_task(task_id: int, data: TaskLinkRequest, admin: AdminUser, db: DbSession) -> dict:
    """Привязать задание к точкам: списком, ко всем точкам офиса и/или зоны."""
    if admin.office_id and data.office_id not in (None, admin.office_id):
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    svc.link_task(db, admin, task_id, data.model_dump())
    return svc.task_view(db, svc.get_task(db, task_id))


@router.delete("/tasks/{task_id}/game-points/{point_id}", status_code=status.HTTP_204_NO_CONTENT)
def unlink_task(task_id: int, point_id: int, admin: AdminUser, db: DbSession) -> None:
    svc.unlink_task(db, admin, task_id, point_id)


@router.put("/tasks/{task_id}/route-points", response_model=AdminTaskView)
def set_route_points(task_id: int, data: RoutePointsRequest, admin: AdminUser, db: DbSession) -> dict:
    """Обновить шаги маршрута для будущих назначений."""
    svc.set_route_points(db, admin, task_id, data.game_point_ids)
    return svc.task_view(db, svc.get_task(db, task_id))


@router.post("/tasks/{task_id}/versions", status_code=201, response_model=AdminTaskView)
def new_version(task_id: int, admin: AdminUser, db: DbSession) -> dict:
    """Copy content to a detached draft. Old assignments keep the original task."""
    original = svc.task_view(db, svc.get_task(db, task_id))
    data = {k: original[k] for k in ("title", "description", "task_type", "questions",
                                    "presentation", "reward_coins", "repeat_rule")}
    data["lifecycle"] = "draft"
    return svc.task_view(db, svc.create_task(db, admin, data))
