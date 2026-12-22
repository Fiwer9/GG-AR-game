"""Игровая система: игровые точки, назначение заданий, вопросы, блиц, маршруты.

Хранение без изменения схемы БД:
- TaskAssignment — назначенное задание (срок — до конца текущего дня офиса).
- TaskCompletion создаётся сразу при назначении (status=in_progress) и хранит
  в JSONB `answers` служебное состояние:
    game_point_id      — точка, на которой выдано задание;
    question_order     — порядок вопросов;
    option_order       — зафиксированный порядок вариантов {question_id: [option_id...]};
    route              — {"point_ids": [...], "completed_point_ids": [...]} (RouteProgress);
    submitted/results  — ответы пользователя и их проверка;
    coins_awarded / bonus_awarded — фактически начисленные коины.
- Маршрут — Task(task_type='route'), привязанный через PointTaskPool к нескольким
  точкам; порядок шагов = порядок PointTaskPool.id. Маршрут назначается при
  сканировании первой точки, этот скан засчитывается как первый шаг.

Решения MVP по открытым вопросам:
- «Первое успешное игровое действие дня» = первое задание/шаг маршрута дня,
  за который положена награда (правильный ответ или пройденная точка).
  Бонус +5 входит в дневной лимит 60.
- При превышении лимита начисляется остаток лимита (частичное начисление).
- Незавершённый маршрут после полуночи не продолжается (истекает вместе с днём).
- План создаётся после отметки входа в офис.
- Награды и периоды неповтора берутся из настроек администратора
  (settings_service); Task.reward_coins > 0 переопределяет основную награду задания.
- Тип 'other' — специальное задание администратора: проверяется как вопросы,
  все ответы должны быть правильными, награда = reward_coins (ТЗ v4: 5–30 коинов).
"""
import random
from datetime import datetime, timedelta
from typing import Any
from types import SimpleNamespace

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import game_config as gc
from app.core.config import settings
from app.core.errors import (
    ASSIGNMENT_ALREADY_COMPLETED,
    ASSIGNMENT_EXPIRED,
    GAME_POINT_UNAVAILABLE,
    INVALID_QR_CODE,
    INVALID_ROUTE_STEP,
    AppError,
)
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
)
from app.services import coin_service, daily_activity_service, game_calendar, settings_service
from app.services.locks import lock_user
from app.utils.time import utcnow

_rng = random.SystemRandom()
GAME_TYPES = ("question", "blitz", "route", "other")


# ---------------------------------------------------------------- helpers

def _get_point_by_qr(db: Session, qr_code: str) -> GamePoint:
    point = db.execute(select(GamePoint).where(GamePoint.qr_code == qr_code.strip(), GamePoint.deleted_at.is_(None))
                       .with_for_update(read=True)).scalar_one_or_none()
    if point is None:
        raise AppError(400, INVALID_QR_CODE, "Игровой QR-код неизвестен")
    office = db.get(Office, point.office_id)
    if not point.is_active or office is None or not office.is_active:
        raise AppError(409, GAME_POINT_UNAVAILABLE, "Игровая точка неактивна")
    return point


def _route_point_ids(db: Session, task_id: int) -> list[int]:
    return list(db.execute(
        select(PointTaskPool.game_point_id)
        .join(GamePoint, GamePoint.id == PointTaskPool.game_point_id)
        .where(
            PointTaskPool.task_id == task_id,
            PointTaskPool.is_active.is_(True),
            GamePoint.is_active.is_(True),
        )
        .order_by(PointTaskPool.id)
    ).scalars().all())


def _questions(db: Session, task_id: int) -> list[Question]:
    return list(db.execute(
        select(Question).where(Question.task_id == task_id).order_by(Question.position, Question.id)
    ).scalars().all())


def _options(db: Session, question_ids: list[int]) -> dict[int, list[QuestionOption]]:
    result: dict[int, list[QuestionOption]] = {qid: [] for qid in question_ids}
    if not question_ids:
        return result
    rows = db.execute(
        select(QuestionOption)
        .where(QuestionOption.question_id.in_(question_ids))
        .order_by(QuestionOption.position, QuestionOption.id)
    ).scalars().all()
    for opt in rows:
        result[opt.question_id].append(opt)
    return result


def _state(completion: TaskCompletion) -> dict[str, Any]:
    return dict(completion.answers or {})


def _save_state(completion: TaskCompletion, state: dict[str, Any]) -> None:
    # Присваиваем новый объект, чтобы SQLAlchemy зафиксировал изменение JSONB.
    completion.answers = dict(state)


def _frozen_task(completion):
    return SimpleNamespace(**completion.answers["snapshot"]["task"])


def _frozen_options(completion, question_ids):
    ids = set(question_ids)
    return {q["id"]: [SimpleNamespace(question_id=q["id"], **option) for option in q["options"]]
            for q in completion.answers["snapshot"]["questions"] if q["id"] in ids}


def _frozen_rewards(completion):
    return settings_service.RewardSettings.model_validate(completion.answers["snapshot"]["rewards"])


