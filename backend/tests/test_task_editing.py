from tests import factories as f
from tests.conftest import register

API = "/api/v1"


def scan(client, headers, code):
    return client.post(API + "/game-points/scan", headers=headers, json={"qr_code": code}).json()


def answer(client, headers, assignment, option):
    question = assignment["questions"][0]
    return client.post(f'{API}/game/assignments/{assignment["id"]}/answers', headers=headers,
                       json={"question_id": question["id"], "option_id": option})


def test_same_id_new_questions_delete_and_continue(client, admin, auth, db):
    other = register(client, "fresh@example.com")
    third = register(client, "after-delete@example.com")
    office = f.office(db)
    point = f.point(db, office.id, "EDIT")
    task, correct = f.question_task(db, "Первое название")
    f.link(db, point, task)
    db.commit()
    old = scan(client, auth, "EDIT")["assignment"]
    endpoint = f"{API}/admin/tasks/{task.id}"
    for title in ("Второе название", "Третье название"):
        edit = client.patch(endpoint, headers=admin, json={"title": title})
        assert edit.status_code == 200, edit.text
        assert edit.json()["id"] == task.id and len(edit.json()["game_points"]) == 1
        assert edit.json()["questions"][0]["id"] == old["questions"][0]["id"]
    invalid = {"title": "Не сохранять", "questions": [
        {"text": "Неверный вопрос", "options": [{"text": "A"}, {"text": "B"}]}]}
    assert client.patch(endpoint, headers=admin, json=invalid).status_code == 400
    assert client.get(endpoint, headers=admin).json()["title"] == "Третье название"
    edit = client.patch(endpoint, headers=admin, json={"reward_coins": 15, "questions": [
        {"text": "Новый вопрос", "options": [{"text": "A"}, {"text": "B", "is_correct": True}]}]})
    assert edit.status_code == 200, edit.text
    assert client.patch(endpoint, headers=auth, json={"title": "Нет доступа"}).status_code == 403
    assert client.delete(endpoint, headers=auth).status_code == 403
    new = scan(client, other, "EDIT")["assignment"]
    assert client.delete(endpoint, headers=admin).status_code == 204
    assert client.delete(endpoint, headers=admin).status_code == 404
    assert client.get(endpoint, headers=admin).status_code == 404
    assert client.get(API + "/admin/tasks?is_active=false", headers=admin).json() == []
    assert client.get(f"{API}/admin/game-points/{point.id}", headers=admin).json()["tasks"] == []
    assert scan(client, third, "EDIT")["status"] == "no_task_available"
    assert answer(client, auth, old, next(iter(correct.values()))).json()["coins_awarded"] == 10
    option = next(o["id"] for o in new["questions"][0]["options"] if o["text"] == "B")
    assert answer(client, other, new, option).json()["coins_awarded"] == 15
    assert answer(client, other, new, option).json()["coins_awarded"] == 0
    assert client.get(API + "/me/game-activity", headers=auth).json()["items"][0]["task_title"] == "Первое название"


def test_route_reordered_without_changing_existing_progress(client, admin, auth, db):
    other = register(client, "route-new@example.com")
    office = f.office(db)
    a, b, c = [f.point(db, office.id, code) for code in ("ROUTE-A", "ROUTE-B", "ROUTE-C")]
    task = f.route_task(db, "Маршрут", [a, b, c])
    db.commit()
    old = scan(client, auth, "ROUTE-A")["assignment"]
    edit = client.put(f"{API}/admin/tasks/{task.id}/route-points", headers=admin,
                      json={"game_point_ids": [a.id, c.id, b.id]})
    assert edit.status_code == 200, edit.text
    new = scan(client, other, "ROUTE-A")["assignment"]
    assert new["route"]["next_point"]["id"] == c.id
    route_path = f'{API}/game-routes/{old["id"]}/scan'
    assert client.post(route_path, headers=auth, json={"qr_code": "ROUTE-B"}).json()["assignment"]["route"]["next_point"]["id"] == c.id
    assert client.post(route_path, headers=auth, json={"qr_code": "ROUTE-C"}).json()["route_step"]["route_completed"]
