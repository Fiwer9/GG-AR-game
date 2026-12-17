from datetime import datetime, timedelta, timezone

from sqlalchemy import func, select

from app.api.v1.endpoints import dynamic
from app.core.config import settings
from app.models import ActivityEvent, OfficeVisit, Task, User
from app.services import accounts, fortune_wheel_service as wheel, schedule
from app.utils.time import utcnow
from tests import factories as f
from tests.conftest import login, make_user, me_id

API = "/api/v1"
NOW = datetime(2026, 12, 16, 10, tzinfo=timezone.utc)


def test_activate_and_recover(client, admin, monkeypatch):
    mail = []
    monkeypatch.setattr(settings, "smtp_host", "example.invalid")
    monkeypatch.setattr(settings, "smtp_sender", "game@example.com")
    monkeypatch.setattr(accounts, "send_mail", lambda to, subject, body: mail.append(body))
    data = {"email": "invite@example.com", "first_name": "Иван", "last_name": "Тест"}
    result = client.post(API + "/admin/users", headers=admin, json=data)
    assert result.status_code == 201, result.text
    temporary = mail[0].splitlines()[0].split()[-1]
    credentials = {"email": data["email"], "password": temporary}
    response = client.post(API + "/auth/login", json=credentials).json()
    assert response["must_change_password"]
    headers = {"Authorization": "Bearer " + response["access_token"]}
    assert client.get(API + "/me", headers=headers).status_code == 403
    assert client.post(API + "/auth/login", json=credentials).status_code == 401
    changed = client.post(API + "/auth/change-password", headers=headers, json={
        "current_password": temporary, "new_password": "First-new-123"})
    assert changed.status_code == 200, changed.text
    assert client.get(API + "/me", headers=headers).status_code == 401
    current = login(client, data["email"], "First-new-123")
    assert client.post(API + "/auth/forgot-password", json={"email": data["email"]}).status_code == 202
    payload = {"token": mail[-1].split()[-1], "new_password": "Second-new-123"}
    assert client.post(API + "/auth/reset-password", json=payload).status_code == 204
    assert client.post(API + "/auth/reset-password", json=payload).status_code == 400
    assert client.get(API + "/me", headers=current).status_code == 401
    login(client, data["email"], "Second-new-123")


def test_avatar(client, auth):
    url = API + "/me/ar-avatar"
    assert client.get(url, headers=auth).json() is None
    assert client.post(url, headers=auth, json={"character": "female"}).status_code == 201
    assert client.post(url, headers=auth, json={"character": "male"}).status_code == 409
    assert client.patch(url, headers=auth, json={"character": "male"}).status_code == 422
    assert client.patch(url, headers=auth, json={"face": 2}).json()["outfit"] == 1
    assert client.get(API + "/me", headers=auth).json()["ar_avatar"]["face"] == 2


def test_dynamic(client, admin, auth, db, monkeypatch):
    from app.services import attendance_service
    now = NOW
    monkeypatch.setattr(dynamic, "utcnow", lambda: now)
    monkeypatch.setattr(attendance_service, "utcnow", lambda: now)
    office = f.office(db)
    db.commit()
    device = client.post(f"{API}/admin/offices/{office.id}/devices", headers=admin).json()
    key = {"X-Device-Key": device["device_key"]}

    def display():
        return client.get(API + "/devices/qr", headers=key).json()["qr_code"]

    def scan(code):
        return client.post(API + "/visits/scan", headers=auth, json={"qr_code": code})

    code = display()
    assert scan(code).json()["event"] == "entry"
    now += timedelta(seconds=29)
    assert display() != code and scan(code).json()["replayed"]
    now += timedelta(seconds=1)
    assert scan(code).json()["error"]["code"] == "QR_EXPIRED"
    now += timedelta(seconds=270)
    assert scan(display()).json()["event"] == "exit"
    assert scan(display()).json()["replayed"]
    now += timedelta(minutes=6)
    assert scan(display()).json()["event"] == "entry"
    now += timedelta(days=1)
    assert scan(display()).json()["event"] == "entry"
    history = client.get(API + "/me/office-visits", headers=auth).json()["items"]
    assert history[1]["status"] == "missing_exit" and history[1]["duration_seconds"] is None
    last = display()
    assert client.delete(f"{API}/admin/qr-devices/{device['id']}", headers=admin).status_code == 204
    assert scan(last).status_code == 400
    assert client.get(API + "/devices/qr", headers=key).status_code == 401