def _load(db: Session, assignment_id: int, user_id: int) -> tuple[TaskAssignment, TaskCompletion, SimpleNamespace]:
    assignment = db.get(TaskAssignment, assignment_id)
    if assignment is None or assignment.user_id != user_id:
        raise AppError(404, "ASSIGNMENT_NOT_FOUND", "Задание не найдено")
    completion = db.execute(
        select(TaskCompletion).where(TaskCompletion.assignment_id == assignment.id)
    ).scalar_one()
    task = _frozen_task(completion)
    return assignment, completion, task


def _expire_if_needed(assignment: TaskAssignment, completion: TaskCompletion, now: datetime) -> bool:
    if assignment.status in ("assigned", "in_progress") and assignment.expires_at and assignment.expires_at <= now:
        assignment.status = "expired"
        completion.status = "failed"
        return True
    return False


def _ensure_active(assignment: TaskAssignment, completion: TaskCompletion) -> None:
    if assignment.status == "completed":
        raise AppError(409, ASSIGNMENT_ALREADY_COMPLETED, "Задание уже завершено, повторная награда не выдаётся")
    if _expire_if_needed(assignment, completion, utcnow()) or assignment.status == "expired":
        raise AppError(409, ASSIGNMENT_EXPIRED, "Срок выполнения задания истёк")


def _today_assignments(db: Session, user_id: int) -> list[tuple[TaskAssignment, TaskCompletion]]:
    office, _, (start, end) = game_calendar.game_day(db, user_id, utcnow())
    rows = db.execute(
        select(TaskAssignment, TaskCompletion)
        .join(TaskCompletion, TaskCompletion.assignment_id == TaskAssignment.id)
        .where(
            TaskAssignment.user_id == user_id,
            TaskAssignment.assigned_at >= start,
            TaskAssignment.assigned_at < end,
        )
        .order_by(TaskAssignment.assigned_at, TaskAssignment.id)
    ).all()
    if office:
        point_offices = dict(db.execute(select(GamePoint.id, GamePoint.office_id).where(
            GamePoint.id.in_({c.answers.get("game_point_id") for _, c in rows
                              if c.answers.get("game_point_id") is not None})
        )).all())
        rows = [(a, c) for a, c in rows if point_offices.get(c.answers.get("game_point_id")) == office.id]
    return [(a, c) for a, c in rows]


def _award(
    db: Session,
    user_id: int,
    amount: int,
    *,
    reason: str,
    source_type: str,
    source_id: int,
    key: str,
) -> int:
    return coin_service.credit(
        db,
        user_id,
        amount,
        reason=reason,
        source_type=source_type,
        source_id=source_id,
        idempotency_key=key,
        apply_daily_limit=True,
    ).credited


def _first_action_bonus(db: Session, user_id: int, assignment_id: int, amount: int) -> int:
    key = f"first_action:{user_id}:{game_calendar.game_day(db, user_id, utcnow())[1].isoformat()}"
    if coin_service.find_by_key(db, key) is not None:
        return 0
    return _award(
        db,
        user_id,
        amount,
        reason="Бонус за первое игровое действие дня",
        source_type=gc.SOURCE_FIRST_ACTION,
        source_id=assignment_id,
        key=key,
    )


# ---------------------------------------------------------------- assignment

def _cooldown_seconds(task: Task, rule: ContentRepeatRule | None, cooldown_days: dict[str, int]) -> int:
    if rule is not None:
        return rule.cooldown_seconds
    return int(cooldown_days.get(task.task_type, 30)) * 86400


