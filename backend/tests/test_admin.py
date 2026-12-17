from datetime import date, timedelta

from app.utils.time import business_today, utcnow
from tests import factories as f
from tests.conftest import login, make_user, me_id, register

A = "/api/v1/admin"


def test_admin_only(client, auth):
    r = client.get(f"{A}/users", headers=auth)
    assert r.status_code == 403 and r.json()["error"]["code"] == "FORBIDDEN"
    assert client.get(f"{A}/users").status_code == 401


def test_users_and_registration_toggle(client, admin):
    r = client.patch(f"{A}/settings", headers=admin, json={"self_registration_enabled": False, "reason": "ТЗ v4"})
    assert r.status_code == 200 and r.json()["self_registration_enabled"] is False
    r = client.post("/api/v1/auth/register", json={
        "email": "x@example.com", "password": "password123", "first_name": "X", "last_name": "Y"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "REGISTRATION_DISABLED"

    dept = client.post(f"{A}/departments", headers=admin, json={"name": "IT"}).json()
    r = client.post(f"{A}/users", headers=admin, json={
        "email": "New@Example.com", "password": "password123", "first_name": "Анна", "last_name": "Иванова",
        "department_id": dept["id"]})
    assert r.status_code == 201, r.text
    uid = r.json()["id"]
    user = login(client, "new@example.com")
    assert client.get("/api/v1/me", headers=user).json()["department"]["name"] == "IT"

    r = client.patch(f"{A}/users/{uid}", headers=admin, json={"is_active": False, "reason": "увольнение"})
    assert r.json()["is_active"] is False
    assert client.get("/api/v1/me", headers=user).status_code == 401

    listing = client.get(f"{A}/users", headers=admin, params={"q": "иванова"}).json()
    assert listing["total"] == 1
    detail = client.get(f"{A}/users/{uid}", headers=admin).json()
    assert detail["department_history"][0]["department_name"] == "IT"

    log = client.get(f"{A}/audit-log", headers=admin).json()
    actions = {i["action"] for i in log["items"]}
    assert {"settings_updated", "department_created", "user_created", "user_updated"} <= actions


def test_coin_adjustment(client, admin, auth):
    uid = me_id(client, auth)
    r = client.post(f"{A}/users/{uid}/coin-adjustments", headers=admin, json={"amount": 50, "reason": "компенсация"})
    assert r.status_code == 201 and r.json()["balance"] == 50
    r = client.post(f"{A}/users/{uid}/coin-adjustments", headers=admin, json={"amount": -80, "reason": "ошибка"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "INSUFFICIENT_BALANCE"
    r = client.post(f"{A}/users/{uid}/coin-adjustments", headers=admin, json={"amount": -20, "reason": "ошибка"})
    assert r.json()["balance"] == 30
    w = client.get(f"{A}/users/{uid}/wallet", headers=admin).json()
    assert [t["transaction_type"] for t in w["transactions"]["items"]] == ["adjustment", "adjustment"]
    txs = client.get("/api/v1/me/coin-transactions", headers=auth).json()
    assert txs["items"][0]["amount"] == -20


def test_game_constructor_end_to_end(client, admin, auth):
    office = client.post(f"{A}/offices", headers=admin, json={"name": "Тест", "timezone": "Europe/Moscow"}).json()
    assert office["entry_qr_code"].startswith("GGAR-OFFICE-") and office["exit_qr_code"].startswith("GGAR-OFFICE-EXIT-")
    assert client.post(f"{A}/offices", headers=admin, json={"name": "X", "timezone": "Mars/Base"}).status_code == 400

    p1 = client.post(f"{A}/game-points", headers=admin,
                     json={"office_id": office["id"], "name": "Столовая", "zone_name": "Столовая", "floor": "1"}).json()
    p2 = client.post(f"{A}/game-points", headers=admin,
                     json={"office_id": office["id"], "name": "Спортзал", "zone_name": "Спортзал"}).json()
    r = client.get(f"{A}/game-points/{p1['id']}/qr", headers=admin)
    assert r.status_code == 200 and r.headers["content-type"].startswith("image/svg")
    r = client.get(f"{A}/game-points/{p1['id']}/qr", headers=admin, params={"format": "png"})
    assert r.content[:4] == b"\x89PNG"

    bad = client.post(f"{A}/tasks", headers=admin, json={"title": "bad", "task_type": "question", "questions": [
        {"text": "?", "options": [{"text": "a", "is_correct": True}, {"text": "b", "is_correct": True}]}]})
    assert bad.status_code == 400
    task = client.post(f"{A}/tasks", headers=admin, json={
        "title": "Где столовая?", "task_type": "question", "reward_coins": 12,
        "questions": [{"text": "Этаж?", "options": [{"text": "1", "is_correct": True}, {"text": "2"}]}],
        "repeat_rule": {"cooldown_days": 0}}).json()
    r = client.post(f"{A}/tasks/{task['id']}/game-points", headers=admin, json={"office_id": office["id"]})
    assert len(r.json()["game_points"]) == 2

    a = client.post("/api/v1/game-points/scan", headers=auth, json={"qr_code": p1["qr_code"]}).json()["assignment"]
    q = a["questions"][0]
    correct = next(o["id"] for o in q["options"] if o["text"] == "1")
    r = client.post(f"/api/v1/game/assignments/{a['id']}/complete", headers=auth,
                    json={"answers": [{"question_id": q["id"], "option_id": correct}]})
    assert r.json()["coins_awarded"] == 12  # индивидуальная награда задания

    # выданное задание: вопросы менять нельзя, удалять нельзя
    r = client.patch(f"{A}/tasks/{task['id']}", headers=admin, json={"questions": [
        {"text": "?", "options": [{"text": "a", "is_correct": True}, {"text": "b"}]}]})
    assert r.status_code == 409 and r.json()["error"]["code"] == "TASK_IN_USE"
    assert client.delete(f"{A}/tasks/{task['id']}", headers=admin).status_code == 409
    assert client.patch(f"{A}/tasks/{task['id']}", headers=admin, json={"is_active": False}).json()["is_active"] is False

    route = client.post(f"{A}/tasks", headers=admin, json={"title": "Маршрут", "task_type": "route"}).json()
    r = client.put(f"{A}/tasks/{route['id']}/route-points", headers=admin, json={"game_point_ids": [p2["id"], p1["id"]]})
    assert [p["route_step"] for p in r.json()["game_points"]] == [1, 2]
    assert r.json()["game_points"][0]["id"] == p2["id"]

    special = client.post(f"{A}/tasks", headers=admin, json={
        "title": "Спец", "task_type": "other", "reward_coins": 50,
        "questions": [{"text": "?", "options": [{"text": "a", "is_correct": True}, {"text": "b"}]}]})
    assert special.status_code == 400


def test_settings_change_rewards_and_limit(client, admin, auth, db):
    o = f.office(db)
    p = f.point(db, o.id, "P1")
    t, correct = f.question_task(db, "Q")
    f.link(db, p, t)
    db.commit()
    r = client.patch(f"{A}/settings", headers=admin, json={
        "daily_game_coin_limit": 8, "rewards": {"question": 20}})
    assert r.json()["rewards"]["question"] == 20 and r.json()["rewards"]["route_step"] == 10
    a = client.post("/api/v1/game-points/scan", headers=auth, json={"qr_code": "P1"}).json()["assignment"]
    r = client.post(f"/api/v1/game/assignments/{a['id']}/complete", headers=auth,
                    json={"answers": [{"question_id": q, "option_id": o_} for q, o_ in correct.items()]}).json()
    assert r["reward_requested"] == 20 and r["coins_awarded"] == 8 and r["daily_limit_reached"] is True
    assert client.get("/api/v1/me/wallet", headers=auth).json()["daily_game_limit"] == 8

    bad = client.patch(f"{A}/settings", headers=admin, json={"fortune_wheel": {"prices": [-1]}})
    assert bad.status_code == 400 and bad.json()["error"]["code"] == "INVALID_SETTINGS"


def test_visits_admin_and_reports(client, admin, auth, db):
    from app.services.qr_service import make_office_entry_code, make_office_exit_code
    o = f.office(db, "Главный")
    db.commit()
    uid = me_id(client, auth)
    client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": make_office_entry_code(o.id)})
    r = client.post("/api/v1/office-visits/check-out", headers=auth, json={"qr_code": make_office_exit_code(o.id + 1)})
    assert r.status_code == 400
    r = client.post("/api/v1/office-visits/check-out", headers=auth, json={"qr_code": make_office_exit_code(o.id)})
    assert r.status_code == 200 and r.json()["status"] == "closed"
    visit_id = r.json()["id"]

    now = utcnow()
    r = client.patch(f"{A}/office-visits/{visit_id}", headers=admin, json={
        "check_in_at": (now - timedelta(hours=8)).isoformat(), "check_out_at": (now - timedelta(hours=1)).isoformat()})
    assert r.status_code == 422  # причина обязательна
    r = client.patch(f"{A}/office-visits/{visit_id}", headers=admin, json={
        "check_in_at": (now - timedelta(hours=8)).isoformat(), "check_out_at": (now - timedelta(hours=1)).isoformat(),
        "reason": "забыл отметить выход"})
    assert r.status_code == 200 and r.json()["status"] == "corrected" and r.json()["duration_seconds"] == 7 * 3600

    week_ago = now - timedelta(days=8)
    r = client.post(f"{A}/office-visits", headers=admin, json={
        "user_id": uid, "office_id": o.id, "check_in_at": week_ago.isoformat(),
        "check_out_at": (week_ago + timedelta(hours=2)).isoformat(), "reason": "QR не сработал"})
    assert r.status_code == 201 and r.json()["detection_method"] == "admin"

    today = business_today()
    period = {"date_from": str(today - timedelta(days=30)), "date_to": str(today)}
    rows = client.get(f"{A}/reports/visits", headers=admin, params=period).json()
    assert len(rows) == 2 and all(r_["user_id"] == uid for r_ in rows)
    csv = client.get(f"{A}/reports/visits", headers=admin, params={**period, "format": "csv"})
    assert csv.headers["content-type"].startswith("text/csv")
    assert "Сотрудник" in csv.content.decode("utf-8-sig").splitlines()[0]

    summary = client.get(f"{A}/reports/users-summary", headers=admin, params={**period, "user_id": uid}).json()
    assert summary[0]["visits_count"] == 2 and summary[0]["office_time_seconds"] == 9 * 3600
    assert summary[0]["weeks_without_visit"] >= 1

    # согласованное отсутствие делает пропущенные недели уважительными
    r = client.post(f"{A}/users/{uid}/absences", headers=admin, json={
        "date_from": period["date_from"], "date_to": str(today), "attendance_status": "vacation",
        "absence_reason": "Отпуск"})
    assert r.status_code == 200 and len(r.json()) == 31
    s2 = client.get(f"{A}/reports/users-summary", headers=admin, params={**period, "user_id": uid}).json()[0]
    assert s2["weeks_without_visit"] == 0 and s2["weeks_without_visit_excused"] >= 1

    act = client.get(f"{A}/reports/activity", headers=admin, params=period).json()
    assert act["active_users"] == 1 and len(act["days"]) == 31
    assert client.get(f"{A}/reports/visits", headers=admin,
                      params={"date_from": str(today), "date_to": str(today - timedelta(days=1))}).status_code == 400

    entries = client.get(f"{A}/audit-log", headers=admin, params={"target_type": "office_visit"}).json()
    assert {e["action"] for e in entries["items"]} == {"visit_corrected", "visit_created"}
    assert any(e["reason"] == "забыл отметить выход" for e in entries["items"])


def test_wheel_physical_prize_delivery(client, admin, auth, db):
    from app.services.qr_service import make_office_entry_code
    o = f.office(db)
    db.commit()
    client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": make_office_entry_code(o.id)})
    f.give_coins(db, me_id(client, auth), 100)
    prizes = [{"id": "hoodie", "type": "physical", "label": "Худи", "weight": 1, "quantity_limit": 1,
               "limit_period": "year"},
              {"id": "nothing", "type": "nothing", "label": "Пусто", "weight": 1, "is_active": False}]
    r = client.patch(f"{A}/settings", headers=admin, json={"fortune_wheel": {"prizes": prizes}})
    assert r.status_code == 200, r.text

    r = client.post("/api/v1/fortune-wheel/spins", headers=auth, json={"request_id": "a"})
    assert r.json()["prize"]["id"] == "hoodie" and r.json()["delivery_status"] == "pending"
    # лимит количества исчерпан — приз больше не выпадает
    r2 = client.post("/api/v1/fortune-wheel/spins", headers=auth, json={"request_id": "b"})
    assert r2.status_code == 409 and r2.json()["error"]["code"] == "SPIN_NOT_AVAILABLE"
    assert client.get("/api/v1/me/wallet", headers=auth).json()["balance"] == 90  # вторая попытка не списана

    stock = {p["id"]: p for p in client.get(f"{A}/fortune-wheel/prizes", headers=admin).json()}
    assert stock["hoodie"]["awarded"] == 1 and stock["hoodie"]["remaining"] == 0

    today = str(business_today())
    pending = client.get(f"{A}/fortune-wheel/spins", headers=admin, params={
        "date_from": today, "date_to": today, "prize_type": "physical", "delivery_status": "pending"}).json()
    assert len(pending) == 1
    r = client.patch(f"{A}/fortune-wheel/spins/{pending[0]['spin_id']}", headers=admin,
                     json={"delivery_status": "delivered", "reason": "выдано на ресепшн"})
    assert r.json()["delivery_status"] == "delivered"
    stats = client.get("/api/v1/me/statistics", headers=auth).json()
    assert stats["fortune_wheel_physical_prizes"][0]["delivery_status"] == "delivered"


def test_shop_and_milestones_admin(client, admin, auth, db):
    r = client.post(f"{A}/shop-items", headers=admin, json={"name": "Шапка", "category": "hat", "price": 10})
    assert r.status_code == 400
    item = client.post(f"{A}/shop-items", headers=admin,
                       json={"name": "Рамка", "category": "avatar_frame", "price": 10}).json()
    f.give_coins(db, me_id(client, auth), 10)
    assert client.post("/api/v1/shop/purchases", headers=auth, json={"shop_item_id": item["id"]}).status_code == 201
    assert client.delete(f"{A}/shop-items/{item['id']}", headers=admin).status_code == 409
    r = client.patch(f"{A}/shop-items/{item['id']}", headers=admin, json={"price": 15, "is_active": False})
    assert r.json()["price"] == 15 and r.json()["owners_count"] == 1
    assert all(i["id"] != item["id"] for i in client.get("/api/v1/shop/items", headers=auth).json())

    m = client.post(f"{A}/milestones", headers=admin, json={"required_days": 1, "reward_coins": 7}).json()
    assert client.post(f"{A}/milestones", headers=admin, json={"required_days": 1, "reward_coins": 1}).status_code == 409
    from app.services.qr_service import make_office_entry_code
    o = f.office(db)
    db.commit()
    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": make_office_entry_code(o.id)})
    assert r.json()["milestone_rewards"][0]["reward_coins"] == 7
    assert client.delete(f"{A}/milestones/{m['id']}", headers=admin).status_code == 409


def test_manager_hierarchy(client, admin, db):
    # IT (руководитель top) -> в IT состоит lead, который руководит Backend; dev — в Backend. Юристы — отдельно.
    top = make_user(db, "top@example.com", "manager")
    lead = make_user(db, "lead@example.com")
    lawyer_boss = make_user(db, "lawboss@example.com", "manager")
    it = client.post(f"{A}/departments", headers=admin, json={"name": "IT", "manager_id": top.id}).json()
    backend = client.post(f"{A}/departments", headers=admin, json={"name": "Backend", "manager_id": lead.id}).json()
    legal = client.post(f"{A}/departments", headers=admin, json={"name": "Legal", "manager_id": lawyer_boss.id}).json()
    assert backend["manager"]["id"] == lead.id
    client.patch(f"{A}/users/{lead.id}", headers=admin, json={"department_id": it["id"]})
    dev = make_user(db, "dev@example.com", department_id=backend["id"])
    lawyer = make_user(db, "lawyer@example.com", department_id=legal["id"])

    assert client.get(f"{A}/users/{lead.id}", headers=admin).json()["role"] == "manager"  # повышен при назначении
    chain = client.get(f"{A}/users/{dev.id}", headers=admin).json()["chain_of_command"]
    assert [c["user_id"] for c in chain] == [lead.id, top.id]
    r = client.patch(f"{A}/departments/{it['id']}", headers=admin, json={"manager_id": lead.id})
    assert r.status_code == 409  # lead уже руководит Backend

    top_h = login(client, "top@example.com")
    ids = {u["id"] for u in client.get("/api/v1/manager/employees", headers=top_h).json()["items"]}
    assert ids == {lead.id, dev.id}
    assert client.get(f"/api/v1/manager/employees/{dev.id}/statistics", headers=top_h).status_code == 200
    assert client.get(f"/api/v1/manager/employees/{lawyer.id}/statistics", headers=top_h).status_code == 404

    lead_h = login(client, "lead@example.com")
    ids = {u["id"] for u in client.get("/api/v1/manager/employees", headers=lead_h).json()["items"]}
    assert ids == {dev.id}

    dev_h = login(client, "dev@example.com")
    assert client.get("/api/v1/manager/employees", headers=dev_h).status_code == 403
    today = str(business_today())
    r = client.get("/api/v1/manager/reports/users-summary", headers=top_h, params={"date_from": today, "date_to": today})
    assert {x["user_id"] for x in r.json()} == {lead.id, dev.id}
