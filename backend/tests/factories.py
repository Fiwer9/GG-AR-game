from sqlalchemy.orm import Session

from app.models import GamePoint, Office, PointTaskPool, Question, QuestionOption, ShopItem, Task
from app.services import coin_service


def office(db: Session, name: str = "Офис", tz: str = "Europe/Moscow") -> Office:
    o = Office(name=name, timezone=tz)
    db.add(o)
    db.flush()
    return o


def point(db: Session, office_id: int, code: str) -> GamePoint:
    p = GamePoint(office_id=office_id, name=f"Точка {code}", qr_code=code)
    db.add(p)
    db.flush()
    return p


def question_task(db: Session, title: str, task_type: str = "question", n_questions: int = 1) -> tuple[Task, dict[int, int]]:
    """Возвращает задание и словарь {question_id: correct_option_id}."""
    t = Task(title=title, task_type=task_type)
    db.add(t)
    db.flush()
    correct: dict[int, int] = {}
    for i in range(1, n_questions + 1):
        q = Question(task_id=t.id, text=f"Вопрос {i}", position=i)
        db.add(q)
        db.flush()
        for j in range(1, 4):
            opt = QuestionOption(question_id=q.id, text=f"Вариант {j}", is_correct=(j == 2), position=j)
            db.add(opt)
            db.flush()
            if j == 2:
                correct[q.id] = opt.id
    return t, correct


def route_task(db: Session, title: str, points: list[GamePoint]) -> Task:
    t = Task(title=title, task_type="route")
    db.add(t)
    db.flush()
    for p in points:
        db.add(PointTaskPool(game_point_id=p.id, task_id=t.id))
        db.flush()
    return t


def link(db: Session, p: GamePoint, t: Task) -> None:
    db.add(PointTaskPool(game_point_id=p.id, task_id=t.id))
    db.flush()


def shop_item(db: Session, name: str, price: int, category: str | None = "profile_badge") -> ShopItem:
    i = ShopItem(name=name, price=price, category=category)
    db.add(i)
    db.flush()
    return i


def give_coins(db: Session, user_id: int, amount: int) -> None:
    coin_service.credit(db, user_id, amount, reason="test", source_type="test")
    db.commit()