def _task_candidates(db: Session, user_id: int, point: GamePoint) -> list[Task]:
    query = (
        select(Task, ContentRepeatRule)
        .join(PointTaskPool, PointTaskPool.task_id == Task.id)
        .outerjoin(ContentRepeatRule, ContentRepeatRule.task_id == Task.id)
        .where(
            PointTaskPool.game_point_id == point.id,
            PointTaskPool.is_active.is_(True),
            Task.is_active.is_(True),
            Task.deleted_at.is_(None),
            Task.task_type.in_(GAME_TYPES),
        )
    ).order_by(Task.id)
    query = query.with_for_update(of=Task, read=True).execution_options(populate_existing=True)
    candidates = db.execute(query).all()
    if not candidates:
        return []
    ids = [task.id for task, _ in candidates]
    fresh_rules = {rule.task_id: rule for rule in db.scalars(select(ContentRepeatRule)
                   .where(ContentRepeatRule.task_id.in_(ids)).execution_options(populate_existing=True))}
    candidates = [(task, fresh_rules.get(task.id)) for task, _ in candidates]

    now = utcnow()
    cooldown_days = settings_service.get(db).cooldown_days.model_dump()
    task_ids = [t.id for t, _ in candidates]
    max_cd = max(_cooldown_seconds(t, r, cooldown_days) for t, r in candidates)
    last_assigned = dict(db.execute(
        select(TaskAssignment.task_id, func.max(TaskAssignment.assigned_at))
        .where(
            TaskAssignment.user_id == user_id,
            TaskAssignment.task_id.in_(task_ids),
            TaskAssignment.assigned_at >= now - timedelta(seconds=max(max_cd, 86400)),
        )
        .group_by(TaskAssignment.task_id)
    ).all())
    _, _, (start, end) = game_calendar.game_day(db, user_id, now)
    today_counts = dict(db.execute(
        select(TaskAssignment.task_id, func.count(TaskAssignment.id))
        .where(
            TaskAssignment.user_id == user_id,
            TaskAssignment.task_id.in_(task_ids),
            TaskAssignment.assigned_at >= start,
            TaskAssignment.assigned_at < end,
        )
        .group_by(TaskAssignment.task_id)
    ).all())

    available: list[Task] = []
    reserve: list[Task] = []
    for task, rule in candidates:
        if not db.scalar(select(PointTaskPool.id).where(
                PointTaskPool.task_id == task.id, PointTaskPool.game_point_id == point.id,
                PointTaskPool.is_active).limit(1)):
            continue
        last = last_assigned.get(task.id)
        if rule is not None and rule.max_completions_per_day and today_counts.get(task.id, 0) >= rule.max_completions_per_day:
            continue
        if task.task_type == "route":
            route = _route_point_ids(db, task.id)
            if len(route) < 2 or (task.presentation and len(route) != 3) or route[0] != point.id:
                continue  # маршрут стартует только с первой точки
        elif not _questions(db, task.id):
            continue  # задание без вопросов выдавать нельзя
        if today_counts.get(task.id, 0):
            continue
        reserve.append(task)
        if last is None or now - last >= timedelta(seconds=_cooldown_seconds(task, rule, cooldown_days)):
            available.append(task)
    saved = {task.id for task in available}
    fallback = [task for task in reserve if task.id not in saved]
    _rng.shuffle(available)
    _rng.shuffle(fallback)
    return available + fallback


def _create_assignment(db: Session, user_id: int, point: GamePoint, task: Task) -> tuple[TaskAssignment, TaskCompletion]:
    now = utcnow()
    _, day, (_, day_end) = game_calendar.game_day(db, user_id, now)
    assignment = TaskAssignment(
        user_id=user_id,
        task_id=task.id,
        assigned_at=now,
        expires_at=day_end,
        status="assigned",
    )
    db.add(assignment)
    db.flush()

    snapshot = {
        "task": {key: getattr(task, key) for key in (
            "id", "title", "description", "task_type", "presentation", "reward_coins")},
        "rewards": settings_service.get(db).rewards.model_dump(),
        "questions": [],
    }
    state: dict[str, Any] = {"game_point_id": point.id, "local_date": day.isoformat(), "opened": False,
                             "snapshot": snapshot}
    if task.task_type == "route":
        state["route"] = {"point_ids": _route_point_ids(db, task.id), "completed_point_ids": []}
    else:
        questions = _questions(db, task.id)
        if task.task_type == "question":
            questions = questions[:1]
        elif task.task_type == "blitz":
            questions = questions[: gc.BLITZ_QUESTIONS_COUNT]
        opts = _options(db, [q.id for q in questions])
        snapshot["questions"] = [
            {"id": q.id, "text": q.text, "question_type": q.question_type,
             "options": [{"id": o.id, "text": o.text, "is_correct": o.is_correct}
                         for o in opts.get(q.id, [])]} for q in questions
        ]
        order: dict[str, list[int]] = {}
        for q in questions:
            ids = [o.id for o in opts[q.id]]
            _rng.shuffle(ids)
            order[str(q.id)] = ids
        state["question_order"] = [q.id for q in questions]
        state["option_order"] = order

    completion = TaskCompletion(
        assignment_id=assignment.id,
        started_at=now,
        status="in_progress",
        score=0,
        answers=state,
    )
    db.add(completion)
    db.flush()
    return assignment, completion


DAILY_TASK_COUNT = 4


def _daily_plan(db, user_id, *, can_play):
    lock_user(db, user_id)
    now = utcnow()
    pending = db.execute(select(TaskAssignment, TaskCompletion).join(TaskCompletion).where(
        TaskAssignment.user_id == user_id, TaskAssignment.status.in_(("assigned", "in_progress")),
        TaskAssignment.expires_at <= now)).all()
    for assignment, completion in pending:
        _expire_if_needed(assignment, completion, now)
    rows = _today_assignments(db, user_id)
    office, _, _ = game_calendar.game_day(db, user_id, now)
    if can_play and office and office.is_active and len(rows) < DAILY_TASK_COUNT:
        assigned = {c.answers.get("game_point_id") for _, c in rows}
        points = list(db.scalars(select(GamePoint).where(GamePoint.office_id == office.id, GamePoint.is_active,
                        GamePoint.deleted_at.is_(None)).order_by(GamePoint.id).with_for_update(read=True)))
        choices = {point.id: _task_candidates(db, user_id, point)
                   for point in points if point.id not in assigned}
        selected = {}

        def claim(point_id, tried):
            for task in choices[point_id]:
                if task.id in tried:
                    continue
                tried.add(task.id)
                previous = selected.get(task.id)
                if previous is None or claim(previous[0], tried):
                    selected[task.id] = (point_id, task)
                    return True
            return False

        for point in points:
            if point.id in choices:
                claim(point.id, set())
            if len(rows) + len(selected) >= DAILY_TASK_COUNT:
                break
        by_id = {point.id: point for point in points}
        for point_id, task in sorted(selected.values(), key=lambda item: item[0]):
            rows.append(_create_assignment(db, user_id, by_id[point_id], task))
    return rows


