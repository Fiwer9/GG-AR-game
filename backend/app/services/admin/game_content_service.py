from app.utils.time import utcnow
"""Конструктор игровых точек и заданий (ТЗ v4, п. 4.7, 4.9, 4.19)."""
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    ContentRepeatRule,
    GamePoint,
    Office,
    PointTaskPool,
    Question,
    QuestionOption,
    Task,
    TaskAssignment,
    TaskCompletion,
    User,
)
from app.services import audit_service, qr_service

TASK_TYPES = ("question", "blitz", "route", "other")
SPECIAL_MIN_REWARD, SPECIAL_MAX_REWARD = 5, 30


# ------------------------------------------------------------------ game points

def point_view(db: Session, p: GamePoint) -> dict[str, Any]:
    office = db.get(Office, p.office_id)
    tasks = db.execute(
        select(Task.id, Task.title, Task.task_type, PointTaskPool.is_active)
        .join(PointTaskPool, PointTaskPool.task_id == Task.id)
        .where(PointTaskPool.game_point_id == p.id, Task.deleted_at.is_(None))
        .order_by(Task.id)
    ).all()
    return {
        "id": p.id, "name": p.name, "office_id": p.office_id,
        "office_name": office.name if office else None,
        "zone_name": p.zone_name, "floor": p.floor, "qr_code": p.qr_code,
        "is_active": p.is_active, "created_at": p.created_at,
        "tasks": [{"id": t[0], "title": t[1], "type": t[2], "link_active": t[3]} for t in tasks],
    }


def list_points(db: Session, office_id: int | None, zone_name: str | None, is_active: bool | None) -> list[dict]:
    conds = [GamePoint.deleted_at.is_(None)]
    if office_id:
        conds.append(GamePoint.office_id == office_id)
    if zone_name:
        conds.append(GamePoint.zone_name == zone_name)
    if is_active is not None:
        conds.append(GamePoint.is_active.is_(is_active))
    points = db.execute(select(GamePoint).where(*conds).order_by(GamePoint.office_id, GamePoint.id)).scalars()
    return [point_view(db, p) for p in points]


def get_point(db: Session, point_id: int, *, lock: bool = False) -> GamePoint:
    p = db.get(GamePoint, point_id, with_for_update=lock, populate_existing=lock)
    if p is None or p.deleted_at is not None:
        raise AppError(404, "GAME_POINT_NOT_FOUND", "Игровая точка не найдена")
    return p


def create_point(db: Session, admin: User, data: dict[str, Any]) -> GamePoint:
    if db.get(Office, data["office_id"]) is None:
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    p = GamePoint(office_id=data["office_id"], name=data["name"], zone_name=data.get("zone_name"),
                  floor=data.get("floor"), is_active=data.get("is_active", True),
                  qr_code=qr_service.new_game_point_code())
    db.add(p)
    db.flush()
    audit_service.log(db, admin.id, "game_point_created", "game_point", p.id, data)
    db.commit()
    db.refresh(p)
    return p


def update_point(db: Session, admin: User, point_id: int, data: dict[str, Any]) -> GamePoint:
    p = get_point(db, point_id, lock=True)
    if "office_id" in data and db.get(Office, data["office_id"]) is None:
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    for f in ("name", "office_id", "zone_name", "floor", "is_active"):
        if f in data:
            setattr(p, f, data[f])
    if data.get("regenerate_qr"):
        p.qr_code = qr_service.new_game_point_code()
    audit_service.log(db, admin.id, "game_point_updated", "game_point", p.id, data)
    db.commit()
    db.refresh(p)
    return p


# ------------------------------------------------------------------ tasks

