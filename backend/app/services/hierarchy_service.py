"""Иерархия руководителей без изменения схемы БД.

- Руководитель отдела: departments.manager_id (один руководитель на отдел).
- Связь с руководителем более высокого уровня: руководитель сам состоит в отделе
  (users.department_id), которым руководит вышестоящий руководитель.
- Структура подчинения руководителя M: сотрудники отделов, где M — руководитель,
  плюс (рекурсивно) структуры руководителей, входящих в эти отделы.
Так руководитель IT-направления видит всё IT-направление, но не другие направления.
"""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Department, User


def managed_department_ids(db: Session, manager_id: int) -> list[int]:
    return list(db.execute(select(Department.id).where(Department.manager_id == manager_id)).scalars())


def subordinate_user_ids(db: Session, manager_id: int) -> set[int]:
    result: set[int] = set()
    queue = [manager_id]
    seen_managers = {manager_id}
    while queue:
        m = queue.pop()
        dept_ids = managed_department_ids(db, m)
        if not dept_ids:
            continue
        users = db.execute(select(User.id).where(User.department_id.in_(dept_ids))).scalars().all()
        for uid in users:
            if uid == manager_id:
                continue
            result.add(uid)
            if uid not in seen_managers:
                seen_managers.add(uid)
                queue.append(uid)
    return result


def chain_of_command(db: Session, user_id: int, max_depth: int = 20) -> list[dict]:
    """Цепочка руководителей сотрудника снизу вверх."""
    chain: list[dict] = []
    seen = {user_id}
    current = db.get(User, user_id)
    while current is not None and current.department_id and len(chain) < max_depth:
        dept = db.get(Department, current.department_id)
        if dept is None or dept.manager_id is None or dept.manager_id in seen:
            break
        manager = db.get(User, dept.manager_id)
        chain.append({"user_id": manager.id, "full_name": f"{manager.last_name} {manager.first_name}",
                      "department_id": dept.id, "department_name": dept.name})
        seen.add(manager.id)
        current = manager
    return chain


def can_view_user(db: Session, viewer: User, target_id: int) -> bool:
    if viewer.id == target_id:
        return True
    if viewer.role == "admin":
        from app.core.config import settings
        target = db.get(User, target_id)
        return bool(target and (viewer.office_id == target.office_id if viewer.office_id else settings.global_admin_enabled))
    if viewer.role == "manager":
        return target_id in subordinate_user_ids(db, viewer.id)
    return False
