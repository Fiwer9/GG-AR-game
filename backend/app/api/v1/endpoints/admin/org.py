from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from app.api.v1.endpoints.admin.common import qr_response
from app.core.dependencies import AdminUser, DbSession
from app.schemas.admin import DepartmentCreate, DepartmentUpdate, OfficeCreate, OfficeUpdate
from app.schemas.office import OfficeQrResponse
from app.services import qr_service
from app.models import Department, User
from app.core.errors import AppError
from sqlalchemy import select


def validate_department_scope(db, admin, manager_id=None, dept_id=None):
    if not admin.office_id:
        return
    if manager_id is not None:
        manager = db.get(User, manager_id, with_for_update=True)
        if not manager or manager.office_id != admin.office_id:
            raise AppError(404, "USER_NOT_FOUND", "Руководитель не найден")
    if dept_id is not None:
        dept = db.get(Department, dept_id, with_for_update=True)
        if dept:
            foreign_member = db.scalar(select(User.id).where(
                (User.department_id == dept.id) | (User.id == dept.manager_id),
                User.office_id.is_distinct_from(admin.office_id)).limit(1))
            if foreign_member is not None:
                raise AppError(404, "DEPARTMENT_NOT_FOUND", "Отдел не найден")
from app.services.admin import org_service

router = APIRouter(tags=["Admin: departments & offices"])


@router.get("/departments")
def list_departments(admin: AdminUser, db: DbSession) -> list[dict]:
    return org_service.list_departments(db, admin.office_id)


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(data: DepartmentCreate, admin: AdminUser, db: DbSession) -> dict:
    validate_department_scope(db, admin, data.manager_id)
    return org_service.department_view(db, org_service.create_department(db, admin, data.model_dump()), admin.office_id)


@router.patch("/departments/{dept_id}")
def update_department(dept_id: int, data: DepartmentUpdate, admin: AdminUser, db: DbSession) -> dict:
    validate_department_scope(db, admin, data.manager_id, dept_id)
    d = org_service.update_department(db, admin, dept_id, data.model_dump(exclude_unset=True))
    return org_service.department_view(db, d, admin.office_id)


@router.delete("/departments/{dept_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(dept_id: int, admin: AdminUser, db: DbSession) -> None:
    validate_department_scope(db, admin, dept_id=dept_id)
    org_service.delete_department(db, admin, dept_id)


@router.get("/offices/entry-qr-codes", response_model=list[OfficeQrResponse])
def office_entry_qr_codes(admin: AdminUser, db: DbSession) -> list[dict]:
    return [{"office_id": o["id"], "office_name": o["name"], "is_active": o["is_active"],
             "entry_qr_code": o["entry_qr_code"]} for o in org_service.list_offices(db) if not admin.office_id or o["id"] == admin.office_id]


@router.get("/offices")
def list_offices(admin: AdminUser, db: DbSession) -> list[dict]:
    return [o for o in org_service.list_offices(db) if not admin.office_id or o["id"] == admin.office_id]


@router.post("/offices", status_code=status.HTTP_201_CREATED)
def create_office(data: OfficeCreate, admin: AdminUser, db: DbSession) -> dict:
    return org_service.office_view(db, org_service.create_office(db, admin, data.model_dump()))


@router.patch("/offices/{office_id}")
def update_office(office_id: int, data: OfficeUpdate, admin: AdminUser, db: DbSession) -> dict:
    return org_service.office_view(db, org_service.update_office(db, admin, office_id, data.model_dump(exclude_unset=True)))


@router.get("/offices/{office_id}/qr", response_class=Response)
def office_qr_image(
    office_id: int, admin: AdminUser, db: DbSession,
    kind: Annotated[Literal["entry", "exit"], Query()] = "entry",
    format: Annotated[Literal["svg", "png"], Query()] = "svg",
) -> Response:
    o = org_service.get_office(db, office_id)
    code = qr_service.make_office_entry_code(o.id) if kind == "entry" else qr_service.make_office_exit_code(o.id)
    return qr_response(code, format, f"office-{o.id}-{kind}")
