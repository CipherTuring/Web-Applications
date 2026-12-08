"""Intake PHQ-9/GAD-7, check-ins, juego cognitivo y dashboard del estudiante."""

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.dashboard import alert_out, build_dashboard, intake_out, intake_status
from app.db import get_db
from app.deps import current_user
from app.engine.service import compute, evaluate_user, local_today, raise_alert
from app.mailer import Mailer, get_mailer
from app.models import (
    Checkin,
    CognitiveResult,
    Consent,
    IntakeScreening,
    User,
    utcnow,
)
from app.roles import audit
from app.schemas import (
    CheckinIn,
    CheckinOut,
    CheckinResultOut,
    CognitiveIn,
    CognitiveOut,
    IntakeIn,
    IntakeOut,
    IntakeStatusOut,
)

router = APIRouter(prefix="/api", tags=["bienestar"])


def _first_checkin(db: Session, user_id: int):
    return db.scalar(
        select(Checkin.local_date)
        .where(Checkin.user_id == user_id)
        .order_by(Checkin.local_date)
        .limit(1)
    )


def _has_intake(db: Session, user_id: int) -> bool:
    return (
        db.scalar(
            select(IntakeScreening.id)
            .where(IntakeScreening.user_id == user_id)
            .limit(1)
        )
        is not None
    )


def _notify_professionals_of_crisis(db: Session, user: User, mailer: Mailer) -> None:
    """Avisa a los profesionales con consentimiento. Solo va el seudónimo."""
    pros = db.scalars(
        select(User)
        .join(Consent, Consent.professional_id == User.id)
        .where(Consent.user_id == user.id, Consent.granted.is_(True))
    )
    for pro in pros:
        if pro.role.value != "professional" or pro.identity is None:
            continue
        try:
            mailer.send_notice(
                pro.identity.email,
                f"Bienestar YT: señal de crisis de {user.pseudonym_id}",
                f"El estudiante {user.pseudonym_id}, que te dio su consentimiento, "
                "respondió el ítem 9 del PHQ-9 con un valor mayor que 0.\n"
                "Ya se le mostraron los recursos de crisis. Revisa tu panel "
                "profesional en Bienestar YT.",
            )
        except Exception:  # noqa: BLE001 - el aviso no debe romper el intake
            continue
        audit(db, "crisis_notice", target=user.pseudonym_id, detail={"to": pro.id})


@router.get("/intake/status", response_model=IntakeStatusOut)
def get_intake_status(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user: User = Depends(current_user),
):
    return intake_status(db, user.id, settings, _first_checkin(db, user.id))


@router.post("/intake", response_model=IntakeOut, status_code=status.HTTP_201_CREATED)
def post_intake(
    body: IntakeIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
    user: User = Depends(current_user),
):
    st = intake_status(db, user.id, settings, _first_checkin(db, user.id))
    s = IntakeScreening(
        user_id=user.id,
        ts=utcnow(),
        local_date=local_today(settings),
        phq9_items=body.phq9_items,
        gad7_items=body.gad7_items,
        phq9=sum(body.phq9_items),
        phq9_item9=body.phq9_items[8],
        gad7=sum(body.gad7_items),
        phase=st["next_phase"],
    )
    db.add(s)
    db.flush()

    new_alerts = []
    crisis = s.phq9_item9 > 0
    if crisis:
        # Sin esperar a la línea base ni a días consecutivos.
        new_alerts.append(raise_alert(db, user.id, "crisis", ["phq9_item9"], 1.0))
        _notify_professionals_of_crisis(db, user, mailer)
    new_alerts += evaluate_user(db, user.id, settings)
    db.commit()
    return intake_out(s, new_alerts, crisis)


@router.post(
    "/checkins", response_model=CheckinResultOut, status_code=status.HTTP_201_CREATED
)
def post_checkin(
    body: CheckinIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user: User = Depends(current_user),
):
    if not _has_intake(db, user.id):
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Primero completa el cuestionario inicial"
        )
    today = local_today(settings)
    c = db.scalar(
        select(Checkin).where(Checkin.user_id == user.id, Checkin.local_date == today)
    )
    if c is None:
        c = Checkin(user_id=user.id, local_date=today)
        db.add(c)
    c.ts = utcnow()
    for field, value in body.model_dump().items():
        setattr(c, field, value)
    db.flush()

    new_alerts = evaluate_user(db, user.id, settings)
    db.commit()
    quality = compute(db, user.id, settings).state.quality
    return CheckinResultOut(
        checkin=_checkin_out(c),
        new_alerts=[alert_out(a) for a in new_alerts],
        baseline_quality=quality,
    )


def _checkin_out(c: Checkin) -> CheckinOut:
    return CheckinOut(
        id=c.id,
        local_date=c.local_date,
        mood=c.mood,
        anxiety=c.anxiety,
        sleep_hours=c.sleep_hours,
        social=c.social,
        stress=c.stress,
        excluded_from_baseline=c.excluded_from_baseline,
    )


@router.get("/checkins", response_model=list[CheckinOut])
def list_checkins(
    days: int = Query(60, ge=1, le=365),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user: User = Depends(current_user),
):
    since = local_today(settings) - timedelta(days=days)
    rows = db.scalars(
        select(Checkin)
        .where(Checkin.user_id == user.id, Checkin.local_date >= since)
        .order_by(Checkin.local_date)
    )
    return [_checkin_out(c) for c in rows]


@router.post(
    "/cognitive", response_model=CognitiveOut, status_code=status.HTTP_201_CREATED
)
def post_cognitive(
    body: CognitiveIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    r = CognitiveResult(user_id=user.id, **body.model_dump())
    db.add(r)
    db.commit()
    return _cognitive_out(r)


def _cognitive_out(r: CognitiveResult) -> CognitiveOut:
    return CognitiveOut(
        id=r.id,
        ts=r.ts,
        game=r.game,
        rt_mean=r.rt_mean,
        errors=r.errors,
        duration=r.duration,
    )


@router.get("/cognitive", response_model=list[CognitiveOut])
def list_cognitive(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = db.scalars(
        select(CognitiveResult)
        .where(CognitiveResult.user_id == user.id)
        .order_by(CognitiveResult.ts.desc())
        .limit(50)
    )
    return [_cognitive_out(r) for r in rows]


@router.get("/dashboard/me")
def dashboard_me(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    user: User = Depends(current_user),
):
    return {"pseudonym_id": user.pseudonym_id, **build_dashboard(db, user.id, settings)}
