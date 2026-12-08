from app.models import Alert, IntakeScreening
from tests.conftest import GAD_OK, PHQ_OK

STUDENT = "estudiante@yachaytech.edu.ec"


def post_intake(client, phq=PHQ_OK, gad=GAD_OK):
    return client.post("/api/intake", json={"phq9_items": phq, "gad7_items": gad})


def test_intake_requires_session(client):
    assert post_intake(client).status_code == 401


def test_intake_totals_computed_on_server(client, login):
    login(STUDENT)
    r = post_intake(client, [1] * 9, [2] * 7)
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["phq9"] == 9 and body["gad7"] == 14
    assert body["phase"] == "intake"
    assert body["phq9_severity"] == "leve"
    assert body["gad7_severity"] == "moderada"


def test_intake_validates_item_count_and_range(client, login):
    login(STUDENT)
    assert post_intake(client, [0] * 8).status_code == 422
    assert post_intake(client, [0] * 8 + [4]).status_code == 422
    assert post_intake(client, PHQ_OK, [0] * 6).status_code == 422


def test_second_screening_is_seguimiento(client, login):
    login(STUDENT)
    post_intake(client)
    assert post_intake(client).json()["phase"] == "seguimiento"


def test_status_before_and_after(client, login):
    login(STUDENT)
    st = client.get("/api/intake/status").json()
    assert st["intake_done"] is False and st["next_phase"] == "intake"
    post_intake(client)
    st = client.get("/api/intake/status").json()
    assert st["intake_done"] is True and st["last"]["phq9"] == sum(PHQ_OK)


def test_item9_triggers_crisis_immediately(client, login, db_session_factory):
    login(STUDENT)
    phq = [0] * 8 + [1]
    body = post_intake(client, phq).json()
    assert body["crisis"] is True
    assert any(a["detector"] == "crisis" for a in body["new_alerts"])
    cards = [i["type"] for i in client.get("/api/interventions").json()]
    assert cards == ["support"]
    with db_session_factory() as db:
        assert db.query(Alert).filter_by(detector="crisis").count() == 1


def test_high_phq9_raises_level_alert_from_day_one(client, login):
    login(STUDENT)
    body = post_intake(client, [2] * 8 + [0]).json()  # PHQ-9 = 16
    assert body["crisis"] is False
    detectors = {a["detector"] for a in body["new_alerts"]}
    assert detectors == {"nivel"}
    alerts = client.get("/api/alerts").json()
    assert alerts[0]["metrics_triggered"] == ["phq9"]
    dash = client.get("/api/dashboard/me").json()
    assert dash["show_support"] is True
    assert dash["interventions"][0]["type"] == "support"


def test_healthy_rescreen_resolves_level_alert(client, login):
    login(STUDENT)
    post_intake(client, [2] * 8 + [0])
    post_intake(client)  # PHQ-9 bajo
    assert client.get("/api/alerts").json() == []


def test_crisis_resources_are_public(client):
    r = client.get("/api/crisis-resources")
    assert r.status_code == 200
    assert any(x["contact"] == "911" for x in r.json())


def test_screening_items_stored(client, login, db_session_factory):
    login(STUDENT)
    post_intake(client)
    with db_session_factory() as db:
        s = db.query(IntakeScreening).one()
        assert s.phq9_items == PHQ_OK and s.phq9_item9 == 0