def delete_point(db: Session, admin: User, point_id: int) -> None:
    point = get_point(db, point_id, lock=True)
    title = db.scalar(select(Task.title).join(PointTaskPool).where(
        PointTaskPool.game_point_id == point_id, PointTaskPool.is_active,
        Task.task_type == "route", Task.deleted_at.is_(None)).order_by(Task.id).limit(1))
    if title is None:
        snapshots = db.scalars(select(TaskCompletion.answers).join(TaskAssignment).where(
            TaskAssignment.status.in_(("assigned", "in_progress")),
            (TaskAssignment.expires_at.is_(None) | (TaskAssignment.expires_at > utcnow())),
            TaskCompletion.answers["route"]["point_ids"].contains([point_id])))
        for snapshot in snapshots:
            route = snapshot["route"]
            if point_id not in route["completed_point_ids"]:
                title = snapshot["snapshot"]["task"]["title"]
                break
    if title is not None:
        raise AppError(409, "POINT_USED_IN_ROUTE",
                       f"Точка нужна маршруту «{title}». Замените её в маршруте и дождитесь завершения начатых прохождений.",
                       {"route_title": title})
    point.is_active = False
    point.deleted_at = utcnow()
    audit_service.log(db, admin.id, "game_point_deleted", "game_point", point.id, {"name": point.name})
    db.commit()


def _questions_view(db: Session, task_id: int) -> list[dict[str, Any]]:
    qs = db.execute(select(Question).where(Question.task_id == task_id)
                    .order_by(Question.position, Question.id)).scalars().all()
    result = []
    for q in qs:
        opts = db.execute(select(QuestionOption).where(QuestionOption.question_id == q.id)
                          .order_by(QuestionOption.position, QuestionOption.id)).scalars().all()
        result.append({"id": q.id, "text": q.text, "question_type": q.question_type, "position": q.position,
                       "options": [{"id": o.id, "text": o.text, "is_correct": o.is_correct, "position": o.position}
                                   for o in opts]})
    return result


def assignments_count(db: Session, task_id: int) -> int:
    return int(db.execute(select(func.count(TaskAssignment.id)).where(TaskAssignment.task_id == task_id)).scalar_one())


def task_view(db: Session, t: Task) -> dict[str, Any]:
    rule = db.execute(select(ContentRepeatRule).where(ContentRepeatRule.task_id == t.id)).scalar_one_or_none()
    points = db.execute(
        select(GamePoint.id, GamePoint.name, GamePoint.office_id, GamePoint.zone_name, PointTaskPool.is_active)
        .join(PointTaskPool, PointTaskPool.game_point_id == GamePoint.id)
        .where(PointTaskPool.task_id == t.id, GamePoint.deleted_at.is_(None))
        .order_by(PointTaskPool.id)
    ).all()
    return {
        "lifecycle": t.lifecycle, "presentation": t.presentation,
        "id": t.id, "title": t.title, "description": t.description, "task_type": t.task_type,
        "reward_coins": t.reward_coins, "is_active": t.is_active, "created_at": t.created_at,
        "repeat_rule": ({"cooldown_days": rule.cooldown_seconds / 86400,
                         "max_completions_per_day": rule.max_completions_per_day} if rule else None),
        "questions": _questions_view(db, t.id),
        "game_points": [{"id": p[0], "name": p[1], "office_id": p[2], "zone_name": p[3], "link_active": p[4],
                         "route_step": i + 1 if t.task_type == "route" else None}
                        for i, p in enumerate(points)],
        "assignments_count": assignments_count(db, t.id),
    }


def list_tasks(db: Session, task_type: str | None, is_active: bool | None, q: str | None) -> list[dict]:
    conds = [Task.deleted_at.is_(None)]
    if task_type:
        conds.append(Task.task_type == task_type)
    if is_active is not None:
        conds.append(Task.is_active.is_(is_active))
    if q:
        conds.append(Task.title.ilike(f"%{q}%"))
    return [task_view(db, t) for t in db.execute(select(Task).where(*conds).order_by(Task.id)).scalars()]


def get_task(db: Session, task_id: int, *, lock: bool = False) -> Task:
    stmt = select(Task).where(Task.id == task_id, Task.deleted_at.is_(None))
    if lock:
        stmt = stmt.with_for_update().execution_options(populate_existing=True)
    t = db.scalar(stmt)
    if t is None:
        raise AppError(404, "TASK_NOT_FOUND", "Задание не найдено")
    return t