def scan_game_point(db: Session, user_id: int, qr_code: str) -> dict[str, Any]:
    lock_user(db, user_id)
    point = _get_point_by_qr(db, qr_code)
    office, _, _ = game_calendar.game_day(db, user_id, utcnow())
    if not office or point.office_id != office.id:
        raise AppError(409, GAME_POINT_UNAVAILABLE, "Точка относится к другому игровому офису")

    for assignment, completion in _daily_plan(db, user_id, can_play=True):
        state = _state(completion)
        if state.get("game_point_id") != point.id:
            continue
        step = None
        first_scan = not state.get("opened", True)
        if first_scan:
            state["opened"] = True
            _save_state(completion, state)
            if state.get("route") and not state["route"]["completed_point_ids"]:
                step = _process_route_step(db, user_id, assignment, completion, point)
        db.commit()
        return {"status": "assigned" if first_scan else "existing",
                "assignment": build_assignment_view(db, assignment, completion), "route_step": step}
    db.commit()
    return {"status": "no_task_available", "assignment": None, "route_step": None}


# ---------------------------------------------------------------- question / blitz

def submit_assignment_answer(
    db: Session, user_id: int, assignment_id: int, question_id: int, option_id: int, request_key: str | None = None
) -> dict[str, Any]:
    """Принимает один ответ. Для блица вопросы доступны строго по порядку.

    Состояние хранится в TaskCompletion.answers (JSONB), поэтому миграция БД
    не требуется. Один ключ соответствует одной попытке. Финальный ответ
    закрепляется за вопросом до конца назначения.
    """
    lock_user(db, user_id)
    assignment, completion, task = _load(db, assignment_id, user_id)
    if task.task_type == "route":
        raise AppError(400, "ROUTE_REQUIRES_SCAN", "Маршрут проходится сканированием точек")
    if task.task_type not in ("question", "blitz", "other"):
        raise AppError(400, "UNSUPPORTED_TASK_TYPE", "Для этого типа задания отправка ответа по одному вопросу не поддерживается")

    state = _state(completion)
    if state.get("opened") is False:
        raise AppError(409, "SCAN_START_POINT_REQUIRED", "Отсканируйте стартовую точку задания")
    question_ids: list[int] = state.get("question_order", [])
    option_order: dict[str, list[int]] = state.get("option_order", {})
    if question_id not in question_ids:
        raise AppError(400, "INVALID_ANSWER", "Вопрос не относится к заданию", {"question_id": question_id})
    if option_id not in option_order.get(str(question_id), []):
        raise AppError(400, "INVALID_ANSWER", "Вариант ответа не относится к вопросу", {
            "question_id": question_id, "option_id": option_id,
        })

    submitted: dict[str, int] = dict(state.get("submitted", {}))
    results: dict[str, bool] = dict(state.get("results", {}))

    qkey = str(question_id)
    attempts = dict(state.get("question_attempts", {}))
    previous_options = attempts.get(qkey, [])
    receipts = dict(state.get("answer_receipts", {}))
    receipt = receipts.get(request_key) if request_key else None
    if receipt and (receipt["question_id"], receipt["option_id"]) != (question_id, option_id):
        raise AppError(409, "IDEMPOTENCY_KEY_CONFLICT", "Ключ уже использован для другого ответа")

    def response(*, is_correct, correct_id, remaining, awarded=0, bonus=0, requested=0, replayed=False):
        view = build_assignment_view(db, assignment, completion)
        finished_answers = completion.answers.get("submitted", {})
        index = next((i for i, qid in enumerate(question_ids) if str(qid) not in finished_answers),
                     len(question_ids))
        next_question = next((q for q in view["questions"] if index < len(question_ids)
                              and q["id"] == question_ids[index]), None)
        return {
            "assignment_id": assignment.id,
            "question_id": question_id,
            "is_correct": is_correct,
            "correct_option_id": correct_id,
            "selected_option_id": option_id if remaining == 0 else None,
            "attempts_remaining": remaining,
            "coins_awarded": awarded,
            "bonus_awarded": bonus,
            "daily_limit_reached": awarded < requested,
            "already_submitted": replayed,
            "current_question_index": index,
            "total_questions": len(question_ids),
            "completed": assignment.status == "completed",
            "next_question": next_question,
            "balance": coin_service.get_or_create_wallet(db, user_id).balance,
            "assignment": view,
        }

    if receipt:
        return response(is_correct=receipt["is_correct"], correct_id=receipt["correct_option_id"],
                        remaining=receipt["attempts_remaining"], replayed=True)
    if qkey in submitted:
        if submitted[qkey] != option_id:
            raise AppError(409, "QUESTION_ALREADY_ANSWERED", "На этот вопрос уже дан ответ")
        correct_id = next((o.id for o in _frozen_options(completion, [question_id]).get(question_id, [])
                           if o.is_correct), None)
        return response(is_correct=bool(results[qkey]), correct_id=correct_id, remaining=0, replayed=True)
    if not request_key and option_id in previous_options:
        return response(is_correct=False, correct_id=None, remaining=1, replayed=True)

    try:
        _ensure_active(assignment, completion)
    except AppError:
        db.commit()
        raise

    # Не даём перескочить вопрос в блице (и в любом многовопросном задании).
    current_index = next((i for i, qid in enumerate(question_ids) if str(qid) not in submitted), len(question_ids))
    if current_index >= len(question_ids) or question_ids[current_index] != question_id:
        expected = question_ids[current_index] if current_index < len(question_ids) else None
        raise AppError(409, "QUESTION_OUT_OF_ORDER", "Сначала ответьте на текущий вопрос", {
            "expected_question_id": expected,
            "current_question_index": current_index,
        })

    options = _frozen_options(completion, [question_id]).get(question_id, [])
    correct_option_id = next((o.id for o in options if o.is_correct), None)
    if correct_option_id is None:
        raise AppError(409, "QUESTION_CONFIGURATION_ERROR", "У вопроса не настроен правильный вариант ответа")
    is_correct = option_id == correct_option_id
    previous_options = [*previous_options, option_id]
    attempts[qkey] = previous_options
    state["question_attempts"] = attempts
    assignment.status = "in_progress"
    remaining = 0 if is_correct else max(0, 2 - len(previous_options))
    exposed_correct = None if remaining else correct_option_id
    if request_key:
        receipts[request_key] = {"question_id": question_id, "option_id": option_id,
                                 "is_correct": is_correct, "correct_option_id": exposed_correct,
                                 "attempts_remaining": remaining}
        state["answer_receipts"] = receipts
    if remaining:
        _save_state(completion, state)
        db.commit()
        return response(is_correct=False, correct_id=None, remaining=remaining)

    submitted[qkey] = option_id
    results[qkey] = is_correct
    state["submitted"] = submitted
    state["results"] = results

    rewards = _frozen_rewards(completion)
    coins_awarded = 0
    bonus_awarded = 0
    reward_requested_this_answer = 0
    if is_correct and task.task_type != "other":
        amount = (task.reward_coins or rewards.blitz_per_correct) if task.task_type == "blitz" else (task.reward_coins or rewards.question)
        reward_requested_this_answer = amount
        coins_awarded = _award(
            db, user_id, amount,
            reason=f"Задание «{task.title}»: вопрос {current_index + 1}",
            source_type=gc.SOURCE_TASK,
            source_id=assignment.id,
            key=f"task:{assignment.id}:question:{question_id}",
        )
        bonus_awarded = _first_action_bonus(db, user_id, assignment.id, rewards.daily_first_action)

    all_answered = len(submitted) == len(question_ids)
    if all_answered and task.task_type == "other" and all(results.values()):
        reward_requested_this_answer = task.reward_coins
        coins_awarded = _award(db, user_id, task.reward_coins, reason=f"Задание «{task.title}»",
                               source_type=gc.SOURCE_TASK, source_id=assignment.id, key=f"task:{assignment.id}")
        bonus_awarded = _first_action_bonus(db, user_id, assignment.id, rewards.daily_first_action)
    if all_answered:
        correct_count = sum(bool(value) for value in results.values())
        all_correct = correct_count == len(question_ids)
        if task.task_type == "blitz" and all_correct:
            all_correct_reward = rewards.blitz_all_correct_bonus
            all_correct_credited = _award(
                db, user_id, all_correct_reward,
                reason=f"Бонус за все правильные ответы в блице «{task.title}»",
                source_type=gc.SOURCE_TASK,
                source_id=assignment.id,
                key=f"task:{assignment.id}:blitz_all_correct_bonus",
            )
            coins_awarded += all_correct_credited
            reward_requested_this_answer += all_correct_reward
        assignment.status = "completed"
        completion.status = "completed" if (all_correct if task.task_type == "other" else correct_count > 0) else "failed"
        completion.completed_at = utcnow()
        completion.score = correct_count
        if completion.status == "completed":
            daily_activity_service.bump(db, user_id, game_calendar.game_day(db, user_id, utcnow())[1], tasks_completed=1)

    state["coins_awarded"] = int(state.get("coins_awarded", 0)) + coins_awarded
    state["bonus_awarded"] = int(state.get("bonus_awarded", 0)) + bonus_awarded
    state["reward_requested"] = int(state.get("reward_requested", 0)) + reward_requested_this_answer
    _save_state(completion, state)
    db.commit()

    return response(is_correct=is_correct, correct_id=correct_option_id, remaining=0,
                    awarded=coins_awarded, bonus=bonus_awarded, requested=reward_requested_this_answer)