def test_weekly_and_refund(client, admin, auth, db, monkeypatch):
    uid = me_id(client, auth)
    user = db.get(User, uid)
    user.created_at = NOW - timedelta(days=40)
    f.give_coins(db, uid, 23)
    start = NOW.date() - timedelta(days=16)
    for _ in range(2):
        schedule.settle(db, user, NOW, start)
        db.commit()
    assert [(w.assessed, w.charged) for w in schedule.history(db, uid)] == [(20, 13), (10, 10)]
    from app.services.admin import attendance_admin_service
    monkeypatch.setattr(attendance_admin_service, "utcnow", lambda: NOW)
    absence = {"date_from": "2026-12-07", "date_to": "2026-12-13",
               "attendance_status": "vacation", "absence_reason": "Отпуск"}
    for _ in range(2):
        r = client.post(f"{API}/admin/users/{uid}/absences", headers=admin, json=absence)
        assert r.status_code == 200, r.text
    assert client.get(API + "/me/wallet", headers=auth).json()["balance"] == 13
    assert client.get(API + "/me/statistics", headers=auth).json()["refunded_coins"] == 13
    assert client.get(API + "/me/attendance", headers=auth).json()["weeks"][0]["status"] == "refunded"


def test_reminders(client, auth, db, monkeypatch):
    uid = me_id(client, auth)
    from app.api.v1.endpoints import calendar
    monkeypatch.setattr(calendar, "utcnow", lambda: NOW)
    url = API + "/me/notifications"
    assert client.put(API + "/me/reminders", headers=auth, json={"enabled": True}).status_code == 200
    notification = client.get(url, headers=auth).json()[0]
    assert notification["kind"] == "entry"
    assert client.post(f"{url}/{notification['id']}/read", headers=auth).status_code == 204
    assert client.get(url, headers=auth).json() == []
    office = f.office(db)
    db.add(OfficeVisit(user_id=uid, office_id=office.id, check_in_at=NOW))
    db.commit()
    monkeypatch.setattr(calendar, "utcnow", lambda: NOW + timedelta(hours=6))
    assert client.get(url, headers=auth).json()[0]["kind"] == "exit"


def test_wheel_week(client, auth, db, monkeypatch):
    uid = me_id(client, auth)
    monkeypatch.setattr(wheel, "utcnow", lambda: NOW)
    def add(days, key):
        db.add(ActivityEvent(user_id=uid, event_type=wheel.EVENT_TYPE, occurred_at=NOW - timedelta(days=days),
                             event_metadata={"prize": {"id": key}}))
        db.commit()
    add(4, "coins_10")
    add(1, "coins_10")
    assert wheel.state(db, uid)["next_spin_price"] == 20
    add(0, "parking")
    assert wheel.state(db, uid)["next_spin_price"] == 10


def test_draft_route(client, admin, auth, db):
    office = f.office(db)
    ids = [f.point(db, office.id, f"QR-{n}").id for n in range(3)]
    db.commit()
    url = API + "/admin/tasks"
    data = {"title": "Обход", "task_type": "route", "lifecycle": "draft",
            "presentation": {"theme": "Офис", "stages": [{"hint": "Холл", "instruction": "Скан"}] * 3}}
    task = client.post(url, headers=admin, json=data).json()
    url += f"/{task['id']}"
    assert not task["is_active"]
    assert client.patch(url, headers=admin, json={"lifecycle": "published"}).status_code == 400
    assert client.put(url + "/route-points", headers=admin, json={"game_point_ids": ids}).status_code == 200
    assert client.patch(url, headers=admin, json={"lifecycle": "published"}).status_code == 200
    points = client.get(API + "/game-points", headers=auth).json()
    assert points[0]["available"] and "qr_code" not in points[0]
    assignment = client.post(API + "/game-points/scan", headers=auth, json={"qr_code": "QR-0"}).json()["assignment"]
    assert len(assignment["task"]["presentation"]["stages"]) == 3
    assert client.patch(url, headers=admin, json={"title": "Изменение"}).status_code == 409
    assert client.post(url + "/versions", headers=admin).json()["lifecycle"] == "draft"


