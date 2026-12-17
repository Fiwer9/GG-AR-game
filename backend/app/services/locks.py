from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User


def lock_user(db: Session, user_id: int) -> User:
    """Блокирует строку пользователя до конца транзакции (SELECT ... FOR UPDATE).

    Используется как пользовательский мьютекс: все операции, меняющие баланс,
    прогресс заданий, визиты и вращения, сериализуются по пользователю.
    Это защищает от конкурентных списаний и повторной выдачи наград.
    """
    return db.execute(select(User).where(User.id == user_id).with_for_update().execution_options(populate_existing=True)).scalar_one()
