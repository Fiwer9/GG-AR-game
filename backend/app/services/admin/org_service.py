"""Отделы (с руководителями) и офисы."""
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Department, GamePoint, Office, OfficeVisit, User
from app.services import audit_service, hierarchy_service, qr_service
from app.utils.time import tz


# ------------------------------------------------------------------ departments

def department_view(db: Session, d: Department, office_id: int | None = None) -> dict[str, Any]:
    manager = db.get(User, d.manager_id) if d.manager_id else None
    if manager and office_id and manager.office_id != office_id:
        manager = None
    members = select(func.count(User.id)).where(User.department_id == d.id, User.deleted_at.is_(None))
    if office_id:
        members = members.where(User.office_id == office_id)
    employees = db.scalar(members)
    parent = None
    if manager is not None and manager.department_id and manager.department_id != d.id:
        p = db.get(Department, manager.department_id)
        parent = {"id": p.id, "name": p.name} if p else None
    return {
        "id": d.id,
        "name": d.name,
        "description": d.description,
        "manager": ({"id": manager.id, "email": manager.email,
                     "full_name": f"{manager.last_name} {manager.first_name}"} if manager else None),
        "parent_department": parent,
        "employees_count": int(employees),
        "created_at": d.created_at,
    }


def list_departments(db: Session, office_id: int | None = None) -> list[dict[str, Any]]:
    return [department_view(db, d, office_id) for d in db.execute(select(Department).order_by(Department.name)).scalars()]


def get_department(db: Session, dept_id: int) -> Department:
    d = db.get(Department, dept_id)
    if d is None:
        raise AppError(404, "DEPARTMENT_NOT_FOUND", "Отдел не найден")
    return d


def _set_manager(db: Session, dept: Department, manager_id: int | None) -> None:
    if manager_id is None:
        dept.manager_id = None
        return
    manager = db.get(User, manager_id, with_for_update=True, populate_existing=True)
    if manager is None or not manager.is_active:
        raise AppError(404, "USER_NOT_FOUND", "Пользователь не найден или неактивен")
    other = db.execute(select(Department).where(Department.manager_id == manager_id,
                                                Department.id != dept.id)).scalar_one_or_none()
    if other is not None:
        raise AppError(409, "MANAGER_ALREADY_ASSIGNED", "Пользователь уже руководит другим отделом",
                       {"department_id": other.id})
    # Защита от цикла: отдел не может оказаться выше своего руководителя.
    if dept.id and manager.department_id and dept.id != manager.department_id:
        chain_depts = {c["department_id"] for c in hierarchy_service.chain_of_command(db, manager.id)}
        if dept.id in chain_depts:
            raise AppError(409, "HIERARCHY_CYCLE", "Назначение создаёт цикл в иерархии руководителей")
    dept.manager_id = manager_id
    if manager.role == "employee":
        manager.role = "manager"


def create_department(db: Session, admin: User, data: dict[str, Any]) -> Department:
    if db.execute(select(Department.id).where(func.lower(Department.name) == data["name"].lower())).first():
        raise AppError(409, "DEPARTMENT_EXISTS", "Отдел с таким названием уже есть")
    dept = Department(name=data["name"], description=data.get("description"))
    db.add(dept)
    db.flush()
    if data.get("manager_id"):
        _set_manager(db, dept, data["manager_id"])
    audit_service.log(db, admin.id, "department_created", "department", dept.id, data)
    db.commit()
    db.refresh(dept)
    return dept


def update_department(db: Session, admin: User, dept_id: int, data: dict[str, Any]) -> Department:
    dept = get_department(db, dept_id)
    if "name" in data and data["name"] != dept.name:
        if db.execute(select(Department.id).where(func.lower(Department.name) == data["name"].lower(),
                                                  Department.id != dept.id)).first():
            raise AppError(409, "DEPARTMENT_EXISTS", "Отдел с таким названием уже есть")
        dept.name = data["name"]
    if "description" in data:
        dept.description = data["description"]
    if "manager_id" in data:
        _set_manager(db, dept, data["manager_id"])
    audit_service.log(db, admin.id, "department_updated", "department", dept.id, data)
    db.commit()
    db.refresh(dept)
    return dept


def delete_department(db: Session, admin: User, dept_id: int) -> None:
    dept = get_department(db, dept_id)
    if db.execute(select(User.id).where(User.department_id == dept.id)).first():
        raise AppError(409, "DEPARTMENT_NOT_EMPTY", "В отделе есть сотрудники")
    audit_service.log(db, admin.id, "department_deleted", "department", dept.id, {"name": dept.name})
    db.delete(dept)
    db.commit()


# ------------------------------------------------------------------ offices

def _validate_tz(name: str) -> None:
    try:
        tz(name)
    except Exception:
        raise AppError(400, "INVALID_TIMEZONE", "Неизвестный часовой пояс", {"timezone": name})


def office_view(db: Session, o: Office) -> dict[str, Any]:
    points = db.execute(select(func.count(GamePoint.id)).where(GamePoint.office_id == o.id)).scalar_one()
    return {
        "id": o.id, "name": o.name, "address": o.address, "timezone": o.timezone,
        "is_active": o.is_active, "created_at": o.created_at, "game_points_count": int(points),
        "entry_qr_code": qr_service.make_office_entry_code(o.id),
        "exit_qr_code": qr_service.make_office_exit_code(o.id),
    }


def list_offices(db: Session) -> list[dict[str, Any]]:
    return [office_view(db, o) for o in db.execute(select(Office).order_by(Office.id)).scalars()]


def get_office(db: Session, office_id: int) -> Office:
    o = db.get(Office, office_id)
    if o is None:
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    return o


def create_office(db: Session, admin: User, data: dict[str, Any]) -> Office:
    _validate_tz(data.get("timezone") or "Europe/Moscow")
    o = Office(name=data["name"], address=data.get("address"),
               timezone=data.get("timezone") or "Europe/Moscow", is_active=data.get("is_active", True))
    db.add(o)
    db.flush()
    audit_service.log(db, admin.id, "office_created", "office", o.id, data)
    db.commit()
    db.refresh(o)
    return o


def update_office(db: Session, admin: User, office_id: int, data: dict[str, Any]) -> Office:
    o = get_office(db, office_id)
    if "timezone" in data and data["timezone"]:
        _validate_tz(data["timezone"])
    for f in ("name", "address", "timezone", "is_active"):
        if f in data and (data[f] is not None or f == "address"):
            setattr(o, f, data[f])
    audit_service.log(db, admin.id, "office_updated", "office", o.id, data)
    db.commit()
    db.refresh(o)
    return o


def office_has_visits(db: Session, office_id: int) -> bool:
    return db.execute(select(OfficeVisit.id).where(OfficeVisit.office_id == office_id).limit(1)).first() is not None
