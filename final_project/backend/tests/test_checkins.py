from app.models import Baseline, Checkin, Intervention
from tests.conftest import BAD, GAD_OK, HEALTHY, PHQ_OK

STUDENT = "estudiante@yachaytech.edu.ec"


def jitter(k):
    v = dict(HEALTHY)
    v["mood"] += (k % 3) - 1
    v["stress"] += ((k + 1) % 3) - 1
    return v


def do_intake(client):
    r = client.post("/api/intake", json={"phq9_items": PHQ_OK, "gad7_items": GAD_OK})
    assert r.status_code == 201


def test_checkin_requires_intake(client, login):
    login(STUDENT)
    assert client.post("/api/checkins", json=HEALTHY).status_code == 409


def test_checkin_validates_ranges(client, login):
    login(STUDENT)
    do_intake(client)
    assert client.post("/api/checkins", json=dict(HEALTHY, mood=11)).status_code == 422
    r = client.post("/api/checkins", json=dict(HEALTHY, sleep_hours=-1))
    assert r.status_code == 422


def test_one_checkin_per_day_replaces(client, login, db_session_factory):
    login(STUDENT)
    do_intake(client)
    assert client.post("/api/checkins", json=HEALTHY).status_code == 201
    r = client.post("/api/checkins", json=dict(HEALTHY, mood=4))
    assert r.status_code == 201
    with db_session_factory() as db:
        rows = db.query(Checkin).all()
        assert len(rows) == 1 and rows[0].mood == 4
    assert len(client.get("/api/checkins").json()) == 1


def test_dashboard_during_calibration(client, login):
    login(STUDENT)
    do_intake(client)
    client.post("/api/checkins", json=HEALTHY)
    dash = client.get("/api/dashboard/me").json()
    assert dash["checkin_today"] is True
    assert dash["baseline"]["quality"] == "calibrando"
    assert dash["baseline"]["calibration_day"] == 1
    assert len(dash["series"]) == 1


def test_sudden_drop_after_calibration_raises_change_alert(
    client, login, seed_history, db_session_factory
):
    login(STUDENT)
    uid = seed_history(STUDENT, [jitter(k) for k in range(20)] + [BAD])
    r = client.post("/api/checkins", json=BAD)
    body = r.json()
    assert body["baseline_quality"] == "confiable"
    detectors = {a["detector"] for a in body["new_alerts"]}
    assert "cambio" in detectors and "nivel" in detectors
    with db_session_factory() as db:
        # Actualización asimétrica: los días malos no entran a la base.
        bad_days = db.query(Checkin).filter_by(user_id=uid, mood=BAD["mood"]).all()
        assert bad_days and all(c.excluded_from_baseline for c in bad_days)
        assert db.query(Baseline).filter_by(user_id=uid, kind="movil").count() == 5
        types = {i.type for i in db.query(Intervention).filter_by(user_id=uid)}
        assert "activity" in types and "sleep" in types


def test_alert_is_not_duplicated_and_resolves(client, login, seed_history):
    login(STUDENT)
    seed_history(STUDENT, [jitter(k) for k in range(20)] + [BAD])
    client.post("/api/checkins", json=BAD)
    first = client.get("/api/alerts").json()
    client.post("/api/checkins", json=BAD)  # mismo día: reemplaza
    assert len(client.get("/api/alerts").json()) == len(first)
    client.post("/api/checkins", json=HEALTHY)
    remaining = {a["detector"] for a in client.get("/api/alerts").json()}
    assert "cambio" not in remaining


def test_mark_alert_seen_and_complete_intervention(client, login, seed_history):
    login(STUDENT)
    seed_history(STUDENT, [jitter(k) for k in range(20)] + [BAD])
    client.post("/api/checkins", json=BAD)
    alert = client.get("/api/alerts").json()[0]
    assert client.post(f"/api/alerts/{alert['id']}/seen").json()["status"] == "seen"
    iv = client.get("/api/interventions").json()[0]
    r = client.post(f"/api/interventions/{iv['id']}/complete")
    assert r.json()["completed"] is True


def test_cannot_touch_other_users_alerts(client, login, seed_history):
    login(STUDENT)
    seed_history(STUDENT, [jitter(k) for k in range(20)] + [BAD])
    client.post("/api/checkins", json=BAD)
    alert_id = client.get("/api/alerts").json()[0]["id"]
    client.post("/api/auth/logout")
    login("otro@yachaytech.edu.ec")
    assert client.post(f"/api/alerts/{alert_id}/seen").status_code == 404


def test_cognitive_result_roundtrip(client, login):
    login(STUDENT)
    r = client.post(
        "/api/cognitive",
        json={"game": "reaction_time", "rt_mean": 312.5, "errors": 1, "duration": 40},
    )
    assert r.status_code == 201
    assert client.get("/api/cognitive").json()[0]["rt_mean"] == 312.5
    assert client.get("/api/dashboard/me").json()["cognitive"][0]["errors"] == 1


def test_cognitive_rejects_impossible_values(client, login):
    login(STUDENT)
    r = client.post("/api/cognitive", json={"rt_mean": 5, "errors": 0, "duration": 1})
    assert r.status_code == 422


def test_cards_listed(client):
    types = {c["type"] for c in client.get("/api/cards").json()}
    assert {"sleep", "activity", "breathing"} <= types
