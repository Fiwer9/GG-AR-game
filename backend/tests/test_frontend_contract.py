import base64
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from PIL import Image

from app.core.config import settings
from app.models import User
from tests import factories as f
from tests.conftest import login, make_user, me_id


def test_photo_and_goal(client, auth, db):
    item = f.shop_item(db, "Рамка", 5)
    db.commit()
    data = {"kind": "item", "id": item.id}
    assert client.put("/api/v1/me/goal", headers=auth, json=data).json() == data
    assert client.get("/api/v1/me/goal", headers=auth).json() == data
    image = BytesIO()
    Image.new("RGB", (20, 10)).save(image, "PNG")
    photo = "data:image/png;base64," + base64.b64encode(image.getvalue()).decode()
    assert client.put("/api/v1/me/photo", headers=auth, json={"photo": photo}).status_code == 204
    url = client.get("/api/v1/me", headers=auth).json()["avatar_url"]
    assert client.get(url).headers["content-type"] == "image/webp"
    assert client.delete("/api/v1/me/photo", headers=auth).status_code == 204
    assert client.get(url).status_code == 404
    assert client.delete("/api/v1/me/goal", headers=auth).status_code == 204
    assert client.get("/api/v1/me/goal", headers=auth).json() is None


def test_merch_race_and_cancel(client, auth, admin, db):
    buyer = make_user(db, "second@example.com")
    second = login(client, buyer.email)
    f.give_coins(db, me_id(client, auth), 20)
    f.give_coins(db, buyer.id, 20)
    catalog = "/api/v1/admin/achievements"
    item = client.post(catalog, headers=admin, json={"name": "Cup", "price": 20, "stock": 1}).json()

    def buy(headers):
        return client.post("/api/v1/shop/purchases", headers=headers | {"Idempotency-Key": "cup"},
                           json={"shop_item_id": item["id"]})

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(buy, (auth, second)))
    assert sorted(r.status_code for r in results) == [201, 409], [r.text for r in results]
    winner = next(i for i, r in enumerate(results) if r.status_code == 201)
    order = results[winner].json()
    assert order["balance"] == 0 and order["delivery_status"] == "pending"
    assert buy((auth, second)[winner]).json() == order | {"replayed": True}
    assert client.patch(f'{catalog}/{item["id"]}', headers=admin,
                        json={"stock": 4, "revision": 0}).status_code == 409
    for _ in range(2):
        assert client.patch(f'/api/v1/admin/deliveries/{order["purchase_id"]}', headers=admin,
                            json={"delivery_status": "cancelled", "reason": "Тест"}).status_code == 200
    assert client.get("/api/v1/me/wallet", headers=(auth, second)[winner]).json()["balance"] == 20
    assert client.get(catalog, headers=admin).json()[0]["stock"] == 1


def test_office_access_inventory_and_metrics(client, auth, db, monkeypatch):
    office_a, office_b = f.office(db, "A"), f.office(db, "B")
    staff = db.get(User, me_id(client, auth))
    staff.office_id = office_a.id
    boss = make_user(db, "office-admin@example.com", "admin")
    boss.office_id = office_b.id
    db.commit()
    headers = login(client, boss.email)
    assert client.get(f"/api/v1/admin/users/{staff.id}/inventory", headers=headers).status_code == 404
    assert client.post(f"/api/v1/admin/users/{staff.id}/coin-adjustments", headers=headers,
                       json={"amount": 10, "reason": "Тест"}).status_code == 404
    assert client.get("/api/v1/admin/users", headers=headers).json()["total"] == 1
    days = client.get("/api/v1/admin/reports/metrics", headers=headers,
                      params={"date_from": "2026-01-02", "date_to": "2026-01-03", "office_id": office_a.id}).json()
    assert len(days) == 2 and days[0]["attendance_percent"] is None
    assert client.get("/api/v1/me", headers=auth).json()["office_name"] == "A"
    assert client.get("/api/v1/me/statistics?period=week", headers=auth).status_code == 200
    monkeypatch.setattr(settings, "game_requires_visit", True)
    r = client.post("/api/v1/game-points/scan", headers=auth, json={"qr_code": "unknown"})
    assert r.json()["error"]["code"] == "OFFICE_PRESENCE_REQUIRED"


def test_scoped_demo_seed(db):
    from scripts.seed_frontend import seed

    accounts = seed(db, "contract")
    assert len(accounts) == 6
    for label in ("A", "B"):
        assert {role for office, role, *_ in accounts if office == label} == {"employee", "manager", "admin"}
        manager = db.query(User).filter_by(email=f"demo-{label.lower()}-manager-contract@example.com").one()
        employee = db.query(User).filter_by(email=f"demo-{label.lower()}-employee-contract@example.com").one()
        assert employee.office_id == manager.office_id
        from app.services.hierarchy_service import subordinate_user_ids
        assert employee.id in subordinate_user_ids(db, manager.id)
