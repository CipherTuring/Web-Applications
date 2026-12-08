"""Datos de demostración (solo desarrollo).

Uso:
    python -m app.seed_demo            # crea los usuarios demo si no existen
    python -m app.seed_demo --reset    # los borra y los vuelve a crear
    docker compose exec api python -m app.seed_demo --reset

Crea un estudiante por escenario sintético (a-e) con su historial terminando
hoy, una profesional en la lista blanca y el consentimiento de todos los
estudiantes demo hacia ella. Los correos son ficticios (demo.*@dominio).
"""

import argparse
from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import Base, SessionLocal, engine
from app.engine.service import evaluate_user, local_today, seed_normative
from app.engine.synthetic import SCENARIOS, make_user, severity_curve
from app.models import (
    Alert,
    AuditLog,
    Baseline,
    Checkin,
    CognitiveResult,
    Consent,
    Identity,
    IntakeScreening,
    Intervention,
    ProfessionalAllowlist,
    ProfessionalRequest,
    Role,
    RoleSource,
    User,
    utcnow,
)
from app.roles import audit, user_by_email


def demo_emails(domain: str) -> tuple[dict[str, str], str]:
    students = {s: f"demo.escenario{s}@{domain}" for s in SCENARIOS}
    return students, f"demo.psicologa@{domain}"


def _items(total: int, n: int, item9: int = 0) -> list[int]:
    """Reparte un puntaje total en n ítems de 0-3 (el ítem 9 aparte)."""
    items = [0] * n
    if n == 9:
        items[8] = item9
        total -= item9
        slots = 8
    else:
        slots = n
    for i in range(slots):
        items[i] = min(3, max(0, total))
        total -= items[i]
    return items


def _create_user(db: Session, email: str, role: Role, source: RoleSource) -> User:
    user = User(role=role, role_source=source)
    db.add(user)
    db.flush()
    db.add(Identity(user_id=user.id, email=email, email_verified_at=utcnow()))
    db.flush()
    return user


def reset(db: Session, emails: list[str]) -> None:
    for email in emails:
        user = user_by_email(db, email)
        if user is None:
            continue
        uid = user.id
        for model in (Intervention, Alert, Baseline, Checkin, IntakeScreening):
            db.execute(delete(model).where(model.user_id == uid))
        db.execute(delete(CognitiveResult).where(CognitiveResult.user_id == uid))
        db.execute(
            delete(Consent).where(
                (Consent.user_id == uid) | (Consent.professional_id == uid)
            )
        )
        db.execute(
            delete(ProfessionalRequest).where(ProfessionalRequest.user_id == uid)
        )
        db.execute(delete(AuditLog).where(AuditLog.actor_id == uid))
        db.execute(delete(Identity).where(Identity.user_id == uid))
        db.execute(delete(User).where(User.id == uid))
    db.execute(
        delete(ProfessionalAllowlist).where(ProfessionalAllowlist.email.in_(emails))
    )
    db.commit()


def seed(db: Session) -> list[str]:
    settings = get_settings()
    students, pro_email = demo_emails(settings.allowed_email_domain)
    today = local_today(settings)
    created = []

    pro = user_by_email(db, pro_email)
    if pro is None:
        db.add(
            ProfessionalAllowlist(
                email=pro_email,
                cargo="Psicóloga (demo)",
                unidad="Bienestar Estudiantil",
            )
        )
        pro = _create_user(db, pro_email, Role.professional, RoleSource.allowlist)
        created.append(pro_email)

    for scenario, email in students.items():
        if user_by_email(db, email) is not None:
            continue
        user = _create_user(db, email, Role.student, RoleSource.default)
        synth = make_user(scenario, seed=1, skip_prob=0.0)
        shift = today - (
            synth.days[0].day + timedelta(len(severity_curve(scenario)) - 1)
        )
        for s in synth.screenings:
            db.add(
                IntakeScreening(
                    user_id=user.id,
                    ts=utcnow() - timedelta(days=(today - (s.day + shift)).days),
                    local_date=s.day + shift,
                    phq9_items=_items(s.phq9, 9),
                    gad7_items=_items(s.gad7, 7),
                    phq9=s.phq9,
                    phq9_item9=0,
                    gad7=s.gad7,
                    phase=s.phase,
                )
            )
        for r in synth.days:
            db.add(Checkin(user_id=user.id, local_date=r.day + shift, **r.values))
        for k in range(4):  # algunos resultados del juego
            db.add(
                CognitiveResult(
                    user_id=user.id,
                    ts=utcnow() - timedelta(days=7 * (3 - k)),
                    game="reaction_time",
                    rt_mean=300 + 15 * k * (1 if scenario in "ac" else -1) + 40,
                    errors=k % 2,
                    duration=35,
                )
            )
        db.add(Consent(user_id=user.id, professional_id=pro.id, granted=True))
        db.flush()
        evaluate_user(db, user.id, settings)
        audit(db, "demo_seed", target=user.pseudonym_id, detail={"scenario": scenario})
        created.append(email)
    db.commit()
    return created


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    args = ap.parse_args()
    settings = get_settings()
    if settings.is_production:
        raise SystemExit("seed_demo no se ejecuta con ENV=production")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_normative(db)
        students, pro = demo_emails(settings.allowed_email_domain)
        if args.reset:
            reset(db, [*students.values(), pro])
        created = seed(db)
        for email in created:
            print("creado:", email)
        rows = db.execute(
            select(Identity.email, User.pseudonym_id)
            .join(User)
            .order_by(Identity.email)
        )
        demo = [r for r in rows if r[0].startswith("demo.")]
        for email, pseudo in demo:
            print(f"  {pseudo}  {email}")
    print("Entra con cualquiera de estos correos: el código llega a Mailpit.")


if __name__ == "__main__":
    main()
