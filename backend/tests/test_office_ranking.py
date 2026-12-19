from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.models import OfficeVisit, User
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
