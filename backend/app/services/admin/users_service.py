from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.security import hash_password
from app.models import Department, Office, User, UserDepartmentHistory, Wallet
from app.services import audit_service, hierarchy_service
from app.utils.time import utcnow

ROLES = ("employee", "manager", "admin")


def user_view(db: Session, user: User) -> dict[str, Any]:
    dept = db.get(Department, user.department_id) if user.department_id else None
    office = db.get(Office, user.office_id) if user.office_id else None
    wallet = db.execute(select(Wallet).where(Wallet.user_id == user.id)).scalar_one_or_none()
    managed = hierarchy_service.managed_department_ids(db, user.id)
    return {
        "id": user.id,
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "patronymic": user.patronymic,
        "role": user.role,
        "is_active": user.is_active,
        "department": {"id": dept.id, "name": dept.name} if dept else None,
        "office": {"id": office.id, "name": office.name} if office else None,
        "managed_department_ids": managed,
        "balance": wallet.balance if wallet else 0,
        "created_at": user.created_at,
    }


def list_users(
    db: Session, *, limit: int, offset: int, q: str | None = None, role: str | None = None,
    department_id: int | None = None, office_id: int | None = None, is_active: bool | None = None,
    only_ids: set[int] | None = None,
) -> tuple[list[dict[str, Any]], int]:
    conds = [User.deleted_at.is_(None)]
    if q:
        # C-locale PostgreSQL does not case-fold Cyrillic.
        letters = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
        conds.append(or_(*(func.translate(col, letters, letters.lower()).ilike(f"%{q.lower()}%")
                           for col in (User.email, User.last_name, User.first_name, User.patronymic))))
    if role:
        conds.append(User.role == role)
    if department_id:
        conds.append(User.department_id == department_id)
    if office_id:
        conds.append(User.office_id == office_id)
    if is_active is not None:
        conds.append(User.is_active.is_(is_active))
    if only_ids is not None:
        if not only_ids:
            return [], 0
        conds.append(User.id.in_(only_ids))
    total = db.execute(select(func.count(User.id)).where(*conds)).scalar_one()
    users = db.execute(
        select(User).where(*conds).order_by(User.last_name, User.first_name, User.id).limit(limit).offset(offset)
    ).scalars().all()
    return [user_view(db, u) for u in users], int(total)


def get_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None or user.deleted_at is not None:
        raise AppError(404, "USER_NOT_FOUND", "Пользователь не найден")
    return user


def _check_refs(db: Session, data: dict[str, Any]) -> None:
    if data.get("department_id") is not None and db.get(Department, data["department_id"]) is None:
        raise AppError(404, "DEPARTMENT_NOT_FOUND", "Отдел не найден")
    if data.get("office_id") is not None and db.get(Office, data["office_id"]) is None:
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")


def _move_department(db: Session, user: User, new_dept: int | None) -> None:
    if user.department_id == new_dept:
        return
    now = utcnow()
    open_rows = db.execute(select(UserDepartmentHistory).where(
        UserDepartmentHistory.user_id == user.id, UserDepartmentHistory.ended_at.is_(None))).scalars().all()
    for row in open_rows:
        row.ended_at = now
    if new_dept is not None:
        db.add(UserDepartmentHistory(user_id=user.id, department_id=new_dept, started_at=now))
    user.department_id = new_dept


def create_user(db: Session, admin: User, data: dict[str, Any]) -> User:
    email = data["email"].lower()
    if db.execute(select(User.id).where(func.lower(User.email) == email)).first():
        raise AppError(409, "EMAIL_ALREADY_REGISTERED", "Пользователь с таким email уже существует")
    _check_refs(db, data)
    from app.services.accounts import invite
    temporary = not data.get("password")
    if temporary:
        data["password"], deadline = invite()
    user = User(
        temporary_until=deadline if temporary else None,
        email=email,
        password_hash=hash_password(data["password"]),
        first_name=data["first_name"].strip(),
        last_name=data["last_name"].strip(),
        patronymic=(data.get("patronymic") or None),
        role=data.get("role", "employee"),
        office_id=data.get("office_id"),
        is_active=data.get("is_active", True),
    )
    db.add(user)
    db.flush()
    _move_department(db, user, data.get("department_id"))
    db.add(Wallet(user_id=user.id, balance=0))
    audit_service.log(db, admin.id, "user_created", "user", user.id,
                      {k: v for k, v in data.items() if k != "password"})
    if temporary:
        from app.services.accounts import send_mail
        send_mail(email, "Доступ в GG AR", f"Временный пароль на 24 часа: {data['password']}\nПри входе установите постоянный пароль.")
    db.commit()
    db.refresh(user)
    return user


