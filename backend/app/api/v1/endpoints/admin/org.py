from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response, status

from app.api.v1.endpoints.admin.common import qr_response
from app.core.dependencies import AdminUser, DbSession
from app.schemas.admin import DepartmentCreate, DepartmentUpdate, OfficeCreate, OfficeUpdate
from app.schemas.office import OfficeQrResponse
from app.services import qr_service
from app.services.admin import org_service

router = APIRouter(tags=["Admin: departments & offices"])


@router.get("/departments")
def list_departments(admin: AdminUser, db: DbSession) -> list[dict]:
    return org_service.list_departments(db)


@router.post("/departments", status_code=status.HTTP_201_CREATED)
def create_department(data: DepartmentCreate, admin: AdminUser, db: DbSession) -> dict:
    return org_service.department_view(db, org_service.create_department(db, admin, data.model_dump()))


@router.patch("/departments/{dept_id}")
def update_department(dept_id: int, data: DepartmentUpdate, admin: AdminUser, db: DbSession) -> dict:
    d = org_service.update_department(db, admin, dept_id, data.model_dump(exclude_unset=True))
    return org_service.department_view(db, d)


@router.delete("/departments/{dept_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(dept_id: int, admin: AdminUser, db: DbSession) -> None:
    org_service.delete_department(db, admin, dept_id)


@router.get("/offices/entry-qr-codes", response_model=list[OfficeQrResponse])
def office_entry_qr_codes(admin: AdminUser, db: DbSession) -> list[dict]:
    return [{"office_id": o["id"], "office_name": o["name"], "is_active": o["is_active"],
             "entry_qr_code": o["entry_qr_code"]} for o in org_service.list_offices(db)]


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
