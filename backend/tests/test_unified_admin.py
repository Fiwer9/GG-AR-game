from app.models import Department, User
from tests import factories as f
from tests.conftest import login, make_user, me_id

A = "/api/v1/admin"
AUTH = "/api/v1/auth"


def test_admin_roles_and_persisted_registration(client, admin, auth, db):
    from fastapi.testclient import TestClient
    from app.main import app

    office = f.office(db)
    first = db.query(User).filter_by(role="admin").one()
    first.office_id = office.id
    department = Department(name="Отдел A")
    other_department = Department(name="Отдел B")
    db.add_all([department, other_department])
    db.flush()
    first.department_id = department.id
    second = make_user(db, "admin-b@example.com", "admin", department_id=other_department.id)
    headers = login(client, second.email)
    baseline = client.get(A + "/settings", headers=admin).json()
    payload = {"email": "reg-new@example.com", "password": "password123",
               "first_name": "Имя", "last_name": "Фамилия", "role": "admin"}
    for value, actor, observer in ((False, admin, headers), (True, headers, admin), (False, admin, headers)):
        patch = {"self_registration_enabled": value, "reason": f"Проверка {value}"}
        assert client.patch(A + "/settings", json=patch).status_code == 401
        assert client.patch(A + "/settings", headers=auth, json=patch).status_code == 403
        result = client.patch(A + "/settings", headers=actor, json=patch)
        assert result.json() == baseline | {"self_registration_enabled": value}
        with TestClient(app) as restarted:
            assert restarted.get(A + "/settings", headers=observer).json()["self_registration_enabled"] is value
            registered = restarted.post(AUTH + "/register", json=payload | {
                "email": payload["email"] if value else "blocked@example.com"})
            assert registered.status_code == (201 if value else 403)
            if value:
                employee = {"Authorization": "Bearer " + registered.json()["access_token"]}
                profile = restarted.get("/api/v1/me", headers=employee).json()
                assert profile["role"] == "employee" and profile["office_id"] == office.id
            else:
                assert registered.json()["error"]["code"] == "REGISTRATION_DISABLED"
    log = client.get(A + "/audit-log?action=settings_updated", headers=headers).json()["items"]
    assert log[0]["details"]["self_registration_enabled"] == {"from": True, "to": False}
    assert log[1]["details"]["self_registration_enabled"] == {"from": False, "to": True}
    login(client, payload["email"])
    employee_id = me_id(client, auth)
    assert client.patch(f"{A}/users/{employee_id}", headers=admin, json={"role": "manager"}).status_code == 200
    assert client.patch(A + "/settings", headers=auth, json={"self_registration_enabled": True}).status_code == 403
    assert client.patch(f"{A}/users/{employee_id}", headers=headers, json={"role": "admin"}).status_code == 200
    assert client.get(A + "/settings", headers=auth).status_code == 200
    assert client.patch(f"{A}/users/{employee_id}", headers=headers, json={"role": "employee"}).status_code == 200
    assert client.get(A + "/settings", headers=auth).status_code == 403