def _lock_account_change(db: Session, admin: User, user_id: int) -> User:
    db.execute(select(func.pg_advisory_xact_lock(718202621)))
    actor = db.get(User, admin.id, populate_existing=True)
    if not actor or not actor.is_active or actor.role != "admin":
        raise AppError(403, "FORBIDDEN", "Недостаточно прав")
    user = db.get(User, user_id, with_for_update=True, populate_existing=True)
    if not user or user.deleted_at is not None:
        raise AppError(404, "USER_NOT_FOUND", "Пользователь не найден")
    return user


def _protect_last_admin(db: Session, user: User) -> None:
    if user.role == "admin" and user.is_active and not db.scalar(select(User.id).where(
            User.role == "admin", User.is_active, User.id != user.id).limit(1)):
        raise AppError(409, "LAST_ADMIN", "Нельзя удалить или отключить последнего администратора")


def delete_user(db: Session, admin: User, user_id: int) -> None:
    user = _lock_account_change(db, admin, user_id)
    if user.id == admin.id:
        raise AppError(409, "CANNOT_DELETE_SELF", "Нельзя удалить свой аккаунт")
    _protect_last_admin(db, user)
    if hierarchy_service.managed_department_ids(db, user.id):
        raise AppError(409, "USER_IS_DEPARTMENT_MANAGER", "Сначала назначьте другого руководителя подразделения")
    user.deleted_at = utcnow()
    user.is_active = False
    user.reset_hash = user.reset_until = None
    user.token_version += 1
    audit_service.log(db, admin.id, "user_deleted", "user", user.id)
    db.commit()


def update_user(db: Session, admin: User, user_id: int, data: dict[str, Any]) -> User:
    user = _lock_account_change(db, admin, user_id)
    _check_refs(db, data)
    if user.id == admin.id and (data.get("role", "admin") != "admin" or data.get("is_active") is False):
        raise AppError(409, "CANNOT_DEMOTE_SELF", "Нельзя снять с себя роль администратора или деактивировать себя")
    for field in ("role", "is_active", "email", "first_name", "last_name"):
        if field in data and data[field] is None:
            raise AppError(422, "INVALID_USER", f"Поле {field} обязательно")
    if data.get("role", user.role) != "admin" or data.get("is_active") is False:
        _protect_last_admin(db, user)
    changes: dict[str, Any] = {}
    for field in ("first_name", "last_name", "patronymic", "role", "office_id", "is_active", "email"):
        if field in data and getattr(user, field) != data[field]:
            value = data[field]
            if field == "email":
                value = value.lower()
                user.reset_hash = user.reset_until = None
                user.token_version += 1
                if db.execute(select(User.id).where(func.lower(User.email) == value, User.id != user.id)).first():
                    raise AppError(409, "EMAIL_ALREADY_REGISTERED", "Email уже занят")
            changes[field] = {"from": getattr(user, field), "to": value}
            setattr(user, field, value)
    if "department_id" in data and data["department_id"] != user.department_id:
        changes["department_id"] = {"from": user.department_id, "to": data["department_id"]}
        _move_department(db, user, data["department_id"])
    if data.get("role") == "employee" and hierarchy_service.managed_department_ids(db, user.id):
        raise AppError(409, "USER_IS_DEPARTMENT_MANAGER",
                       "Сначала снимите пользователя с должности руководителя отдела")
    if changes:
        audit_service.log(db, admin.id, "user_updated", "user", user.id, changes, data.get("reason"))
    db.commit()
    db.refresh(user)
    return user


def reset_password(db: Session, admin: User, user_id: int, password: str) -> None:
    user = _lock_account_change(db, admin, user_id)
    from app.services.accounts import set_password
    set_password(user, password)
    audit_service.log(db, admin.id, "user_password_reset", "user", user.id)
    db.commit()


def department_history(db: Session, user_id: int) -> list[dict[str, Any]]:
    rows = db.execute(
        select(UserDepartmentHistory, Department)
        .join(Department, Department.id == UserDepartmentHistory.department_id)
        .where(UserDepartmentHistory.user_id == user_id)
        .order_by(UserDepartmentHistory.started_at.desc())
    ).all()
    return [{"department_id": d.id, "department_name": d.name, "started_at": h.started_at, "ended_at": h.ended_at}
            for h, d in rows]