def complete_assignment(db: Session, user_id: int, assignment_id: int, answers: list[dict[str, int]]) -> dict[str, Any]:
    lock_user(db, user_id)
    assignment, completion, task = _load(db, assignment_id, user_id)
    if task.task_type == "route":
        raise AppError(400, "ROUTE_REQUIRES_SCAN", "Маршрут проходится сканированием точек: POST /game-routes/{id}/scan")
    try:
        _ensure_active(assignment, completion)
    except AppError:
        db.commit()  # фиксируем перевод в expired
        raise

    state = _state(completion)
    if state.get("opened") is False:
        raise AppError(409, "SCAN_START_POINT_REQUIRED", "Отсканируйте стартовую точку задания")
    if state.get("submitted") or state.get("question_attempts"):
        raise AppError(409, "ASSIGNMENT_ALREADY_IN_PROGRESS", "Ответы уже отправляются по одному вопросу; продолжайте через POST /game/assignments/{assignment_id}/answers")
    question_ids: list[int] = state.get("question_order", [])
    option_order: dict[str, list[int]] = state.get("option_order", {})

    submitted: dict[int, int] = {}
    for item in answers:
        qid, oid = int(item["question_id"]), int(item["option_id"])
        if qid not in question_ids:
            raise AppError(400, "INVALID_ANSWER", "Вопрос не относится к заданию", {"question_id": qid})
        if oid not in option_order.get(str(qid), []):
            raise AppError(400, "INVALID_ANSWER", "Вариант ответа не относится к вопросу",
                           {"question_id": qid, "option_id": oid})
        if qid in submitted:
            raise AppError(400, "DUPLICATE_QUESTION_ANSWER", "В запросе нельзя отправлять несколько ответов на один вопрос",
                           {"question_id": qid})
        submitted[qid] = oid

    correct_ids = {
        o.question_id: o.id
        for opts in _frozen_options(completion, question_ids).values()
        for o in opts
        if o.is_correct
    }
    results = {qid: submitted.get(qid) is not None and correct_ids.get(qid) == submitted.get(qid) for qid in question_ids}
    correct = sum(results.values())
    all_correct = bool(question_ids) and correct == len(question_ids)

    rewards = _frozen_rewards(completion)
    # Task.reward_coins > 0 — индивидуальная награда, заданная администратором
    # (для блица — за каждый правильный ответ); 0 — значение из общих настроек.
    if task.task_type == "blitz":
        per_correct = task.reward_coins or rewards.blitz_per_correct
        reward = correct * per_correct + (rewards.blitz_all_correct_bonus if all_correct else 0)
    else:
        reward = (task.reward_coins or rewards.question) if all_correct else 0

    credited = 0
    bonus = 0
    if reward > 0:
        credited = _award(
            db, user_id, reward,
            reason=f"Задание «{task.title}»",
            source_type=gc.SOURCE_TASK,
            source_id=assignment.id,
            key=f"task:{assignment.id}",
        )
        bonus = _first_action_bonus(db, user_id, assignment.id, rewards.daily_first_action)

    now = utcnow()
    assignment.status = "completed"
    completion.status = "completed" if correct > 0 else "failed"
    completion.completed_at = now
    completion.score = correct
    state.update({
        "submitted": {str(k): v for k, v in submitted.items()},
        "results": {str(k): v for k, v in results.items()},
        "coins_awarded": credited,
        "bonus_awarded": bonus,
        "reward_requested": reward,
    })
    _save_state(completion, state)
    if completion.status == "completed":
        daily_activity_service.bump(db, user_id, game_calendar.game_day(db, user_id, now)[1], tasks_completed=1)
    db.commit()

    view = build_assignment_view(db, assignment, completion)
    return {
        "assignment_id": assignment.id,
        "status": completion.status,
        "score": correct,
        "total_questions": len(question_ids),
        "coins_awarded": credited,
        "bonus_awarded": bonus,
        "reward_requested": reward,
        "daily_limit_reached": credited < reward,
        "balance": coin_service.get_or_create_wallet(db, user_id).balance,
        "assignment": view,
    }


