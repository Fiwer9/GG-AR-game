from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.main import app
from tests import factories as f
from tests.conftest import me_id


def test_purchase_and_equip(client, auth, db):
    item = f.shop_item(db, "Badge", 20)
    item2 = f.shop_item(db, "Badge 2", 10)
    free = f.shop_item(db, "Free", 0, "profile_title")
    db.commit()
    uid = me_id(client, auth)

    r = client.post("/api/v1/shop/purchases", headers=auth, json={"shop_item_id": item.id})
    assert r.status_code == 409
    assert r.json()["error"] == {"code": "INSUFFICIENT_BALANCE", "message": "Недостаточно Альфа-коинов",
                                 "details": {"required": 20, "available": 0}}

    f.give_coins(db, uid, 50)
    h = {**auth, "Idempotency-Key": "k1"}
    r = client.post("/api/v1/shop/purchases", headers=h, json={"shop_item_id": item.id})
    assert r.status_code == 201 and r.json()["balance"] == 30
    r2 = client.post("/api/v1/shop/purchases", headers=h, json={"shop_item_id": item.id})
    assert r2.status_code == 200 and r2.json()["replayed"] is True and r2.json()["balance"] == 30

    r = client.post("/api/v1/shop/purchases", headers=auth, json={"shop_item_id": item.id})
    assert r.status_code == 409 and r.json()["error"]["code"] == "ITEM_ALREADY_OWNED"

    catalog = {i["id"]: i for i in client.get("/api/v1/shop/items", headers=auth).json()}
    assert catalog[item.id]["is_owned"] is True and catalog[item.id]["can_purchase"] is False
    assert catalog[item2.id]["can_purchase"] is True

    client.post("/api/v1/shop/purchases", headers=auth, json={"shop_item_id": item2.id})
    r = client.post("/api/v1/shop/purchases", headers=auth, json={"shop_item_id": free.id})
    assert r.status_code == 201 and r.json()["purchase_id"] is None and r.json()["price_paid"] == 0

    inv = {i["shop_item_id"]: i["id"] for i in client.get("/api/v1/me/inventory", headers=auth).json()}
    assert client.patch(f"/api/v1/me/inventory/{inv[item.id]}", headers=auth, json={"is_equipped": True}).status_code == 200
    client.patch(f"/api/v1/me/inventory/{inv[item2.id]}", headers=auth, json={"is_equipped": True})
    equipped = [i["shop_item_id"] for i in client.get("/api/v1/me/inventory", headers=auth).json() if i["is_equipped"]]
    assert equipped == [item2.id]
    me = client.get("/api/v1/me", headers=auth).json()
    assert [e["shop_item_id"] for e in me["equipped_items"]] == [item2.id]

    stats = client.get("/api/v1/me/statistics", headers=auth).json()
    assert stats["coins_spent_total"] == 30 and stats["items_purchased"] == 3


def test_concurrent_purchases_charge_once(client, auth, db):
    item = f.shop_item(db, "Badge", 20)
    db.commit()
    item_id = item.id
    f.give_coins(db, me_id(client, auth), 100)

    def buy(_):
        with TestClient(app) as c:
            return c.post("/api/v1/shop/purchases", headers=auth, json={"shop_item_id": item_id}).status_code

    with ThreadPoolExecutor(5) as pool:
        codes = list(pool.map(buy, range(5)))
    assert sorted(codes) == [201, 409, 409, 409, 409]
    assert client.get("/api/v1/me/wallet", headers=auth).json()["balance"] == 80


def _check_in(client, auth, db):
    from app.services.qr_service import make_office_entry_code
    o = f.office(db)
    db.commit()
    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": make_office_entry_code(o.id)})
    assert r.status_code == 201


def test_fortune_wheel_requires_office(client, auth, db):
    f.give_coins(db, me_id(client, auth), 100)
    s = client.get("/api/v1/fortune-wheel/state", headers=auth).json()
    assert s["in_office"] is False and s["can_spin"] is False
    r = client.post("/api/v1/fortune-wheel/spins", headers=auth, json={"request_id": "x"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "OFFICE_PRESENCE_REQUIRED"
    assert client.get("/api/v1/me/wallet", headers=auth).json()["balance"] == 100


def test_fortune_wheel(client, auth, db):
    _check_in(client, auth, db)
    s = client.get("/api/v1/fortune-wheel/state", headers=auth).json()
    assert s["in_office"] is True and s["next_spin_price"] == 10 and s["max_spins_per_day"] == 5
    assert s["can_spin"] is False  # баланс 0

    r = client.post("/api/v1/fortune-wheel/spins", headers=auth, json={"request_id": "spin-0"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "INSUFFICIENT_BALANCE"

    f.give_coins(db, me_id(client, auth), 1000)
    r = client.post("/api/v1/fortune-wheel/spins", headers=auth, json={"request_id": "spin-1"})
    assert r.status_code == 200 and r.json()["price_paid"] == 10 and r.json()["spin_number"] == 1
    r2 = client.post("/api/v1/fortune-wheel/spins", headers=auth, json={"request_id": "spin-1"})
    assert r2.json()["replayed"] is True and r2.json()["spin_id"] == r.json()["spin_id"]

    prices = [10]
    for n in range(2, 6):
        r = client.post("/api/v1/fortune-wheel/spins", headers={**auth, "Idempotency-Key": f"spin-{n}"})
        assert r.status_code == 200, r.text
        prices.append(r.json()["price_paid"])
    assert prices == [10, 20, 40, 70, 110]

    r = client.post("/api/v1/fortune-wheel/spins", headers=auth, json={"request_id": "spin-6"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "SPIN_NOT_AVAILABLE"
    stats = client.get("/api/v1/me/statistics", headers=auth).json()
    assert stats["fortune_wheel_spins"] == 5 and stats["fortune_wheel_coins_spent"] == 250
    assert client.post("/api/v1/fortune-wheel/spins", headers=auth, json={}).status_code == 400
