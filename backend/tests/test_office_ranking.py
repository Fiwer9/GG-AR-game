from datetime import datetime, timedelta, timezone

from app.api.v1.endpoints.ranking import three_year_start
from app.core.config import settings
from app.models import OfficeVisit, User
from app.services import attendance_metrics
from tests import factories
from tests.conftest import login, make_user

API = "/api/v1"


def test_office_admin_sections(client, db, monkeypatch):
    monkeypatch.setattr(settings, "global_admin_enabled", False)
    office = factories.office(db)
    admin = make_user(db, "office@example.com", "admin")
    admin.office_id = office.id
    db.commit()
    headers = login(client, admin.email)
    dates = "?date_from=2026-12-01&date_to=2026-12-20"
    for path in (
        "/users", "/departments", "/office-visits" + dates, "/offices", "/qr-devices", "/game-points",
        "/tasks", "/shop-items", "/achievements", "/deliveries" + dates, "/milestones",
        "/fortune-wheel/spins" + dates, "/fortune-wheel/prizes", "/reports/users-summary" + dates,
        "/reports/visits" + dates, "/reports/activity" + dates, "/reports/metrics" + dates,
        "/settings", "/audit-log",
    ):
        res = client.get(API + "/admin" + path, headers=headers)
        assert res.status_code == 200, (path, res.text)
    dept = client.post(API + "/admin/departments", headers=headers, json={"name": "Тест"}).json()
    payload = {"first_name": "Анна", "last_name": "Иванова", "email": "office-member@example.com",
               "password": "password123", "department_id": dept["id"]}
    employee = client.post(API + "/admin/users", headers=headers, json=payload)
    assert employee.status_code == 201, employee.text
    assert employee.json()["office"]["id"] == office.id
    employee_url = API + "/admin/users/" + str(employee.json()["id"])
    assert client.patch(employee_url, headers=headers, json={"role": "manager"}).status_code == 200
    assert client.patch(employee_url, headers=headers, json={"role": "admin"}).status_code == 403
    assert client.patch(API + f"/admin/users/{admin.id}", headers=headers, json={"role": "employee"}).status_code == 403
    assert client.patch(API + f'/admin/departments/{dept["id"]}', headers=headers, json={
        "manager_id": employee.json()["id"], "description": "Новый отдел"}).status_code == 200
    assert client.patch(API + "/admin/settings", headers=headers, json={
        "daily_game_coin_limit": 75, "reason": "Пилот"}).status_code == 200
    assert client.patch(API + "/admin/settings", headers=headers, json={
        "self_registration_enabled": False, "reason": "Пилот"}).status_code == 403


def test_leaderboard_uses_profile_calendar_and_competition_rank(client, db, monkeypatch):
    now = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)
    monkeypatch.setattr(attendance_metrics, "utcnow", lambda: now)
    office = factories.office(db)
    people = []
    for i, days in enumerate((5, 4, 4, 3)):
        user = make_user(db, f"rank-{i}@example.com")
        user.office_id, user.created_at = office.id, now - timedelta(days=30)
        for offset in list(range(days)) + [0]:
            db.add(OfficeVisit(user_id=user.id, office_id=office.id,
                               check_in_at=now - timedelta(days=5-offset),
                               check_out_at=now - timedelta(days=5-offset, hours=-1), status="closed"))
        db.commit()
        people.append(user)
    monkeypatch.setattr(settings, "leaderboard_participant_ids", [u.id for u in people])
    headers = login(client, people[1].email)
    assert client.get(API + "/leaderboard", headers=headers).status_code == 403
    monkeypatch.setattr(settings, "leaderboard_enabled", True)
    assert client.get(API + "/leaderboard").status_code == 401
    result = client.get(API + "/leaderboard", headers=headers)
    assert result.headers["cache-control"] == "private, no-store"
    items = result.json()["items"]
    assert [r["rank"] for r in items] == [1, 2, 2, 4]
    assert [r["attendance_percent"] for r in items] == [100, 80, 80, 60]
    own, = [r for r in items if r["is_me"]]
    assert set(own) == {"rank", "name", "attendance_percent", "coins_earned", "tasks_completed", "is_me"}
    assert client.get(API + "/me/statistics?period=week", headers=headers).json()["attendance_percent"] == own["attendance_percent"]
    assert client.get(API + "/leaderboard?period=bad", headers=headers).status_code == 422
    assert three_year_start(datetime(2028, 2, 29).date()).isoformat() == "2025-02-28"
