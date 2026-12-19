import base64
import binascii
from io import BytesIO
from secrets import token_urlsafe
from typing import Literal

from fastapi import APIRouter, Response
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel
from sqlalchemy import select

from app.core.dependencies import CurrentUser, DbSession
from app.core.errors import AppError
from app.models import ShopItem, User
from app.services.locks import lock_user

router = APIRouter(tags=["Profile"])
MAX_BYTES = 1024 * 1024
FORMATS = {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP"}


class Goal(BaseModel):
    kind: Literal["item", "reward"]
    id: int


class Photo(BaseModel):
    photo: str


@router.get("/me/goal")
def get_goal(user: CurrentUser) -> Goal | None:
    return user.goal


@router.put("/me/goal")
def put_goal(data: Goal, user: CurrentUser, db: DbSession) -> Goal:
    user = lock_user(db, user.id)
    item = db.get(ShopItem, data.id)
    if (not item or not item.is_active or item.office_id not in (None, user.office_id)
            or bool(item.merch) != (data.kind == "reward")):
        raise AppError(404, "ITEM_NOT_FOUND", "Цель недоступна")
    user.goal = data.model_dump()
    db.commit()
    return data


@router.delete("/me/goal", status_code=204)
def delete_goal(user: CurrentUser, db: DbSession) -> None:
    lock_user(db, user.id).goal = None
    db.commit()


def normalize_photo(value: str) -> bytes:
    header, sep, payload = value.partition(",")
    mime = header.removeprefix("data:").removesuffix(";base64")
    if not sep or mime not in FORMATS or header != f"data:{mime};base64":
        raise AppError(415, "INVALID_PHOTO", "Используйте PNG, JPEG или WebP")
    if len(payload) > 4 * ((MAX_BYTES + 2) // 3):
        raise AppError(413, "PHOTO_TOO_LARGE", "Размер фото превышает 1 МиБ")
    try:
        raw = base64.b64decode(payload, validate=True)
        if len(raw) > MAX_BYTES:
            raise AppError(413, "PHOTO_TOO_LARGE", "Размер фото превышает 1 МиБ")
        with Image.open(BytesIO(raw), formats=list(FORMATS.values())) as image:
            if image.format != FORMATS[mime]:
                raise ValueError("format mismatch")
            if image.width * image.height > 16_000_000 or max(image.size) > 8192:
                raise AppError(413, "PHOTO_TOO_LARGE", "Слишком большие размеры изображения")
            pixels = ImageOps.exif_transpose(image).convert("RGB")
            pixels.thumbnail((1024, 1024))
            clean = Image.new("RGB", pixels.size)
            clean.paste(pixels)
            output = BytesIO()
            clean.save(output, "WEBP", quality=85)
            return output.getvalue()
    except Image.DecompressionBombError as exc:
        raise AppError(413, "PHOTO_TOO_LARGE", "Слишком большие размеры изображения") from exc
    except (UnidentifiedImageError, OSError, ValueError, binascii.Error) as exc:
        raise AppError(415, "INVALID_PHOTO", "Изображение повреждено или его формат не поддерживается") from exc


@router.put("/me/photo", status_code=204)
def put_photo(data: Photo, user: CurrentUser, db: DbSession) -> None:
    photo = normalize_photo(data.photo)
    user = lock_user(db, user.id)
    user.photo_data, user.photo_key = photo, token_urlsafe(32)
    db.commit()


@router.delete("/me/photo", status_code=204)
def delete_photo(user: CurrentUser, db: DbSession) -> None:
    user = lock_user(db, user.id)
    user.photo_data = user.photo_key = None
    db.commit()


@router.get("/photos/{key}", response_class=Response, responses={200: {"content": {"image/webp": {}}}})
def photo(key: str, db: DbSession):
    data = db.scalar(select(User.photo_data).where(User.photo_key == key, User.is_active))
    if not data:
        raise AppError(404, "PHOTO_NOT_FOUND", "Фото недоступно")
    return Response(data, media_type="image/webp", headers={"Cache-Control": "private, no-store"})
