"""Armado de los datos del dashboard (lo usan el estudiante y el profesional)."""

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.content.cards import CARDS
from app.engine.params import METRICS
from app.engine.service import OPEN, compute, local_today
from app.models import Alert, CognitiveResult, IntakeScreening, Intervention
from app.schemas import AlertOut, IntakeOut

SERIES_DAYS = 60


def phq9_severity(score: int) -> str:
    if score >= 20:
        return "severa"
    if score >= 15:
        return "moderadamente severa"
    if score >= 10:
        return "moderada"
    if score >= 5:
        return "leve"
    return "mínima"


def gad7_severity(score: int) -> str:
    if score >= 15:
        return "severa"
    if score >= 10:
        return "moderada"
    if score >= 5:
        return "leve"
    return "mínima"


def alert_out(a: Alert) -> AlertOut:
    return AlertOut(
        id=a.id,
        ts=a.ts,
        detector=a.detector,
        score=a.score,
        metrics_triggered=list(a.metrics_triggered or []),
        status=a.status,
    )


def intake_out(s: IntakeScreening, new_alerts=(), crisis=None) -> IntakeOut:
    return IntakeOut(
        id=s.id,
        ts=s.ts,
        phase=s.phase,
        phq9=s.phq9,
        gad7=s.gad7,
        phq9_severity=phq9_severity(s.phq9),
        gad7_severity=gad7_severity(s.gad7),
        crisis=s.phq9_item9 > 0 if crisis is None else crisis,
        new_alerts=[alert_out(a) for a in new_alerts],
    )


def open_alerts(db: Session, user_id: int) -> list[Alert]:
    return list(
        db.scalars(
            select(Alert)
            .where(Alert.user_id == user_id, Alert.status.in_(OPEN))
            .order_by(Alert.ts.desc())
        )
    )


def intake_status(
    db: Session, user_id: int, settings: Settings, first_checkin=None
) -> dict:
    screenings = list(
        db.scalars(
            select(IntakeScreening)
            .where(IntakeScreening.user_id == user_id)
            .order_by(IntakeScreening.ts)
        )
    )
    today = local_today(settings)
    has_closure = any(s.phase == "fin_calibracion" for s in screenings)
    closure_due = (
        bool(screenings)
        and not has_closure
        and first_checkin is not None
        and (today - first_checkin).days >= settings.engine_calibration_days
    )
    last = screenings[-1] if screenings else None
    if not screenings:
        next_phase = "intake"
    elif closure_due:
        next_phase = "fin_calibracion"
    else:
        next_phase = "seguimiento"
    return {
        "intake_done": bool(screenings),
        "fin_calibracion_due": closure_due,
        "seguimiento_available": bool(last) and (today - last.local_date).days >= 7,
        "next_phase": next_phase,
        "last": intake_out(last) if last else None,
        "history": [
            {"date": s.local_date, "phq9": s.phq9, "gad7": s.gad7, "phase": s.phase}
            for s in screenings
        ],
    }


def build_dashboard(db: Session, user_id: int, settings: Settings) -> dict:
    view = compute(db, user_id, settings)
    today = local_today(settings)
    first = view.checkins[0].local_date if view.checkins else None
    since = today - timedelta(days=SERIES_DAYS)
    evals = {e.day: e for e in view.evals}

    series = [
        {
            "date": c.local_date,
            **{m: getattr(c, m) for m in METRICS},
            "excluded": c.excluded_from_baseline,
            "score": evals[c.local_date].change_score,
        }
        for c in view.checkins
        if c.local_date >= since
    ]
    state = view.state
    alerts = open_alerts(db, user_id)
    interventions = list(
        db.scalars(
            select(Intervention)
            .where(Intervention.user_id == user_id, Intervention.completed.is_(False))
            .order_by(Intervention.shown_at.desc())
            .limit(6)
        )
    )
    cognitive = list(
        db.scalars(
            select(CognitiveResult)
            .where(CognitiveResult.user_id == user_id)
            .order_by(CognitiveResult.ts.desc())
            .limit(20)
        )
    )
    quality = state.quality
    return {
        "intake": intake_status(db, user_id, settings, first),
        "checkin_today": bool(view.checkins) and view.checkins[-1].local_date == today,
        "baseline": {
            "quality": quality,
            "calibration_day": min((today - first).days + 1, 999) if first else 0,
            "calibration_days": settings.engine_calibration_days,
            "checkins": len(view.checkins),
            "min_checkins": settings.engine_calibration_min_checkins,
            "calibrated_at": state.recalibrated_at or state.calibrated_at,
            "reference": {
                m: {"median": r.median, "mad": round(r.mad, 3)}
                for m, r in state.reference.items()
            },
            "normative": {
                m: {"median": r.median, "mad": r.mad} for m, r in view.normative.items()
            },
        },
        "series": series,
        "alerts": [alert_out(a) for a in alerts],
        "interventions": [
            {
                "id": i.id,
                "type": i.type,
                "title": CARDS.get(i.type, {}).get("title", i.type),
            }
            for i in interventions
        ],
        "cognitive": [
            {"ts": c.ts, "game": c.game, "rt_mean": c.rt_mean, "errors": c.errors}
            for c in reversed(cognitive)
        ],
        "show_support": quality == "comprometida"
        or any(a.detector in ("crisis", "nivel") for a in alerts),
    }
