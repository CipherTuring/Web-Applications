from app.models import Alert, Checkin, Consent, User
from app.seed_demo import seed


def test_seed_demo_creates_scenarios(db_session_factory):
    with db_session_factory() as db:
        created = seed(db)
        assert len(created) == 6  # 5 estudiantes + 1 profesional
        assert seed(db) == []  # idempotente
        assert db.query(User).count() == 6
        assert db.query(Consent).count() == 5
        assert db.query(Checkin).count() > 250
        # El escenario (b) arranca deprimido: debe tener alerta de nivel.
        assert db.query(Alert).filter_by(detector="nivel").count() >= 1
