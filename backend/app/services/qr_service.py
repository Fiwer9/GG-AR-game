"""Входные и выходные QR-коды офисов.

В схеме БД нет таблицы OfficeQR, поэтому для MVP входной QR — это подписанная
строка вида  GGAR-OFFICE-<office_id>-<подпись>,  где подпись = HMAC-SHA256
(секрет, "office-entry:<office_id>"), первые 20 hex-символов.

- Код невозможно подобрать перебором без секрета.
- Код не совпадает с форматом игровых точек (GamePoint.qr_code), поэтому
  игровой QR при check-in будет отклонён как INVALID_QR_CODE.
- Ротация: смена QR_SECRET_KEY делает недействительными все старые коды.
- QR выхода: GGAR-OFFICE-EXIT-<office_id>-<подпись "office-exit:<id>">.

Игровые точки: GamePoint.qr_code — случайный токен GGAR-POINT-<...>,
генерируется при создании точки администратором (new_game_point_code).
"""
import hashlib
import hmac
import re
import secrets

from app.core.config import settings

PREFIX = "GGAR-OFFICE-"
EXIT_PREFIX = "GGAR-OFFICE-EXIT-"
_PATTERN = re.compile(r"^GGAR-OFFICE-(\d{1,12})-([0-9a-f]{20})$")
_EXIT_PATTERN = re.compile(r"^GGAR-OFFICE-EXIT-(\d{1,12})-([0-9a-f]{20})$")


def _signature(office_id: int, kind: str = "entry") -> str:
    msg = f"office-{kind}:{office_id}".encode()
    return hmac.new(settings.qr_secret.encode(), msg, hashlib.sha256).hexdigest()[:20]


def make_office_entry_code(office_id: int) -> str:
    return f"{PREFIX}{office_id}-{_signature(office_id)}"


def parse_office_entry_code(code: str) -> int | None:
    match = _PATTERN.match(code.strip())
    if not match:
        return None
    office_id = int(match.group(1))
    if not hmac.compare_digest(match.group(2), _signature(office_id)):
        return None
    return office_id


def make_office_exit_code(office_id: int) -> str:
    return f"{EXIT_PREFIX}{office_id}-{_signature(office_id, 'exit')}"


def parse_office_exit_code(code: str) -> int | None:
    match = _EXIT_PATTERN.match(code.strip())
    if not match:
        return None
    office_id = int(match.group(1))
    if not hmac.compare_digest(match.group(2), _signature(office_id, "exit")):
        return None
    return office_id


def new_game_point_code() -> str:
    return f"GGAR-POINT-{secrets.token_urlsafe(12)}"