def _validate_questions(task_type: str, questions: list[dict[str, Any]]) -> None:
    if task_type == "route":
        if questions:
            raise AppError(400, "INVALID_TASK", "У маршрута нет вопросов: шаги задаются точками")
        return
    if not questions:
        raise AppError(400, "INVALID_TASK", "Нужен хотя бы один вопрос")
    if task_type == "blitz" and len(questions) != 3:
        raise AppError(400, "INVALID_BLITZ", "Для блица нужны три вопроса")
    if task_type == "question" and len(questions) != 1:
        raise AppError(400, "INVALID_TASK", "Обычный вопрос содержит ровно один вопрос")
    for i, q in enumerate(questions, start=1):
        opts = q.get("options", [])
        if len(opts) < 2:
            raise AppError(400, "INVALID_TASK", "У вопроса должно быть не менее двух вариантов", {"question": i})
        if sum(1 for o in opts if o.get("is_correct")) != 1:
            raise AppError(400, "INVALID_TASK", "У вопроса должен быть ровно один правильный вариант", {"question": i})


def _write_questions(db: Session, task_id: int, questions: list[dict[str, Any]]) -> None:
    db.execute(delete(Question).where(Question.task_id == task_id))
    for qpos, q in enumerate(questions, start=1):
        row = Question(task_id=task_id, text=q["text"], question_type=q.get("question_type") or "single_choice",
                       position=qpos)
        db.add(row)
        db.flush()
        for opos, o in enumerate(q["options"], start=1):
            db.add(QuestionOption(question_id=row.id, text=o["text"], is_correct=bool(o.get("is_correct")),
                                  position=opos))
    db.flush()


def _write_rule(db: Session, task_id: int, rule: dict[str, Any] | None) -> None:
    existing = db.execute(select(ContentRepeatRule).where(ContentRepeatRule.task_id == task_id)).scalar_one_or_none()
    if rule is None:
        if existing is not None:
            db.delete(existing)
        return
    seconds = int(round(float(rule["cooldown_days"]) * 86400))
    if existing is None:
        existing = ContentRepeatRule(task_id=task_id)
        db.add(existing)
    existing.cooldown_seconds = seconds
    existing.max_completions_per_day = rule.get("max_completions_per_day")


def _validate_reward(task_type: str, reward: int) -> None:
    # ТЗ v4: специальные задания администратора — от 5 до 30 коинов.
    if task_type == "other" and not (SPECIAL_MIN_REWARD <= reward <= SPECIAL_MAX_REWARD):
        raise AppError(400, "INVALID_TASK", "Награда специального задания — от 5 до 30 коинов",
                       {"min": SPECIAL_MIN_REWARD, "max": SPECIAL_MAX_REWARD})


def create_task(db: Session, admin: User, data: dict[str, Any]) -> Task:
    lifecycle = data.get("lifecycle") or ("published" if data.get("is_active", True) else "disabled")
    if lifecycle != "draft" or data.get("questions"):
        _validate_questions(data["task_type"], data.get("questions") or [])
    _validate_reward(data["task_type"], data.get("reward_coins") or 0)
    t = Task(title=data["title"], description=data.get("description"), task_type=data["task_type"],
             reward_coins=data.get("reward_coins") or 0, is_active=lifecycle == "published",
             lifecycle=lifecycle, presentation=data.get("presentation"))
    if t.is_active and (data.get("lifecycle") or t.presentation):
        validate_publication(db, t, data.get("questions") or [])
    db.add(t)
    db.flush()
    _write_questions(db, t.id, data.get("questions") or [])
    if "repeat_rule" in data:
        _write_rule(db, t.id, data["repeat_rule"])
    audit_service.log(db, admin.id, "task_created", "task", t.id,
                      {"title": t.title, "task_type": t.task_type, "reward_coins": t.reward_coins})
    db.commit()
    db.refresh(t)
    return t


