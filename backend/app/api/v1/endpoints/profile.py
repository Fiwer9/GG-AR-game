import secrets
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict, EmailStr, Field
from sqlalchemy import func, select

from app.core.config import settings
from app.core.dependencies import ActivationUser, CurrentUser, DbSession
from app.core.errors import AppError
from app.core.rate_limit import check_rate_limit, client_ip
from app.core.security import verify_password
from app.models import User
from app.schemas.auth import TokenResponse
from app.services import accounts, auth_service
from app.services.locks import lock_user
from app.utils.time import utcnow

router = APIRouter(tags=["Activation and AR profile"])


class Password(BaseModel):
    new_password: str = Field(min_length=8, max_length=128)


class Change(Password):
    current_password: str = Field(min_length=1, max_length=128)


class Forgot(BaseModel):
    email: EmailStr


class Reset(Password):
    token: str = Field(min_length=20, max_length=128)


@router.post("/auth/change-password")
def change(data: Change, user: ActivationUser, db: DbSession) -> TokenResponse:
    lock_user(db, user.id)
    if not user.password_hash or not verify_password(data.current_password, user.password_hash):
        raise AppError(400, "INVALID_PASSWORD", "Неверный текущий пароль")
    if data.current_password == data.new_password:
        raise AppError(400, "PASSWORD_UNCHANGED", "Выберите другой пароль")
    accounts.set_password(user, data.new_password)
    db.commit()
    return auth_service._token_for(user)


@router.post("/auth/forgot-password", status_code=202)
def forgot(data: Forgot, request: Request, db: DbSession):
    check_rate_limit(f"forgot:{client_ip(request)}", 5, 600)
    if not settings.smtp_host or not settings.smtp_sender:
        raise AppError(503, "MAIL_UNAVAILABLE", "Не настроена отправка почты")
    user = db.scalar(select(User).where(func.lower(User.email) == data.email.lower(),
                                        User.is_active).with_for_update())
    if user:
        token = secrets.token_urlsafe(32)
        user.reset_hash = accounts.digest(token)
        user.reset_until = utcnow() + timedelta(minutes=30)
        accounts.send_mail(user.email, "Восстановление доступа GG AR",
                           f"Введите код в форме восстановления в течение 30 минут: {token}")
        db.commit()
    return {"accepted": True}


@router.post("/auth/reset-password", status_code=204)
def reset(data: Reset, request: Request, db: DbSession) -> None:
    check_rate_limit(f"reset:{client_ip(request)}", 10, 600)
    user = db.scalar(select(User).where(User.reset_hash == accounts.digest(data.token),
                                        User.is_active).with_for_update())
    if not user or not user.reset_until or user.reset_until <= utcnow():
        raise AppError(400, "INVALID_RESET_TOKEN", "Код недействителен или истёк")
    accounts.set_password(user, data.new_password)
    db.commit()


class Look(BaseModel):
    model_config = ConfigDict(extra="forbid")
    face: Literal[1, 2] = 1
    outfit: Literal[1, 2] = 1


class Avatar(Look):
    character: Literal["male", "female"]


@router.get("/ar-avatar/options")
def options(user: CurrentUser):
    return {"characters": ["male", "female"], "faces": [1, 2], "outfits": [1, 2]}


@router.get("/me/ar-avatar")
def avatar(user: CurrentUser) -> Avatar | None:
    return user.avatar


@router.post("/me/ar-avatar", status_code=201)
def create(data: Avatar, user: CurrentUser, db: DbSession) -> Avatar:
    lock_user(db, user.id)
    if user.avatar:
        raise AppError(409, "CHARACTER_LOCKED", "Тип персонажа уже выбран")
    user.avatar = data.model_dump()
    db.commit()
    return data


@router.patch("/me/ar-avatar")
def update(data: Look, user: CurrentUser, db: DbSession) -> Avatar:
    lock_user(db, user.id)
    if not user.avatar:
        raise AppError(409, "CHARACTER_REQUIRED", "Сначала выберите тип персонажа")
    user.avatar = user.avatar | data.model_dump(exclude_unset=True)
    db.commit()
    return user.avatar
