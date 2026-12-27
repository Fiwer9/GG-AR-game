from datetime import datetime, timedelta, timezone

from app.api.v1.endpoints.ranking import three_year_start
from app.core.config import settings
from app.models import EmployeeWorkday, OfficeVisit
from app.services import attendance_metrics
from tests import factories
from tests.conftest import login, make_user

API = "/api/v1"


def test_office_admin_sections(client, db):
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
               "password": "password123", "department_id": dept["id"], "office_id": office.id}
    employee = client.post(API + "/admin/users", headers=headers, json=payload)
    assert employee.status_code == 201, employee.text
    assert employee.json()["office"]["id"] == office.id
    employee_url = API + "/admin/users/" + str(employee.json()["id"])
    assert client.patch(employee_url, headers=headers, json={"role": "manager"}).status_code == 200
    assert client.patch(employee_url, headers=headers, json={"role": "admin"}).status_code == 200
    assert client.patch(API + f"/admin/users/{admin.id}", headers=headers, json={"role": "employee"}).status_code == 409
    assert client.patch(API + f'/admin/departments/{dept["id"]}', headers=headers, json={
        "manager_id": employee.json()["id"], "description": "Новый отдел"}).status_code == 200
    assert client.patch(API + "/admin/settings", headers=headers, json={
        "daily_game_coin_limit": 75, "reason": "Пилот"}).status_code == 200
    assert client.patch(API + "/admin/settings", headers=headers, json={
        "self_registration_enabled": False, "reason": "Пилот"}).status_code == 200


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
    headers = login(client, people[1].email)
    assert client.get(API + "/leaderboard", headers=headers).status_code == 403
    monkeypatch.setattr(settings, "leaderboard_enabled", True)
    assert client.get(API + "/leaderboard").status_code == 401
    result = client.get(API + "/leaderboard", headers=headers)
    assert result.headers["cache-control"] == "private, no-store"
    items = result.json()["items"]
    assert [r["rank"] for r in items] == [1, 2, 2, 4]
    assert [r["attendance_percent"] for r in items] == [100, 80, 80, 60]
    assert [r["name"] for r in items] == [f"И. rank-{i}" for i in range(4)]
    own, = [r for r in items if r["is_me"]]
    assert set(own) == {"rank", "name", "attendance_percent", "coins_earned", "tasks_completed", "is_me"}
    assert client.get(API + "/me/statistics?period=week", headers=headers).json()["attendance_percent"] == own["attendance_percent"]
    assert client.get(API + "/leaderboard?period=bad", headers=headers).status_code == 422
    assert three_year_start(datetime(2028, 2, 29).date()).isoformat() == "2025-02-28"


def test_leaderboard_tracks_office_members_and_current_workday(client, db, monkeypatch):
    # В Москве уже пятница, хотя последняя отметка ещё четверг по UTC.
    now = datetime(2026, 12, 18, 0, 30, tzinfo=timezone.utc)
    monkeypatch.setattr(attendance_metrics, "utcnow", lambda: now)
    monkeypatch.setattr(settings, "leaderboard_enabled", True)
    office = factories.office(db)
    other_office = factories.office(db, "Другой офис")
    manager = make_user(db, "manager@example.com", "manager")
    admin = make_user(db, "demo-admin@example.com", "admin")
    outsider = make_user(db, "outsider@example.com")
    without_office = make_user(db, "unassigned@example.com")
    employee = make_user(db, "employee@example.com")
    no_workdays = make_user(db, "no-workdays@example.com")
    inactive = make_user(db, "inactive@example.com")
    for user in (manager, admin, employee, no_workdays, inactive):
        user.office_id = office.id
        user.created_at = now.replace(day=14)
    outsider.office_id = other_office.id
    outsider.created_at = employee.created_at
    inactive.is_active = False
    no_workdays.created_at = now
    db.add_all([
        EmployeeWorkday(user_id=no_workdays.id, work_date=now.date(), attendance_status="vacation"),
        EmployeeWorkday(user_id=employee.id, work_date=now.date() + timedelta(days=1), is_workday=True),
    ])

    def visit(user, moment):
        db.add(OfficeVisit(user_id=user.id, office_id=office.id, check_in_at=moment,
                           check_out_at=moment + timedelta(minutes=10), status="closed"))

    for days_ago in (1, 2, 3):
        visit(employee, now - timedelta(days=days_ago))
    today_visit = now - timedelta(hours=2)
    visit(employee, today_visit)
    visit(employee, today_visit + timedelta(minutes=15))
    visit(employee, now + timedelta(days=1))
    visit(manager, now - timedelta(days=1))
    db.commit()
    employee_headers = login(client, employee.email)
    admin_headers = login(client, admin.email)
    assert employee.id == 5
    assert client.get(API + "/leaderboard", headers=login(client, without_office.email)).status_code == 409
    assert client.get(API + "/leaderboard", headers=login(client, no_workdays.email)).json() == {
        "items": [
            {"rank": rank, "name": f"И. {name}", "attendance_percent": percent,
             "coins_earned": 0, "tasks_completed": 0, "is_me": False}
            for rank, (name, percent) in enumerate(
                (("employee", 80), ("manager", 20), ("demo-admin", 0)), 1
            )
        ]
    }
    for period in ("week", "month", "three_years"):
        path = API + f"/leaderboard?period={period}"
        response = client.get(path, headers=employee_headers)
        assert response.status_code == 200, response.text
        items = response.json()["items"]
        assert [(row["rank"], row["attendance_percent"], row["is_me"]) for row in items] == [
            (1, 80, True), (2, 20, False), (3, 0, False),
        ]
        assert client.get(path, headers=admin_headers).json()["items"] == [
            row | {"is_me": row["name"] == "И. demo-admin"} for row in items
        ]
        if period != "three_years":
            profile = client.get(API + f"/me/statistics?period={period}", headers=employee_headers).json()
            assert profile["eligible_days"] == 5
            assert profile["attended_days"] == 4
            assert profile["attendance_percent"] == items[0]["attendance_percent"]

    newcomer = make_user(db, "newcomer@example.com")
    newcomer.office_id, newcomer.created_at = office.id, now
    db.commit()
    headers = login(client, newcomer.email)
    own, = [row for row in client.get(API + "/leaderboard", headers=headers).json()["items"] if row["is_me"]]
    assert own["attendance_percent"] == 0
    visit(newcomer, now)
    db.commit()
    assert client.get(API + "/leaderboard", headers=headers).json()["items"][0] == (
        own | {"rank": 1, "attendance_percent": 100}
    )
