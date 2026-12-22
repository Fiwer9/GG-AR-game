from tests import factories as f


def scan(client, auth, code):
    return client.post("/api/v1/game-points/scan", headers=auth, json={"qr_code": code})


def answers(correct: dict[int, int], wrong: set[int] = frozenset()):
    return {"answers": [{"question_id": q, "option_id": o + (1 if q in wrong else 0)} for q, o in correct.items()]}


def balance(client, auth):
    return client.get("/api/v1/me/wallet", headers=auth).json()["balance"]


def test_question_flow(client, auth, db):
    o = f.office(db)
    p = f.point(db, o.id, "P1")
    t, correct = f.question_task(db, "Q1")
    f.link(db, p, t)
    db.commit()

    r = scan(client, auth, "P1")
    assert r.status_code == 200 and r.json()["status"] == "assigned"
    a = r.json()["assignment"]
    assert a["task"]["type"] == "question"
    assert "is_correct" not in str(a["questions"][0]["options"])
    order = [opt["id"] for opt in a["questions"][0]["options"]]

    r2 = scan(client, auth, "P1")
    assert r2.json()["status"] == "existing" and r2.json()["assignment"]["id"] == a["id"]
    assert [opt["id"] for opt in r2.json()["assignment"]["questions"][0]["options"]] == order

    r = client.post(f"/api/v1/game/assignments/{a['id']}/complete", headers=auth, json=answers(correct))
    assert r.status_code == 200, r.text
    assert r.json()["coins_awarded"] == 10 and r.json()["bonus_awarded"] == 5
    assert balance(client, auth) == 15

    r = client.post(f"/api/v1/game/assignments/{a['id']}/complete", headers=auth, json=answers(correct))
    assert r.status_code == 409 and r.json()["error"]["code"] == "ASSIGNMENT_ALREADY_COMPLETED"
    assert balance(client, auth) == 15

    today = client.get("/api/v1/game/today", headers=auth).json()
    assert today["game_coins_earned_today"] == 15 and today["first_action_bonus_received"] is True
    hist = client.get("/api/v1/me/game-activity", headers=auth).json()
    assert hist["total"] == 1 and hist["items"][0]["coins_awarded"] == 15


def test_wrong_answer_no_reward_and_cooldown(client, auth, db):
    o = f.office(db)
    p1, p2 = f.point(db, o.id, "P1"), f.point(db, o.id, "P2")
    t, correct = f.question_task(db, "Q1")
    f.link(db, p1, t)
    f.link(db, p2, t)
    db.commit()

    a = scan(client, auth, "P1").json()["assignment"]
    r = client.post(f"/api/v1/game/assignments/{a['id']}/complete", headers=auth,
                    json=answers(correct, wrong=set(correct)))
    assert r.json()["coins_awarded"] == 0 and r.json()["status"] == "failed"
    assert balance(client, auth) == 0
    # тот же вопрос не повторяется 30 дней
    assert scan(client, auth, "P2").json()["status"] == "no_task_available"


def test_other_user_cannot_see_assignment(client, auth, db):
    from tests.conftest import register
    o = f.office(db)
    p = f.point(db, o.id, "P1")
    t, _ = f.question_task(db, "Q1")
    f.link(db, p, t)
    db.commit()
    a = scan(client, auth, "P1").json()["assignment"]
    other = register(client, "other@example.com")
    assert client.get(f"/api/v1/game/assignments/{a['id']}", headers=other).status_code == 404


def test_blitz_all_correct(client, auth, db):
    o = f.office(db)
    p = f.point(db, o.id, "P1")
    t, correct = f.question_task(db, "B1", "blitz", 3)
    f.link(db, p, t)
    db.commit()
    a = scan(client, auth, "P1").json()["assignment"]
    assert len(a["questions"]) == 3
    r = client.post(f"/api/v1/game/assignments/{a['id']}/complete", headers=auth, json=answers(correct))
    assert r.json()["score"] == 3
    assert r.json()["coins_awarded"] == 20  # 3*5 + 5
    assert balance(client, auth) == 25      # + бонус первого действия


def test_blitz_partial(client, auth, db):
    o = f.office(db)
    p = f.point(db, o.id, "P1")
    t, correct = f.question_task(db, "B1", "blitz", 3)
    f.link(db, p, t)
    db.commit()
    a = scan(client, auth, "P1").json()["assignment"]
    wrong = {list(correct)[0]}
    r = client.post(f"/api/v1/game/assignments/{a['id']}/complete", headers=auth, json=answers(correct, wrong))
    assert r.json()["score"] == 2 and r.json()["coins_awarded"] == 10



