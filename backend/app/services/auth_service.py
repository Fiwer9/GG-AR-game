from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.errors import AppError
from app.core.security import (
    ACCESS_TOKEN_EXPIRE_MINUTES,
    create_access_token,
    hash_password,
    verify_password,
)
from app.models import Office, User, Wallet
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse
from app.services import settings_service


def _token_for(user: User) -> TokenResponse:
    return TokenResponse(
        access_token=create_access_token(user.id, user.token_version),
        must_change_password=bool(user.temporary_until), needs_avatar=not user.avatar,
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    )


def register(db: Session, data: RegisterRequest) -> TokenResponse:
    if not settings_service.get(db).self_registration_enabled:
        raise AppError(403, "REGISTRATION_DISABLED",
                       "Самостоятельная регистрация отключена. Обратитесь к администратору")
    email = data.email.lower()
    domain = email.rsplit("@", 1)[-1]
    if settings.allowed_domains and domain not in settings.allowed_domains:
        raise AppError(
            400,
            "EMAIL_DOMAIN_NOT_ALLOWED",
            "Регистрация разрешена только с корпоративной почты",
            {"allowed_domains": settings.allowed_domains},
        )
    if db.execute(select(User.id).where(func.lower(User.email) == email)).first():
        raise AppError(409, "EMAIL_ALREADY_REGISTERED", "Пользователь с таким email уже зарегистрирован")

    offices = list(db.scalars(select(Office.id).limit(2)))
    user = User(
        office_id=offices[0] if len(offices) == 1 else None,
        email=email,
        password_hash=hash_password(data.password),
        first_name=data.first_name.strip(),
        last_name=data.last_name.strip(),
        patronymic=data.patronymic.strip() if data.patronymic else None,
        role="employee",
        is_active=True,
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise AppError(409, "EMAIL_ALREADY_REGISTERED", "Пользователь с таким email уже зарегистрирован")
    db.add(Wallet(user_id=user.id, balance=0))
    db.commit()
    return _token_for(user)


def login(db: Session, data: LoginRequest) -> TokenResponse:
    user = db.execute(select(User).where(func.lower(User.email) == data.email.lower()).with_for_update()).scalar_one_or_none()
    if user is None or not user.password_hash or not verify_password(data.password, user.password_hash):
        raise AppError(401, "INVALID_CREDENTIALS", "Неверный email или пароль")
    from app.utils.time import utcnow
    if user.temporary_until and (user.temporary_used or user.temporary_until <= utcnow()):
        raise AppError(401, "TEMPORARY_PASSWORD_EXPIRED", "Срок временного пароля истёк")
    if not user.is_active:
        raise AppError(403, "USER_INACTIVE", "Учётная запись деактивирована")
    if user.temporary_until:
        user.temporary_used = True
        user.token_version += 1
        db.commit()
    return _token_for(user)


def refresh(user: User) -> TokenResponse:
    """MVP: обмен действующего access-токена на новый (отдельного refresh-токена нет)."""
    return _token_for(user)
