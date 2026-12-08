from app.models import AuditLog
from tests.conftest import ADMIN

STUDENT = "aspirante@yachaytech.edu.ec"
REQ = {
    "senescyt_registro": "1027-2019-2081234",
    "cargo": "Psicóloga clínica",
    "unidad": "Bienestar Estudiantil",
    "justificacion": "Atiendo a estudiantes de la universidad.",
}


def submit(client, login):
    login(STUDENT)
    r = client.post("/api/professional-requests", json=REQ)
    assert r.status_code == 201, r.text
    client.post("/api/auth/logout")
    return r.json()["id"]


def test_request_starts_pending_without_access(client, login):
    login(STUDENT)
    r = client.post("/api/professional-requests", json=REQ)
    assert r.json()["status"] == "pending"
    assert client.get("/api/auth/me").json()["role"] == "student"
    assert client.get("/api/dashboard/patients").status_code == 403


def test_only_one_pending_request(client, login):
    login(STUDENT)
    client.post("/api/professional-requests", json=REQ)
    assert client.post("/api/professional-requests", json=REQ).status_code == 409


def test_request_validation(client, login):
    login(STUDENT)
    bad = dict(REQ, senescyt_registro="1")
    assert client.post("/api/professional-requests", json=bad).status_code == 422


def test_student_cannot_review_requests(client, login):
    rid = submit(client, login)
    login(STUDENT)
    assert (
        client.post(f"/api/admin/professional-requests/{rid}/approve").status_code
        == 403
    )


def test_admin_approves_request(client, login, db_session_factory):
    rid = submit(client, login)
    login(ADMIN)
    pending = client.get("/api/admin/professional-requests?status=pending").json()
    assert pending[0]["email"] == STUDENT
    r = client.post(f"/api/admin/professional-requests/{rid}/approve")
    assert r.status_code == 200 and r.json()["status"] == "approved"
    users = client.get("/api/admin/users?role=professional").json()
    assert users[0]["role_source"] == "request"
    client.post("/api/auth/logout")

    # El rol aprobado sobrevive a un nuevo login (no viene de la lista blanca).
    assert login(STUDENT)["role"] == "professional"
    with db_session_factory() as db:
        actions = {a.action for a in db.query(AuditLog)}
    assert {"professional_request", "professional_request_approve"} <= actions


def test_admin_rejects_with_reason(client, login):
    rid = submit(client, login)
    login(ADMIN)
    url = f"/api/admin/professional-requests/{rid}/reject"
    assert client.post(url, json={"motivo": ""}).status_code == 422
    r = client.post(url, json={"motivo": "Registro SENESCYT no encontrado"})
    assert r.json()["status"] == "rejected"
    assert client.post(url, json={"motivo": "otra vez"}).status_code == 409
    client.post("/api/auth/logout")
    mine = (login(STUDENT), client.get("/api/professional-requests/me").json())[1]
    assert mine[0]["motivo"] == "Registro SENESCYT no encontrado"
    assert client.get("/api/auth/me").json()["role"] == "student"


def test_revoke_request_professional(client, login):
    rid = submit(client, login)
    login(ADMIN)
    client.post(f"/api/admin/professional-requests/{rid}/approve")
    uid = client.get("/api/admin/users?role=professional").json()[0]["id"]
    r = client.post(f"/api/admin/users/{uid}/revoke-professional")
    assert r.json()["role"] == "student"
