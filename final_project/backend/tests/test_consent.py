from app.models import AuditLog
from tests.conftest import ADMIN, GAD_OK

PROF = "psicologa@yachaytech.edu.ec"
OTHER_PROF = "psicologo2@yachaytech.edu.ec"
STUDENT = "estudiante@yachaytech.edu.ec"


def make_professionals(client, login):
    login(ADMIN)
    for email in (PROF, OTHER_PROF):
        r = client.post(
            "/api/admin/allowlist",
            json={"email": email, "cargo": "Psicólogo/a", "unidad": "Bienestar"},
        )
        assert r.status_code == 201
    client.post("/api/auth/logout")
    pseudos = {}
    for email in (PROF, OTHER_PROF):
        pseudos[email] = login(email)["pseudonym_id"]
        client.post("/api/auth/logout")
    return pseudos


def grant(client, login, pro_pseudo, granted=True):
    me = login(STUDENT)
    r = client.post(
        "/api/consents", json={"professional": pro_pseudo, "granted": granted}
    )
    assert r.status_code == 200, r.text
    client.post("/api/auth/logout")
    return me["pseudonym_id"]


def test_student_sees_professionals_list(client, login):
    pseudos = make_professionals(client, login)
    login(STUDENT)
    pros = client.get("/api/professionals").json()
    assert {p["pseudonym_id"] for p in pros} == set(pseudos.values())
    assert all(p["cargo"] == "Psicólogo/a" and not p["consented"] for p in pros)


def test_consent_to_non_professional_rejected(client, login):
    login("otro@yachaytech.edu.ec")
    other = client.get("/api/auth/me").json()["pseudonym_id"]
    client.post("/api/auth/logout")
    login(STUDENT)
    r = client.post("/api/consents", json={"professional": other, "granted": True})
    assert r.status_code == 404


def test_professional_only_sees_consenting_students(client, login, db_session_factory):
    pseudos = make_professionals(client, login)
    student = grant(client, login, pseudos[PROF])

    login(PROF)
    patients = client.get("/api/dashboard/patients").json()
    assert [p["pseudonym_id"] for p in patients] == [student]
    detail = client.get(f"/api/dashboard/patients/{student}")
    assert detail.status_code == 200
    assert "email" not in detail.text  # solo seudónimo
    client.post("/api/auth/logout")

    login(OTHER_PROF)
    assert client.get("/api/dashboard/patients").json() == []
    assert client.get(f"/api/dashboard/patients/{student}").status_code == 404
    assert client.get("/api/dashboard/patients/YT-NOEXISTE").status_code == 404

    with db_session_factory() as db:
        views = db.query(AuditLog).filter_by(action="professional_view").all()
    assert len(views) == 1 and views[0].target == student


def test_revoking_consent_removes_access(client, login):
    pseudos = make_professionals(client, login)
    student = grant(client, login, pseudos[PROF])
    grant(client, login, pseudos[PROF], granted=False)
    login(PROF)
    assert client.get(f"/api/dashboard/patients/{student}").status_code == 404


def test_student_cannot_open_professional_dashboard(client, login):
    login(STUDENT)
    assert client.get("/api/dashboard/patients").status_code == 403


def test_crisis_notifies_consented_professional_with_pseudonym_only(
    client, login, mailer
):
    pseudos = make_professionals(client, login)
    student = grant(client, login, pseudos[PROF])
    login(STUDENT)
    r = client.post(
        "/api/intake", json={"phq9_items": [0] * 8 + [2], "gad7_items": GAD_OK}
    )
    assert r.json()["crisis"] is True
    assert len(mailer.notices) == 1
    to, subject, body = mailer.notices[0]
    assert to == PROF
    assert student in subject and STUDENT not in body and STUDENT not in subject
    client.post("/api/auth/logout")

    login(PROF)
    patients = client.get("/api/dashboard/patients").json()
    assert patients[0]["crisis"] is True