def validate_publication(db, task, questions):
    _validate_questions(task.task_type, questions)
    stages = (task.presentation or {}).get("stages", [])
    if task.task_type == "route":
        points = db.scalars(select(PointTaskPool.game_point_id).join(GamePoint)
                            .where(PointTaskPool.task_id == task.id, PointTaskPool.is_active,
                                   GamePoint.is_active)).all() if task.id else []
        if len(points) != 3 or len(stages) != 3:
            raise AppError(400, "INVALID_ROUTE", "Нужны три точки, подсказки и инструкции")
    elif stages:
        raise AppError(400, "INVALID_STAGES", "Этапы допустимы только для маршрута")


def update_task(db: Session, admin: User, task_id: int, data: dict[str, Any]) -> Task:
    t = get_task(db, task_id, lock=True)
    before = task_view(db, t)
    for field in ("title", "task_type", "is_active"):
        if field in data and data[field] is None:
            raise AppError(422, "INVALID_TASK", f"Поле {field} не может быть пустым")
    if "presentation" in data:
        t.presentation = data["presentation"]
    previous = t.lifecycle
    if data.get("lifecycle"):
        t.lifecycle = data["lifecycle"]
        data["is_active"] = t.lifecycle == "published"
    elif "is_active" in data:
        t.lifecycle = "published" if data["is_active"] else "disabled"
    for f in ("title", "description", "task_type", "reward_coins", "is_active"):
        if f in data:
            setattr(t, f, data[f] if f != "reward_coins" else (data[f] or 0))
    if "questions" in data:
        if t.lifecycle != "draft" or data["questions"]:
            _validate_questions(t.task_type, data["questions"] or [])
        _write_questions(db, t.id, data["questions"] or [])
    db.flush()
    questions = _questions_view(db, t.id)
    if t.is_active:
        if t.task_type != "route" or t.presentation:
            validate_publication(db, t, questions)
        else:
            _validate_questions(t.task_type, questions)
            has_route = len(before["game_points"]) >= 2 and all(
                p["link_active"] and db.get(GamePoint, p["id"]).is_active for p in before["game_points"])
            if not has_route and (before["task_type"] != "route" or previous != "published"):
                raise AppError(400, "INVALID_ROUTE", "Перед публикацией задайте не менее двух активных точек")
    elif questions:
        _validate_questions(t.task_type, questions)
    if t.is_active and previous != "published":
        active_start = db.scalar(select(GamePoint.id).join(PointTaskPool).join(Office).where(
            PointTaskPool.task_id == t.id, PointTaskPool.is_active, GamePoint.is_active,
            GamePoint.deleted_at.is_(None), Office.is_active).limit(1))
        if active_start is None:
            raise AppError(400, "NO_ACTIVE_START_POINT", "Перед публикацией привяжите активную стартовую точку")
    _validate_reward(t.task_type, t.reward_coins)
    if "repeat_rule" in data:
        _write_rule(db, t.id, data["repeat_rule"])
    db.flush()
    after = task_view(db, t)
    changes = {key: {"from": before[key], "to": after[key]} for key in (
        "title", "description", "task_type", "reward_coins", "is_active", "lifecycle",
        "presentation", "questions", "repeat_rule") if before[key] != after[key]}
    audit_service.log(db, admin.id, "task_updated", "task", t.id, changes)
    db.commit()
    db.refresh(t)
    return t


def delete_task(db: Session, admin: User, task_id: int) -> None:
    t = get_task(db, task_id, lock=True)
    t.deleted_at = utcnow()
    t.deleted_by = admin.id
    t.is_active = False
    audit_service.log(db, admin.id, "task_deleted", "task", t.id, {"title": t.title})
    db.commit()


