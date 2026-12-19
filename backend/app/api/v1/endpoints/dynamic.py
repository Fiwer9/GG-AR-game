"""One rotating office token per enrolled display, shared by employees."""
import hmac
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Header, Response
from sqlalchemy import select

from app.api.v1.endpoints.office_visits import visit_view
from app.core.config import settings
from app.core.dependencies import AdminUser, CurrentUser, DbSession, rate_limited
from app.core.errors import AppError
from app.models import Office, OfficeVisit, QrDevice
from app.schemas.game import ScanRequest
from app.services import attendance_service, audit_service, qr_service
from app.services.accounts import digest
from app.services.locks import lock_user
from app.utils.time import local_date, utcnow

router = APIRouter(tags=["Dynamic office QR"])
INTERVAL = 20
GRACE = 10


@router.post("/admin/offices/{office_id}/devices", status_code=201)
def enroll(office_id: int, admin: AdminUser, db: DbSession, response: Response):
    if not db.get(Office, office_id):
        raise AppError(404, "OFFICE_NOT_FOUND", "Офис не найден")
    key = secrets.token_urlsafe(32)
    device = QrDevice(office_id=office_id, key_hash=digest(key))
    db.add(device)
    db.flush()
    audit_service.log(db, admin.id, "device_enrolled", "qr_device", device.id, {"office_id": office_id})
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"id": device.id, "device_key": key}


@router.get("/admin/qr-devices")
def devices(admin: AdminUser, db: DbSession):
    return [{"id": d.id, "office_id": d.office_id, "active": d.active, "last_seen": d.last_seen}
            for d in db.scalars(select(QrDevice).where(*((QrDevice.office_id == admin.office_id,) if admin.office_id else ())))]


@router.delete("/admin/qr-devices/{device_id}", status_code=204)
def revoke(device_id: int, admin: AdminUser, db: DbSession) -> None:
    device = db.get(QrDevice, device_id)
    if not device:
        raise AppError(404, "DEVICE_NOT_FOUND", "Устройство не найдено")
    device.active = False
    audit_service.log(db, admin.id, "device_revoked", "qr_device", device.id)
    db.commit()


def code(device, slot):
    body = f"GGAR1.{device.id}.{slot}"
    signature = hmac.digest(settings.qr_secret.encode(), f"{body}.{device.office_id}".encode(), "sha256")
    return f"{body}.{signature.hex()}"


@router.get("/devices/qr")
def display(db: DbSession, response: Response, x_device_key: str = Header(max_length=128)):
    device = db.scalar(select(QrDevice).join(Office).where(QrDevice.key_hash == digest(x_device_key),
                                                            QrDevice.active, Office.is_active))
    if not device:
        raise AppError(401, "DEVICE_DISABLED", "Устройство недоступно")
    now = utcnow()
    slot = int(now.timestamp()) // INTERVAL
    refresh = datetime.fromtimestamp((slot + 1) * INTERVAL, timezone.utc)
    device.last_seen = now
    db.commit()
    response.headers["Cache-Control"] = "no-store"
    return {"qr_code": code(device, slot), "refresh_at": refresh,
            "expires_at": refresh + timedelta(seconds=GRACE), "server_time": now}


@router.post("/visits/scan", dependencies=[Depends(rate_limited("qr_scan", 30))])
def scan(data: ScanRequest, user: CurrentUser, db: DbSession):
    lock_user(db, user.id)
    now = utcnow()
    parts = data.qr_code.split(".")
    if len(parts) != 4 or not data.qr_code.isascii() or not all(
            x.isdigit() and len(x) <= 10 for x in parts[1:3]):
        raise AppError(400, "INVALID_QR_CODE", "Неверный QR")
    device = db.get(QrDevice, int(parts[1])) if int(parts[1]) <= 2147483647 else None
    slot = int(parts[2])
    if not device or not device.active or not hmac.compare_digest(code(device, slot), data.qr_code):
        raise AppError(400, "INVALID_QR_CODE", "Недействительный QR")
    office = db.get(Office, device.office_id)
    if not office.is_active or not 0 <= now.timestamp() - slot * INTERVAL < INTERVAL + GRACE:
        raise AppError(400, "QR_EXPIRED", "Отсканируйте актуальный QR")
    last = db.scalar(select(OfficeVisit).where(OfficeVisit.user_id == user.id)
                     .order_by(OfficeVisit.check_in_at.desc(), OfficeVisit.id.desc()).limit(1))
    same_day = last and local_date(last.check_in_at, office.timezone) == local_date(now, office.timezone)
    at = (last.check_out_at or last.check_in_at) if last else None
    replay = bool(same_day and last.office_id == office.id and now - at < timedelta(minutes=5))
    if replay:
        visit = last
    elif same_day and last.status == "open" and last.office_id == office.id:
        visit = attendance_service.check_out(db, user.id)
    else:
        visit = attendance_service.check_in(db, user.id, qr_service.make_office_entry_code(office.id)).visit
    return {"event": "exit" if visit.check_out_at else "entry", "replayed": replay,
            "occurred_at": visit.check_out_at or visit.check_in_at, "visit": visit_view(visit, office)}
