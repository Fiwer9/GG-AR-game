from app.models import Department, ShopPurchase, User
from tests import factories as f
from tests.conftest import login, make_user, me_id

A = "/api/v1/admin"
AUTH = "/api/v1/auth"


def test_delete_user_revokes_token_and_preserves_record(client, admin, auth, db):
    from app.models import Wallet

    uid = me_id(client, auth)
    admin_uid = me_id(client, admin)
    f.give_coins(db, uid, 7)
    route = f"{A}/users/{uid}"
    assert client.delete(route, headers=auth).status_code == 403
    assert client.delete(f"{A}/users/{admin_uid}", headers=admin).status_code == 409
    dept = Department(name="Подчинённые", manager_id=uid)
    db.add(dept)
    db.commit()
    assert client.delete(route, headers=admin).json()["error"]["code"] == "USER_IS_DEPARTMENT_MANAGER"
    dept.manager_id = None
    db.commit()
    assert client.delete(route, headers=admin).status_code == 204
    assert client.delete(route, headers=admin).status_code == 404
    assert client.patch(route, headers=admin, json={"is_active": True}).status_code == 404
    assert client.get("/api/v1/me", headers=auth).status_code == 401
    assert db.query(Wallet).filter_by(user_id=uid).one().balance == 7
    assert client.get(A + "/users?is_active=false", headers=admin).json()["total"] == 0


def test_delete_point_checks_routes_and_qr(client, admin, auth, db):
    office = f.office(db)
    a, b, c = [f.point(db, office.id, code) for code in ("DEL-A", "DEL-B", "DEL-C")]
    route = f.route_task(db, "Нужный маршрут", [a, b])
    db.commit()
    point_url = f"{A}/game-points/{a.id}"
    conflict = client.delete(point_url, headers=admin)
    assert conflict.status_code == 409 and "Нужный маршрут" in conflict.json()["error"]["message"]
    assert client.put(f"{A}/tasks/{route.id}/route-points", headers=admin,
                      json={"game_point_ids": [b.id, c.id]}).status_code == 200
    assert client.delete(point_url, headers=admin).status_code == 204
    assert client.patch(point_url, headers=admin, json={"is_active": True}).status_code == 404
    assert client.post("/api/v1/game-points/scan", headers=auth, json={"qr_code": "DEL-A"}).status_code == 400
    assert client.get(point_url + "/qr", headers=admin).status_code == 404


def test_delete_merch_checks_active_prizes_and_keeps_delivery(client, admin, auth, db):
    f.give_coins(db, me_id(client, auth), 10)
    item = client.post(A + "/achievements", headers=admin,
                       json={"name": "Кружка", "stock": 2, "price": 5}).json()
    path = A + f'/achievements/{item["id"]}'
    prize = {"id": "cup", "label": "Кружка", "type": "physical", "weight": 1, "shop_item_id": item["id"]}
    assert client.patch(A + "/settings", headers=admin, json={"fortune_wheel": {"prizes": [prize]}}).status_code == 200
    assert client.delete(path, headers=admin).json()["error"]["code"] == "MERCH_USED_AS_PRIZE"
    order = client.post("/api/v1/shop/purchases", headers=auth | {"Idempotency-Key": "cup"},
                        json={"shop_item_id": item["id"]}).json()
    assert client.patch(A + "/settings", headers=admin, json={"fortune_wheel": {"prizes": [
        {"id": "coins", "label": "Коины", "type": "coins", "value": 1, "weight": 1}]}}).status_code == 200
    assert client.delete(path, headers=admin).status_code == 204
    assert client.patch(path, headers=admin, json={"is_active": True}).status_code == 404
    assert client.get(A + "/achievements", headers=admin).json() == []
    assert client.get("/api/v1/shop/achievements", headers=auth).json() == []
    result = client.patch(f'{A}/deliveries/{order["purchase_id"]}', headers=admin,
                          json={"delivery_status": "delivered", "reason": "Передано"})
    assert result.status_code == 200, result.text
    assert db.get(ShopPurchase, order["purchase_id"]).delivery_status == "delivered"


def test_pending_route_keeps_point_when_catalog_route_is_deleted(client, admin, auth, db):
    office = f.office(db)
    a, b = [f.point(db, office.id, code) for code in ("PENDING-A", "PENDING-B")]
    route = f.route_task(db, "Начатый маршрут", [a, b])
    db.commit()
    scan = lambda qr: client.post("/api/v1/game-points/scan", headers=auth, json={"qr_code": qr})
    started = scan("PENDING-A").json()
    assert started["status"] == "assigned"
    assert client.delete(f"{A}/tasks/{route.id}", headers=admin).status_code == 204
    point_url = f"{A}/game-points/{b.id}"
    blocked = client.delete(point_url, headers=admin)
    assert blocked.status_code == 409 and blocked.json()["error"]["details"]["route_title"] == "Начатый маршрут"
    step = client.post(f'{A.removesuffix("/admin")}/game-routes/{started["assignment"]["id"]}/scan',
                       headers=auth, json={"qr_code": "PENDING-B"})
    assert step.json()["route_step"]["route_completed"]
    assert client.delete(point_url, headers=admin).status_code == 204
