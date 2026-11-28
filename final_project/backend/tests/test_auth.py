from datetime import timedelta

from app.models import OtpCode, utcnow

STUDENT = "estudiante@yachaytech.edu.ec"


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_request_rejects_foreign_domain(client, mailer):
    r = client.post("/api/auth/otp/request", json={"email": "x@gmail.com"})
    assert r.status_code == 400
    assert mailer.sent == []


def test_full_login_creates_student(client, login):
    me = login(STUDENT)
    assert me["role"] == "student"
    assert me["email"] == STUDENT
    assert me["pseudonym_id"].startswith("YT-")
    assert client.get("/api/auth/me").json()["role"] == "student"


def test_login_normalizes_email(client, login):
    me = login("  Estudiante@YachayTech.EDU.ec ")
    assert me["email"] == STUDENT


def test_me_requires_session(client):
    assert client.get("/api/auth/me").status_code == 401


def test_logout_clears_session(client, login):
    login(STUDENT)
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_wrong_code_rejected(client, mailer):
    client.post("/api/auth/otp/request", json={"email": STUDENT})
    good = mailer.last_code(STUDENT)
    bad = "000000" if good != "000000" else "111111"
    r = client.post("/api/auth/otp/verify", json={"email": STUDENT, "code": bad})
    assert r.status_code == 400


def test_code_cannot_be_reused(client, mailer):
    client.post("/api/auth/otp/request", json={"email": STUDENT})
    code = mailer.last_code(STUDENT)
    body = {"email": STUDENT, "code": code}
    assert client.post("/api/auth/otp/verify", json=body).status_code == 200
    assert client.post("/api/auth/otp/verify", json=body).status_code == 400


def test_code_burned_after_max_attempts(client, mailer, settings):
    client.post("/api/auth/otp/request", json={"email": STUDENT})
    good = mailer.last_code(STUDENT)
    bad = "000000" if good != "000000" else "111111"
    for _ in range(settings.otp_max_attempts):
        client.post("/api/auth/otp/verify", json={"email": STUDENT, "code": bad})
    # Ni siquiera el código correcto sirve ya
    r = client.post("/api/auth/otp/verify", json={"email": STUDENT, "code": good})
    assert r.status_code == 400


def test_expired_code_rejected(client, mailer, db_session_factory):
    client.post("/api/auth/otp/request", json={"email": STUDENT})
    code = mailer.last_code(STUDENT)
    with db_session_factory() as db:
        for otp in db.query(OtpCode).all():
            otp.expires_at = utcnow() - timedelta(seconds=1)
        db.commit()
    r = client.post("/api/auth/otp/verify", json={"email": STUDENT, "code": code})
    assert r.status_code == 400


def test_new_code_invalidates_previous(client, mailer):
    client.post("/api/auth/otp/request", json={"email": STUDENT})
    first = mailer.last_code(STUDENT)
    client.post("/api/auth/otp/request", json={"email": STUDENT})
    second = mailer.last_code(STUDENT)
    if first != second:
        r = client.post("/api/auth/otp/verify", json={"email": STUDENT, "code": first})
        assert r.status_code == 400
    r = client.post("/api/auth/otp/verify", json={"email": STUDENT, "code": second})
    assert r.status_code == 200


def test_rate_limit_per_email(client, settings):
    for _ in range(settings.otp_max_requests_per_email):
        r = client.post("/api/auth/otp/request", json={"email": STUDENT})
        assert r.status_code == 202
    r = client.post("/api/auth/otp/request", json={"email": STUDENT})
    assert r.status_code == 429


def test_code_stored_hashed(client, mailer, db_session_factory):
    client.post("/api/auth/otp/request", json={"email": STUDENT})
    code = mailer.last_code(STUDENT)
    with db_session_factory() as db:
        stored = db.query(OtpCode).one().code_hash
    assert code not in stored and len(stored) == 64


def test_csrf_header_required(client):
    r = client.post(
        "/api/auth/otp/request",
        json={"email": STUDENT},
        headers={"X-Requested-With": ""},
    )
    assert r.status_code == 403
