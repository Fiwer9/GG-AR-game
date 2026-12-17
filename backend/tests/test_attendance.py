from datetime import timedelta

from app.models import OfficeVisit, ParticipationMilestone
from app.services.qr_service import make_office_entry_code
from app.utils.time import utcnow
from tests import factories as f
from tests.conftest import me_id


def test_check_in_flow(client, auth, db):
    office = f.office(db)
    db.commit()
    qr = make_office_entry_code(office.id)

    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": "GGAR-OFFICE-1-0000"})
    assert r.status_code == 400 and r.json()["error"]["code"] == "INVALID_QR_CODE"

    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": qr})
    assert r.status_code == 201, r.text
    assert r.json()["is_new_participation_day"] is True
    assert r.json()["participation_days"] == 1

    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": qr})
    assert r.status_code == 409 and r.json()["error"]["code"] == "OFFICE_VISIT_ALREADY_OPEN"

    r = client.post("/api/v1/office-visits/check-out", headers=auth)
    assert r.status_code == 200 and r.json()["status"] == "closed"

    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": qr})
    assert r.status_code == 201
    assert r.json()["is_new_participation_day"] is False
    assert r.json()["participation_days"] == 1

    r = client.get("/api/v1/me/office-visits", headers=auth)
    assert r.json()["total"] == 2


def test_switch_office_same_day_closes_previous(client, auth, db):
    o1, o2 = f.office(db, "A"), f.office(db, "B")
    db.commit()
    client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": make_office_entry_code(o1.id)})
    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": make_office_entry_code(o2.id)})
    assert r.status_code == 201
    assert len(r.json()["auto_closed_visit_ids"]) == 1
    assert r.json()["participation_days"] == 1


def test_milestone_awarded_once(client, auth, db):
    office = f.office(db)
    db.add(ParticipationMilestone(name="10 дней", required_days=10, reward_coins=5))
    uid = me_id(client, auth)
    now = utcnow()
    for d in range(1, 10):
        t = now - timedelta(days=d)
        db.add(OfficeVisit(user_id=uid, office_id=office.id, check_in_at=t,
                           check_out_at=t + timedelta(hours=1), status="closed"))
    db.commit()

    qr = make_office_entry_code(office.id)
    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": qr})
    assert r.status_code == 201
    assert r.json()["participation_days"] == 10
    assert [m["required_days"] for m in r.json()["milestone_rewards"]] == [10]
    assert client.get("/api/v1/me/wallet", headers=auth).json()["balance"] == 5

    client.post("/api/v1/office-visits/check-out", headers=auth)
    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": qr})
    assert r.json()["milestone_rewards"] == []
    assert client.get("/api/v1/me/wallet", headers=auth).json()["balance"] == 5
    stats = client.get("/api/v1/me/statistics", headers=auth).json()
    assert stats["participation_days"] == 10 and len(stats["milestone_rewards"]) == 1


def test_game_point_qr_is_not_entry_qr(client, auth, db):
    office = f.office(db)
    f.point(db, office.id, "GGAR-POINT-1")
    db.commit()
    r = client.post("/api/v1/office-visits/check-in", headers=auth, json={"qr_code": "GGAR-POINT-1"})
    assert r.status_code == 400
