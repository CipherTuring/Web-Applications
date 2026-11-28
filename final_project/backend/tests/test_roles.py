from tests.conftest import ADMIN

PROF = "psicologa@yachaytech.edu.ec"
STUDENT = "estudiante@yachaytech.edu.ec"


def _add_allowlist(client, login, email=PROF):
    login(ADMIN)
    r = client.post(
        "/api/admin/allowlist",
        json={"email": email, "cargo": "Psicóloga", "unidad": "Bienestar"},
    )
    assert r.status_code == 201, r.text
    client.post("/api/auth/logout")


def test_admin_from_env(login):
    assert login(ADMIN)["role"] == "admin"


def test_student_cannot_use_admin_endpoints(client, login):
    login(STUDENT)
    assert client.get("/api/admin/allowlist").status_code == 403
    r = client.post("/api/admin/allowlist", json={"email": STUDENT})
    assert r.status_code == 403


def test_anonymous_cannot_use_admin_endpoints(client):
    assert client.get("/api/admin/users").status_code == 401


def test_allowlisted_email_logs_in_as_professional(client, login):
    _add_allowlist(client, login)
    assert login(PROF)["role"] == "professional"


def test_allowlist_rejects_foreign_domain(client, login):
    login(ADMIN)
    r = client.post("/api/admin/allowlist", json={"email": "p@evilyachaytech.edu.ec"})
    assert r.status_code == 400


def test_existing_student_promoted_when_allowlisted(client, login):
    login(PROF)
    assert client.get("/api/auth/me").json()["role"] == "student"
    client.post("/api/auth/logout")
    _add_allowlist(client, login)
    login(PROF)
    assert client.get("/api/auth/me").json()["role"] == "professional"


def test_removing_from_allowlist_demotes_immediately(client, login):
    _add_allowlist(client, login)
    login(PROF)
    client.post("/api/auth/logout")

    login(ADMIN)
    assert client.delete(f"/api/admin/allowlist/{PROF}").status_code == 204
    client.post("/api/auth/logout")

    login(PROF)
    assert client.get("/api/auth/me").json()["role"] == "student"


def test_revoke_takes_effect_on_next_request(client, login, mailer):
    _add_allowlist(client, login)
    login(PROF)
    prof_cookie = client.cookies.get("session")
    client.cookies.clear()

    login(ADMIN)
    users = client.get("/api/admin/users", params={"role": "professional"}).json()
    prof_id = next(u["id"] for u in users if u["email"] == PROF)
    r = client.post(f"/api/admin/users/{prof_id}/revoke-professional")
    assert r.status_code == 200

    # La sesión vieja del profesional sigue siendo válida, pero el rol ya cambió.
    client.cookies.clear()
    client.cookies.set("session", prof_cookie)
    assert client.get("/api/auth/me").json()["role"] == "student"

    # Y un nuevo login no lo vuelve a promover (la lista blanca quedó inactiva).
    client.cookies.clear()
    assert login(PROF)["role"] == "student"


def test_audit_log_records_role_changes(client, login):
    _add_allowlist(client, login)
    login(PROF)
    client.post("/api/auth/logout")
    login(ADMIN)
    actions = [a["action"] for a in client.get("/api/admin/audit").json()]
    assert "allowlist_add" in actions
    assert "role_change" in actions


def test_role_cannot_be_self_assigned(client, login):
    # Campos extra en el body se ignoran; el rol solo lo decide el servidor.
    client.post("/api/auth/otp/request", json={"email": STUDENT, "role": "admin"})
    me = login(STUDENT)
    assert me["role"] == "student"