# ---------------------------------------------------------------- route

def _process_route_step(
    db: Session, user_id: int, assignment: TaskAssignment, completion: TaskCompletion, point: GamePoint
) -> dict[str, Any]:
    task = _frozen_task(completion)
    state = _state(completion)
    route = dict(state["route"])
    point_ids: list[int] = list(route["point_ids"])
    done: list[int] = list(route["completed_point_ids"])

    if point.id in done:
        return {"point_id": point.id, "accepted": False, "already_completed": True,
                "coins_awarded": 0, "bonus_awarded": 0, "route_completed": assignment.status == "completed"}
    if point.id not in point_ids:
        raise AppError(409, INVALID_ROUTE_STEP, "Эта точка не входит в маршрут")
    expected = point_ids[len(done)]
    if point.id != expected:
        raise AppError(409, INVALID_ROUTE_STEP, "Отсканирована не следующая точка маршрута",
                       {"expected_step": len(done) + 1})

    step_no = len(done) + 1
    done.append(point.id)
    rewards = _frozen_rewards(completion)
    credited = _award(
        db, user_id, task.reward_coins or rewards.route_step,
        reason=f"Маршрут «{task.title}»: точка {step_no}",
        source_type=gc.SOURCE_ROUTE_STEP,
        source_id=assignment.id,
        key=f"route:{assignment.id}:step:{step_no}",
    )
    bonus = _first_action_bonus(db, user_id, assignment.id, rewards.daily_first_action)

    finished = len(done) == len(point_ids)
    completion_bonus = 0
    now = utcnow()
    if finished:
        completion_bonus = _award(
            db, user_id, rewards.route_completion_bonus,
            reason=f"Маршрут «{task.title}» пройден",
            source_type=gc.SOURCE_TASK,
            source_id=assignment.id,
            key=f"task:{assignment.id}",
        )
        assignment.status = "completed"
        completion.status = "completed"
        completion.completed_at = now
        daily_activity_service.bump(db, user_id, game_calendar.game_day(db, user_id, now)[1], tasks_completed=1)
    else:
        assignment.status = "in_progress"

    route["completed_point_ids"] = done
    state["route"] = route
    state["opened"] = True
    state["coins_awarded"] = int(state.get("coins_awarded", 0)) + credited + completion_bonus
    state["bonus_awarded"] = int(state.get("bonus_awarded", 0)) + bonus
    completion.score = len(done)
    _save_state(completion, state)
    db.flush()
    return {
        "point_id": point.id,
        "step": step_no,
        "accepted": True,
        "already_completed": False,
        "coins_awarded": credited + completion_bonus,
        "bonus_awarded": bonus,
        "route_completed": finished,
    }