def link_task(db: Session, admin: User, task_id: int, data: dict[str, Any]) -> list[int]:
    """Привязка задания к точкам: явный список, все точки офиса и/или зоны."""
    t = get_task(db, task_id, lock=True)
    if t.task_type == "route":
        raise AppError(400, "ROUTE_USE_ROUTE_POINTS", "Для маршрута используйте PUT /admin/tasks/{id}/route-points")
    conds = []
    if data.get("game_point_ids"):
        conds.append(GamePoint.id.in_(data["game_point_ids"]))
    if data.get("office_id"):
        conds.append(GamePoint.office_id == data["office_id"])
    if data.get("zone_name"):
        conds.append(GamePoint.zone_name == data["zone_name"])
    if not conds:
        raise AppError(400, "EMPTY_SELECTION", "Укажите game_point_ids, office_id и/или zone_name")
    point_ids = list(db.execute(select(GamePoint.id).where(*conds, GamePoint.deleted_at.is_(None))
                               .order_by(GamePoint.id).with_for_update(read=True)).scalars())
    if not point_ids:
        raise AppError(404, "GAME_POINT_NOT_FOUND", "Подходящие игровые точки не найдены")
    existing = {r.game_point_id: r for r in db.execute(
        select(PointTaskPool).where(PointTaskPool.task_id == t.id)).scalars()}
    for pid in point_ids:
        if pid in existing:
            existing[pid].is_active = True
        else:
            db.add(PointTaskPool(game_point_id=pid, task_id=t.id, is_active=True))
    audit_service.log(db, admin.id, "task_linked", "task", t.id, {"game_point_ids": point_ids})
    db.commit()
    return point_ids


def unlink_task(db: Session, admin: User, task_id: int, point_id: int) -> None:
    if get_task(db, task_id, lock=True).task_type == "route":
        raise AppError(409, "ROUTE_USE_ROUTE_POINTS", "Обновите маршрут целиком")
    row = db.execute(select(PointTaskPool).where(PointTaskPool.task_id == task_id,
                                                 PointTaskPool.game_point_id == point_id)).scalar_one_or_none()
    if row is None:
        raise AppError(404, "LINK_NOT_FOUND", "Задание не привязано к этой точке")
    db.delete(row)
    audit_service.log(db, admin.id, "task_unlinked", "task", task_id, {"game_point_id": point_id})
    db.commit()


def set_route_points(db: Session, admin: User, task_id: int, point_ids: list[int]) -> None:
    """Порядок шагов маршрута = порядок point_task_pool.id, поэтому связи пересоздаются."""
    t = get_task(db, task_id, lock=True)
    if t.task_type != "route":
        raise AppError(400, "NOT_A_ROUTE", "Задание не является маршрутом")
    if t.is_active and t.presentation and len(point_ids) != 3:
        raise AppError(400, "INVALID_ROUTE", "Укажите три точки")
    if len(point_ids) < 2 or len(set(point_ids)) != len(point_ids):
        raise AppError(400, "INVALID_ROUTE", "Маршрут — не менее двух разных точек")
    found = set(db.execute(select(GamePoint.id).where(GamePoint.id.in_(point_ids), GamePoint.deleted_at.is_(None))
                                .order_by(GamePoint.id).with_for_update(read=True)).scalars())
    if found != set(point_ids):
        raise AppError(404, "GAME_POINT_NOT_FOUND", "Точки не найдены", {"missing": sorted(set(point_ids) - found)})
    if t.is_active:
        inactive = db.scalar(select(GamePoint.id).where(GamePoint.id.in_(point_ids), ~GamePoint.is_active).limit(1))
        if inactive is not None:
            raise AppError(400, "INVALID_ROUTE", "В опубликованном маршруте нужны активные точки")
    previous_ids = list(db.scalars(select(PointTaskPool.game_point_id)
                                  .where(PointTaskPool.task_id == t.id).order_by(PointTaskPool.id)))
    db.execute(delete(PointTaskPool).where(PointTaskPool.task_id == t.id))
    db.flush()
    for pid in point_ids:
        db.add(PointTaskPool(game_point_id=pid, task_id=t.id, is_active=True))
        db.flush()
    audit_service.log(db, admin.id, "route_points_set", "task", t.id, {"game_point_ids": {"from": previous_ids, "to": point_ids}})
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "CONFLICT", "Не удалось сохранить маршрут")
