"""Демо-данные для локального запуска MVP.

Запуск из каталога backend/:
    python -m scripts.seed

Скрипт идемпотентен: повторный запуск не создаёт дубликатов.
Администратор создаётся, только если заданы переменные окружения
SEED_ADMIN_EMAIL и SEED_ADMIN_PASSWORD.
"""
import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import game_config as gc
from app.core.security import hash_password
from app.infrastructure.database.session import SessionLocal
from app.models import (
    Department,
    GamePoint,
    Office,
    ParticipationMilestone,
    PointTaskPool,
    Question,
    QuestionOption,
    ShopItem,
    Task,
    User,
    Wallet,
)
from app.services.qr_service import make_office_entry_code


def get_or_create(db: Session, model, defaults: dict | None = None, **lookup):
    obj = db.execute(select(model).filter_by(**lookup)).scalar_one_or_none()
    if obj is None:
        obj = model(**lookup, **(defaults or {}))
        db.add(obj)
        db.flush()
    return obj


def add_question_task(db: Session, title: str, task_type: str, questions: list[tuple[str, list[str], int]]) -> Task:
    task = db.execute(select(Task).where(Task.title == title)).scalar_one_or_none()
    if task:
        return task
    task = Task(title=title, task_type=task_type, reward_coins=0, is_active=True)
    db.add(task)
    db.flush()
    for qpos, (text, options, correct_idx) in enumerate(questions, start=1):
        q = Question(task_id=task.id, text=text, question_type="single_choice", position=qpos)
        db.add(q)
        db.flush()
        for opos, opt in enumerate(options, start=1):
            db.add(QuestionOption(question_id=q.id, text=opt, is_correct=(opos - 1 == correct_idx), position=opos))
    db.flush()
    return task


def link(db: Session, point: GamePoint, task: Task) -> None:
    get_or_create(db, PointTaskPool, {"is_active": True}, game_point_id=point.id, task_id=task.id)


def seed(db: Session) -> None:
    for days in gc.MILESTONE_DAYS:
        get_or_create(db, ParticipationMilestone,
                      {"name": f"{days} дней участия", "reward_coins": gc.MILESTONE_REWARD, "is_active": True},
                      required_days=days)

    get_or_create(db, Department, {"description": "Демо-отдел"}, name="Разработка")
    office = get_or_create(db, Office, {"address": "Москва, демо-адрес", "timezone": "Europe/Moscow"},
                           name="Москва — главный офис")

    points = [
        get_or_create(db, GamePoint, {"office_id": office.id, "name": name, "zone_name": zone, "floor": floor},
                      qr_code=code)
        for code, name, zone, floor in [
            ("GGAR-POINT-MSK-001", "Ресепшн", "Холл", "1"),
            ("GGAR-POINT-MSK-002", "Кофе-поинт", "Кухня", "2"),
            ("GGAR-POINT-MSK-003", "Переговорная «Альфа»", "Переговорные", "3"),
            ("GGAR-POINT-MSK-004", "Библиотека", "Лаунж", "3"),
        ]
    ]

    q1 = add_question_task(db, "Знакомство с офисом", "question",
                           [("На каком этаже кофе-поинт?", ["1", "2", "3"], 1)])
    q2 = add_question_task(db, "Корпоративная культура", "question",
                           [("Как называется внутренняя валюта игры?", ["Альфа-коины", "Бета-баллы", "Гамма-кредиты"], 0)])
    blitz = add_question_task(db, "Блиц: офис", "blitz", [
        ("Сколько дней даётся на маршрут до повтора?", ["3", "7", "30"], 1),
        ("Дневной лимит игровых коинов?", ["30", "60", "100"], 1),
        ("Бонус за первое игровое действие дня?", ["+5", "+10", "+15"], 0),
    ])
    route = db.execute(select(Task).where(Task.title == "Маршрут: экскурсия")).scalar_one_or_none()
    if route is None:
        route = Task(title="Маршрут: экскурсия", description="Пройдите 3 точки по порядку",
                     task_type="route", reward_coins=0, is_active=True)
        db.add(route)
        db.flush()
    # Порядок шагов маршрута = порядок создания записей PointTaskPool.
    for p in (points[0], points[1], points[2]):
        link(db, p, route)
    for p in points:
        link(db, p, q1)
        link(db, p, q2)
        link(db, p, blitz)

    for name, slot, price in [
        ("Значок «Новичок»", "profile_badge", 20),
        ("Фон «Космос»", "profile_background", 50),
        ("Рамка «Золото»", "avatar_frame", 80),
        ("Очки", "avatar_accessory", 30),
        ("Титул «Исследователь»", "profile_title", 40),
        ("Эффект «Конфетти»", "effect_2d", 60),
        ("Значок «Приветственный»", "profile_badge", 0),
    ]:
        get_or_create(db, ShopItem, {"category": slot, "price": price, "is_active": True,
                                     "description": f"Предмет персонализации ({slot})"}, name=name)

    from scripts.pilot_content import populate
    populate(db, points, add_question_task, link, get_or_create)

    admin_email = os.getenv("SEED_ADMIN_EMAIL")
    admin_password = os.getenv("SEED_ADMIN_PASSWORD")
    if admin_email and admin_password:
        admin = db.execute(select(User).where(User.email == admin_email.lower())).scalar_one_or_none()
        if admin is None:
            admin = User(email=admin_email.lower(), password_hash=hash_password(admin_password),
                         first_name="Admin", last_name="GG-AR", role="admin")
            db.add(admin)
            db.flush()
            db.add(Wallet(user_id=admin.id, balance=0))

    db.commit()

    print("Входные QR-коды офисов:")
    for o in db.execute(select(Office).order_by(Office.id)).scalars():
        print(f"  [{o.id}] {o.name}: {make_office_entry_code(o.id)}")
    print("Игровые точки:")
    for p in db.execute(select(GamePoint).order_by(GamePoint.id)).scalars():
        print(f"  [{p.id}] {p.name}: {p.qr_code}")


if __name__ == "__main__":
    with SessionLocal() as session:
        seed(session)