def scan_route_step(db: Session, user_id: int, assignment_id: int, qr_code: str) -> dict[str, Any]:
    lock_user(db, user_id)
    point = _get_point_by_qr(db, qr_code)
    assignment, completion, task = _load(db, assignment_id, user_id)
    if task.task_type != "route":
        raise AppError(400, "NOT_A_ROUTE", "Задание не является маршрутом")
    if assignment.status == "completed":
        # Повторный скан пройденной точки — без коинов, без ошибки.
        if point.id in (completion.answers or {}).get("route", {}).get("completed_point_ids", []):
            return {"route_step": {"point_id": point.id, "accepted": False, "already_completed": True,
                                   "coins_awarded": 0, "bonus_awarded": 0, "route_completed": True},
                    "assignment": build_assignment_view(db, assignment, completion)}
    try:
        _ensure_active(assignment, completion)
    except AppError:
        db.commit()
        raise
    step = _process_route_step(db, user_id, assignment, completion, point)
    db.commit()
    return {"route_step": step, "assignment": build_assignment_view(db, assignment, completion)}


# ---------------------------------------------------------------- views

def _point_brief(point: GamePoint | None) -> dict[str, Any] | None:
    if point is None:
        return None
    return {"id": point.id, "name": point.name, "office_id": point.office_id,
            "zone_name": point.zone_name, "floor": point.floor}


def build_assignment_view(db: Session, assignment: TaskAssignment, completion: TaskCompletion) -> dict[str, Any]:
    task = _frozen_task(completion)
    state = completion.answers or {}
    point = db.get(GamePoint, state["game_point_id"]) if state.get("game_point_id") else None
    finished = assignment.status in ("completed", "expired")

    questions_view = None
    if task.task_type != "route":
        qids: list[int] = state.get("question_order", [])
        qs = {q["id"]: SimpleNamespace(**q) for q in state["snapshot"]["questions"]}
        opts = {o.id: o for lst in _frozen_options(completion, qids).values() for o in lst}
        submitted = state.get("submitted", {})
        results = state.get("results", {})
        questions_view = []
        for qid in qids:
            q = qs.get(qid)
            if q is None:
                continue
            item: dict[str, Any] = {
                "id": q.id,
                "text": q.text,
                "question_type": q.question_type,
                "attempts_remaining": 0 if str(qid) in submitted else max(
                    0, 2 - len(state.get("question_attempts", {}).get(str(qid), []))),
                "options": [{"id": oid, "text": opts[oid].text}
                            for oid in state.get("option_order", {}).get(str(qid), []) if oid in opts],
            }
            if str(qid) in submitted:
                item["selected_option_id"] = submitted.get(str(qid))
                item["is_correct"] = results.get(str(qid))
                item["correct_option_id"] = next(
                    (oid for oid in state.get("option_order", {}).get(str(qid), [])
                     if oid in opts and opts[oid].is_correct), None)
            questions_view.append(item)

    route_view = None
    if task.task_type == "route" and state.get("route"):
        ids = state["route"]["point_ids"]
        done = state["route"]["completed_point_ids"]
        pts = {p.id: p for p in db.execute(select(GamePoint).where(GamePoint.id.in_(ids))).scalars()}
        next_id = ids[len(done)] if len(done) < len(ids) else None
        route_view = {
            "total_steps": len(ids),
            "completed_steps": len(done),
            "next_point": _point_brief(pts.get(next_id)) if next_id else None,
            "points": [{**(_point_brief(pts.get(pid)) or {"id": pid}), "completed": pid in done} for pid in ids],
        }

    result_view = None
    if finished or task.task_type == "route":
        result_view = {
            "status": completion.status,
            "score": completion.score,
            "coins_awarded": int(state.get("coins_awarded", 0)),
            "bonus_awarded": int(state.get("bonus_awarded", 0)),
            "completed_at": completion.completed_at,
        }

    return {
        "id": assignment.id,
        "status": assignment.status,
        "assigned_at": assignment.assigned_at,
        "expires_at": assignment.expires_at,
        "game_point": _point_brief(point),
        "task": {"presentation": task.presentation, "id": task.id, "title": task.title, "description": task.description, "type": task.task_type},
        "questions": questions_view,
        "route": route_view,
        "result": result_view,
    }