def test_seed(db, monkeypatch):
    from scripts.seed import seed
    monkeypatch.delenv("SEED_ADMIN_EMAIL", raising=False)
    seed(db)
    seed(db)
    assert dict(db.execute(select(Task.task_type, func.count()).group_by(Task.task_type)).all()) == {
        "question": 30, "blitz": 30, "route": 7}


def test_push_once(client, auth, db, monkeypatch):
    from app.services import push
    from app.models import Reminder
    uid = me_id(client, auth)
    for key in ("vapid_public_key", "vapid_private_key", "vapid_subject"):
        monkeypatch.setattr(settings, key, "mock")
    sent = []
    monkeypatch.setattr(push, "webpush", lambda **kw: sent.append(kw["data"]))
    url = API + "/me/push-subscriptions"
    data = {"endpoint": "https://fcm.googleapis.com/fcm/send/test",
            "keys": {"p256dh": "A" * 87, "auth": "B" * 22}}
    sub = client.post(url, headers=auth, json=data)
    assert sub.status_code == 200, sub.text
    user = db.get(User, uid)
    user.reminders = {"enabled": True, "start": "09:00", "end": "18:00"}
    db.add(Reminder(user_id=uid, day=utcnow().date(), kind="entry", created_at=utcnow()))
    db.commit()
    push.dispatch()
    push.dispatch()
    assert len(sent) == 1
    assert client.delete(url + "/" + str(sub.json()["id"]), headers=auth).status_code == 204


def test_scope_and_absences(client, auth, db, admin):
    uid = me_id(client, auth)
    make_user(db, "boss@example.com", "manager")
    boss = login(client, "boss@example.com")
    path = f"{API}/manager/employees/{uid}/attendance"
    assert client.get(path, headers=boss).status_code == 404
    assert client.get(path, headers=admin).status_code == 200
    data = {"user_id": uid, "date": "2026-11-02"}
    assert client.post(API + "/attendance/check", headers=boss, json=data).status_code == 403
    assert client.post(API + "/attendance/check", headers=auth, json=data).json()["status"] == "unknown"
    assert client.post(f"{API}/admin/users/{uid}/absences", headers=admin, json={
        "date_from": data["date"], "date_to": data["date"], "attendance_status": "sick_leave",
        "absence_reason": "Больничный"}).status_code == 200
    assert client.post(API + "/attendance/check", headers=auth, json=data).json()["is_excused"]


def test_weekly_pause_partial_and_reset(db):
    from app.models import EmployeeWorkday
    user = make_user(db, "calendar@example.com")
    office = f.office(db)
    user.created_at = NOW - timedelta(days=60)
    start = NOW.date() - timedelta(days=37)
    for n in range(7, 16):
        db.add(EmployeeWorkday(user_id=user.id, work_date=start + timedelta(days=n),
                               attendance_status="vacation", absence_reason="Отпуск"))
    db.add(OfficeVisit(user_id=user.id, office_id=office.id, check_in_at=NOW - timedelta(days=15)))
    db.commit()
    schedule.settle(db, user, NOW, start)
    db.commit()
    assert [(w.status, w.assessed) for w in reversed(schedule.history(db, user.id))] == [
        ("missed", 10), ("excused", 0), ("missed", 20), ("present", 0), ("missed", 10)]


def test_scheduler_catchup_and_late_excuse(db, monkeypatch):
    from app.models import EmployeeWorkday
    user = make_user(db, "late@example.com")
    start = NOW.date() - timedelta(days=23)
    user.created_at = NOW - timedelta(days=30)
    db.commit()
    monkeypatch.setattr(settings, "penalties_start", start)
    monkeypatch.setattr(schedule, "utcnow", lambda: NOW)
    schedule.tick()
    schedule.tick()
    assert len(schedule.history(db, user.id)) == 3
    for i in range(7):
        db.add(EmployeeWorkday(user_id=user.id, work_date=start + timedelta(days=i),
                               attendance_status="remote"))
    db.flush()
    schedule.refund(db, user, NOW)
    assert schedule.history(db, user.id)[-1].status == "missed"
