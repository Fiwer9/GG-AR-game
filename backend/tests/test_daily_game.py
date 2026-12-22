from datetime import datetime, timedelta, timezone

from app.core.config import settings
from app.models import OfficeVisit, User
from app.services import game_calendar, game_service
from tests import factories as f
from tests.conftest import me_id


API = "/api/v1"


def test_daily_plan_two_days_and_route_context(client, db, auth, monkeypatch):
    now = datetime(2026, 12, 22, 18, 50, tzinfo=timezone.utc)
    monkeypatch.setattr(settings, "game_requires_visit", True)
    monkeypatch.setattr(game_calendar, "utcnow", lambda: now)
    monkeypatch.setattr(game_service, "utcnow", lambda: now)
    office = f.office(db, "Test", tz="Asia/Yekaterinburg")
    uid = me_id(client, auth)
    db.get(User, uid).office_id = office.id
    points = [f.point(db, office.id, f"DAILY{i}") for i in range(4)]
    f.route_task(db, "Three steps", points[:3])
    for i in range(1, 4):
        task, _ = f.question_task(db, f"Daily question {i}")
        f.link(db, points[i], task)
    db.commit()

    def get(path):
        return client.get(API + path, headers=auth).json()

    def post(path, index):
        return client.post(API + path, headers=auth, json={"qr_code": f"DAILY{index}"})

    def enter():
        visit = OfficeVisit(user_id=uid, office_id=office.id, check_in_at=now, status="open")
        db.add(visit)
        db.commit()
        return visit.id

    def leave(visit_id):
        visit = db.get(OfficeVisit, visit_id)
        visit.check_out_at, visit.status = now, "closed"
        db.commit()

    assert get("/game/today")["requires_check_in"]
    assert post("/game-points/scan", 0).status_code == 409
    visit = enter()
    first = get("/game/today")
    assert first["date"] == "2026-12-22" and first["resets_at"] == "2026-12-22T19:00:00Z"
    assert len(first["assignments"]) == 4 and first["missing_slots"] == 0
    listing = get("/game-points")
    assert all(row["available"] for row in listing)
    assert {row["assignment_id"] for row in listing} == {a["id"] for a in first["assignments"]}
    route_id = post("/game-points/scan", 0).json()["assignment"]["id"]
    path = f"/game-routes/{route_id}/scan"
    assert post(path, 1).json()["assignment"]["route"]["completed_steps"] == 2
    separate = post("/game-points/scan", 1).json()
    assert separate["assignment"]["id"] != route_id and separate["route_step"] is None
    leave(visit)
    assert post(path, 2).status_code == 409
    visit = enter()
    old = next(a for a in get("/game/today")["assignments"] if a["id"] == route_id)
    assert old["route"]["completed_steps"] == 2 and old["route"]["next_point"]["id"] == points[2].id
    assert post(path, 2).json()["route_step"]["coins_awarded"] == 25
    assert post(path, 2).json()["route_step"]["coins_awarded"] == 0
    other_id = post("/game-points/scan", 1).json()["assignment"]["id"]
    leave(visit)
    now += timedelta(minutes=12)
    enter()
    second = get("/game/today")
    assert second["date"] == "2026-12-23"
    assert len(second["assignments"]) == 4
    assert {a["task"]["id"] for a in first["assignments"]} == {a["task"]["id"] for a in second["assignments"]}
    assert not {a["id"] for a in first["assignments"]} & {a["id"] for a in second["assignments"]}
    assert get(f"/game/assignments/{other_id}")["status"] == "expired"


def test_attempts_persist_and_retry_does_not_count_twice(client, db, auth):
    office = f.office(db)
    p = f.point(db, office.id, "BLITZ")
    task, correct = f.question_task(db, "Daily blitz", "blitz", 3)
    f.link(db, p, task)
    db.commit()
    assignment = client.post(API + "/game-points/scan", headers=auth, json={"qr_code": "BLITZ"}).json()["assignment"]
    endpoint = f'{API}/game/assignments/{assignment["id"]}'

    def answer(q, option, key):
        return client.post(endpoint + "/answers", headers=auth | {"Idempotency-Key": key},
                           json={"question_id": q["id"], "option_id": option})

    first, second, third = assignment["questions"]
    wrong = lambda q: next(option["id"] for option in q["options"] if option["id"] != correct[q["id"]])
    for _ in range(2):
        partial = answer(first, wrong(first), "first-error").json()
        assert partial["attempts_remaining"] == 1 and not partial["completed"]
        assert partial["correct_option_id"] is None and partial["selected_option_id"] is None
        assert partial["coins_awarded"] == 0 and partial["next_question"]["id"] == first["id"]
    resumed = client.get(endpoint, headers=auth).json()["questions"][0]
    assert resumed["attempts_remaining"] == 1 and resumed["selected_option_id"] is None
    assert answer(first, correct[first["id"]], "first-error").status_code == 409
    assert answer(first, correct[first["id"]], "first-correct").json()["coins_awarded"] == 5
    assert answer(first, correct[first["id"]], "first-correct").json()["coins_awarded"] == 0
    assert answer(second, wrong(second), "second-error").json()["attempts_remaining"] == 1
    failed = answer(second, wrong(second), "second-again").json()
    assert failed["attempts_remaining"] == 0 and failed["selected_option_id"] == wrong(second)
    assert failed["next_question"]["id"] == third["id"]
    assert failed["coins_awarded"] == 0
    assert answer(third, wrong(third), "third-error").json()["attempts_remaining"] == 1
    assert answer(third, wrong(third), "third-again").json()["completed"]
    assert client.get(endpoint, headers=auth).json()["result"]["coins_awarded"] == 5


def test_zero_reward_completes_slot_and_publication_needs_active_point(client, db, admin, auth):
    office = f.office(db)
    point = f.point(db, office.id, "ZERO")
    task, correct = f.question_task(db, "Zero reward")
    f.link(db, point, task)
    db.commit()
    draft = client.post(API + "/admin/tasks", headers=admin, json={
        "title": "No link", "task_type": "question", "lifecycle": "draft",
        "questions": [{"text": "?", "options": [{"text": "A", "is_correct": True}, {"text": "B"}]}]}).json()
    rejected = client.patch(f'{API}/admin/tasks/{draft["id"]}', headers=admin, json={"lifecycle": "published"})
    assert rejected.status_code == 400 and rejected.json()["error"]["code"] == "NO_ACTIVE_START_POINT"

    assignment = client.post(API + "/game-points/scan", headers=auth, json={"qr_code": "ZERO"}).json()["assignment"]
    question = assignment["questions"][0]
    wrong = next(o["id"] for o in question["options"] if o["id"] != correct[question["id"]])
    for attempt in (1, 2):
        r = client.post(f'{API}/game/assignments/{assignment["id"]}/answers',
                        headers=auth | {"Idempotency-Key": f"zero-{attempt}"},
                        json={"question_id": question["id"], "option_id": wrong})
        assert r.status_code == 200 and r.json()["attempts_remaining"] == 2 - attempt
    assert r.json()["completed"] and r.json()["coins_awarded"] == 0
    entry, = client.get(API + "/game-points", headers=auth).json()
    assert entry["assignment_id"] == assignment["id"] and entry["status"] == "completed"
    assert not entry["available"]