def test_blitz_sequential_answers_are_ordered_and_idempotent(client, auth, db):
    o = f.office(db)
    p = f.point(db, o.id, "BLITZ")
    t, correct = f.question_task(db, "B-sequential", "blitz", 3)
    f.link(db, p, t)
    db.commit()

    assignment = scan(client, auth, "BLITZ").json()["assignment"]
    questions = assignment["questions"]
    aid = assignment["id"]

    # Нельзя отправить второй вопрос, пока не дан ответ на первый.
    out_of_order = client.post(
        f"/api/v1/game/assignments/{aid}/answers", headers=auth,
        json={"question_id": questions[1]["id"], "option_id": correct[questions[1]["id"]]},
    )
    assert out_of_order.status_code == 409
    assert out_of_order.json()["error"]["code"] == "QUESTION_OUT_OF_ORDER"

    first = questions[0]
    payload = {"question_id": first["id"], "option_id": correct[first["id"]]}
    r1 = client.post(f"/api/v1/game/assignments/{aid}/answers", headers=auth, json=payload)
    assert r1.status_code == 200, r1.text
    assert r1.json()["is_correct"] is True
    assert r1.json()["completed"] is False
    assert r1.json()["next_question"]["id"] == questions[1]["id"]
    assert r1.json()["assignment"]["questions"][0]["is_correct"] is True

    # Тот же запрос возвращает прежний результат, но не начисляет коины повторно.
    replay = client.post(f"/api/v1/game/assignments/{aid}/answers", headers=auth, json=payload)
    assert replay.status_code == 200
    assert replay.json()["already_submitted"] is True
    assert replay.json()["coins_awarded"] == 0

    # Другой вариант для уже отвеченного вопроса отклоняется.
    changed = client.post(
        f"/api/v1/game/assignments/{aid}/answers", headers=auth,
        json={"question_id": first["id"], "option_id": next(x["id"] for x in first["options"] if x["id"] != payload["option_id"])},
    )
    assert changed.status_code == 409
    assert changed.json()["error"]["code"] == "QUESTION_ALREADY_ANSWERED"

    # Оставшиеся вопросы завершают блиц; все три правильных дают +5 бонус.
    results = []
    for question in questions[1:]:
        response = client.post(
            f"/api/v1/game/assignments/{aid}/answers", headers=auth,
            json={"question_id": question["id"], "option_id": correct[question["id"]]},
        )
        assert response.status_code == 200, response.text
        results.append(response.json())
    assert results[-1]["completed"] is True
    assert results[-1]["assignment"]["status"] == "completed"
    assert results[-1]["assignment"]["result"]["score"] == 3
    assert balance(client, auth) == 25  # 3 * 5 + 5 за блиц + 5 за первое действие

    # Старый пакетный endpoint остаётся совместимым, но не может вмешаться в уже начатый поток.
    old_api = client.post(
        f"/api/v1/game/assignments/{aid}/complete", headers=auth,
        json=answers(correct),
    )
    assert old_api.status_code == 409

def test_route(client, auth, db):
    o = f.office(db)
    pts = [f.point(db, o.id, f"R{i}") for i in range(1, 4)]
    f.route_task(db, "Route", pts)
    db.commit()

    # маршрут нельзя начать не с первой точки
    assert scan(client, auth, "R2").json()["status"] == "no_task_available"

    r = scan(client, auth, "R1").json()
    assert r["status"] == "assigned" and r["route_step"]["step"] == 1
    aid = r["assignment"]["id"]
    assert r["assignment"]["route"]["next_point"]["id"] == pts[1].id

    r = client.post(f"/api/v1/game-routes/{aid}/scan", headers=auth, json={"qr_code": "R3"})
    assert r.status_code == 409 and r.json()["error"]["code"] == "INVALID_ROUTE_STEP"

    r = client.post(f"/api/v1/game-routes/{aid}/scan", headers=auth, json={"qr_code": "R2"})
    assert r.status_code == 200 and r.json()["route_step"]["coins_awarded"] == 10

    r = client.post(f"/api/v1/game-routes/{aid}/scan", headers=auth, json={"qr_code": "R2"})
    assert r.json()["route_step"]["already_completed"] is True and r.json()["route_step"]["coins_awarded"] == 0

    r = client.post(f"/api/v1/game-routes/{aid}/scan", headers=auth, json={"qr_code": "R3"}).json()
    assert r["route_step"]["route_completed"] is True
    assert r["route_step"]["coins_awarded"] == 25  # 10 + 15
    assert balance(client, auth) == 50             # 10+5 бонус +10 +25

    r = client.post(f"/api/v1/game-routes/{aid}/scan", headers=auth, json={"qr_code": "R3"})
    assert r.status_code == 200 and r.json()["route_step"]["coins_awarded"] == 0


def test_daily_limit_60(client, auth, db):
    o = f.office(db)
    tasks = []
    for i in range(5):
        p = f.point(db, o.id, f"P{i}")
        t, correct = f.question_task(db, f"Q{i}")
        t.reward_coins = 25
        f.link(db, p, t)
        tasks.append(correct)
    db.commit()

    awarded = []
    for i, correct in enumerate(tasks[:4]):
        a = scan(client, auth, f"P{i}").json()["assignment"]
        r = client.post(f"/api/v1/game/assignments/{a['id']}/complete", headers=auth, json=answers(correct)).json()
        awarded.append(r["coins_awarded"] + r["bonus_awarded"])
    assert awarded == [30, 25, 5, 0]
    assert scan(client, auth, "P4").json()["status"] == "no_task_available"
    w = client.get("/api/v1/me/wallet", headers=auth).json()
    assert w["balance"] == 60 and w["daily_limit_remaining"] == 0


def test_inactive_point(client, auth, db):
    o = f.office(db)
    p = f.point(db, o.id, "P1")
    p.is_active = False
    db.commit()
    r = scan(client, auth, "P1")
    assert r.status_code == 409 and r.json()["error"]["code"] == "GAME_POINT_UNAVAILABLE"
    r = scan(client, auth, "UNKNOWN")
    assert r.status_code == 400 and r.json()["error"]["code"] == "INVALID_QR_CODE"
