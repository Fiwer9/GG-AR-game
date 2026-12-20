from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import User


def lock_user(db: Session, user_id: int) -> User:
    """Блокирует строку пользователя до конца транзакции (SELECT ... FOR UPDATE).

    Используется как пользовательский мьютекс: все операции, меняющие баланс,
    прогресс заданий, визиты и вращения, сериализуются по пользователю.
    Это защищает от конкурентных списаний и повторной выдачи наград.
    """
    user = db.scalar(select(User).where(User.id == user_id, User.deleted_at.is_(None))
                     .with_for_update().execution_options(populate_existing=True))
    if user is None:
        raise AppError(404, "USER_NOT_FOUND", "Пользователь не найден")
    return user
