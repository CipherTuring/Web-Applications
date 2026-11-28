import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import Settings, get_settings
from app.db import Base, get_db
from app.mailer import get_mailer
from app.main import app
from app.rate_limit import ip_limiter

ADMIN = "admin@yachaytech.edu.ec"


class FakeMailer:
    def __init__(self):
        self.sent: list[tuple[str, str]] = []

    def send_otp(self, to: str, code: str, ttl_minutes: int) -> None:
        self.sent.append((to, code))

    def last_code(self, to: str) -> str:
        return next(code for email, code in reversed(self.sent) if email == to)


@pytest.fixture
def settings():
    return Settings(
        _env_file=None,
        database_url="sqlite://",
        admin_emails=ADMIN,
        jwt_secret="test-secret-0123456789abcdef0123456789",
    )


@pytest.fixture
def db_session_factory():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    engine.dispose()


@pytest.fixture
def mailer():
    return FakeMailer()


@pytest.fixture
def client(settings, db_session_factory, mailer):
    def _get_db():
        db = db_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _get_db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_mailer] = lambda: mailer
    ip_limiter.reset()
    # Sin "with": no se ejecuta el lifespan (que usaría la BD real).
    c = TestClient(app, headers={"X-Requested-With": "fetch"})
    yield c
    app.dependency_overrides.clear()


@pytest.fixture
def login(client, mailer):
    """Hace login completo y deja la cookie de sesión en `client`."""

    def _login(email: str):
        r = client.post("/api/auth/otp/request", json={"email": email})
        assert r.status_code == 202, r.text
        code = mailer.last_code(email.strip().lower())
        r = client.post("/api/auth/otp/verify", json={"email": email, "code": code})
        assert r.status_code == 200, r.text
        return r.json()

    return _login