def get_assignment(db: Session, user_id: int, assignment_id: int) -> dict[str, Any]:
    lock_user(db, user_id)
    assignment, completion, _ = _load(db, assignment_id, user_id)
    if _expire_if_needed(assignment, completion, utcnow()):
        db.commit()
    return build_assignment_view(db, assignment, completion)


def today(db: Session, user_id: int) -> dict[str, Any]:
    now = utcnow()
    can_play = not settings.game_requires_visit or game_calendar.has_open_visit(db, user_id, now)
    rows = _daily_plan(db, user_id, can_play=can_play)
    items = [build_assignment_view(db, a, c) for a, c in rows]
    _, day, bounds = game_calendar.game_day(db, user_id, now)
    wallet = coin_service.get_or_create_wallet(db, user_id)
    earned = coin_service.limited_earned_today(db, wallet.id, bounds=bounds)
    daily_limit = coin_service.daily_limit(db)
    first_bonus = coin_service.find_by_key(db, f"first_action:{user_id}:{day.isoformat()}")
    balance = wallet.balance
    db.commit()
    return {
        "date": day,
        "resets_at": bounds[1],
        "requires_check_in": not can_play,
        "missing_slots": max(0, DAILY_TASK_COUNT - len(items)) if can_play else 0,
        "assignments": items,
        "game_coins_earned_today": earned,
        "daily_limit": daily_limit,
        "daily_limit_remaining": max(0, daily_limit - earned),
        "first_action_bonus_received": first_bonus is not None,
        "balance": balance,
    }


def activity(db: Session, user_id: int, limit: int, offset: int) -> tuple[list[dict[str, Any]], int]:
    total = db.execute(select(func.count(TaskAssignment.id)).where(TaskAssignment.user_id == user_id)).scalar_one()
    rows = db.execute(
        select(TaskAssignment, TaskCompletion)
        .join(TaskCompletion, TaskCompletion.assignment_id == TaskAssignment.id)
        .where(TaskAssignment.user_id == user_id)
        .order_by(TaskAssignment.assigned_at.desc(), TaskAssignment.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    now = utcnow()
    items = []
    for a, c in rows:
        t = _frozen_task(c)
        _expire_if_needed(a, c, now)
        state = c.answers or {}
        items.append({
            "assignment_id": a.id,
            "task_id": t.id,
            "task_title": t.title,
            "task_type": t.task_type,
            "game_point_id": state.get("game_point_id"),
            "status": a.status,
            "result_status": c.status,
            "score": c.score,
            "coins_awarded": int(state.get("coins_awarded", 0)) + int(state.get("bonus_awarded", 0)),
            "assigned_at": a.assigned_at,
            "completed_at": c.completed_at,
        })
    db.commit()
    return items, int(total)


def point_list(db, user, office_id):
    now = utcnow()
    office, _, _ = game_calendar.game_day(db, user.id, now)
    if not office or (office_id is not None and office.id != office_id):
        return []
    can_play = not settings.game_requires_visit or game_calendar.has_open_visit(db, user.id, now)
    statuses = {c.answers.get("game_point_id"): (a.status, a.id)
                for a, c in _daily_plan(db, user.id, can_play=can_play)}
    items = []
    for point in db.scalars(select(GamePoint).where(GamePoint.office_id == office.id,
                           GamePoint.is_active, GamePoint.deleted_at.is_(None)).order_by(GamePoint.id)):
        status, aid = statuses.get(point.id, ("unavailable", None))
        if not can_play and status != "completed":
            status = "requires_check_in"
        available = can_play and status in ("assigned", "in_progress")
        items.append({**_point_brief(point), "assignment_id": aid, "status": status, "available": available,
                      "location": ", ".join(s for s in [point.zone_name, point.floor] if s)})
    db.commit()
    return items
