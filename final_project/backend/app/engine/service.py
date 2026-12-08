"""Puente entre el motor (funciones puras) y la BD."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.content.cards import cards_for_metrics
from app.engine.baseline import CALIBRANDO, DayRecord, Ref, Refs, Screening
from app.engine.core import BaselineState, DayEval, run_engine
from app.engine.detectors import screening_level
from app.engine.params import (
    DEFAULT_NORMATIVE,
    METRICS,
    NORMATIVE_SOURCE,
    EngineParams,
)
from app.models import (
    Alert,
    Baseline,
    Checkin,
    IntakeScreening,
    Intervention,
    NormativeReference,
    utcnow,
)

HISTORY_DAYS = 180  # el motor recorre como máximo este historial
OPEN = ("active", "seen")


def local_today(settings: Settings, now: datetime | None = None) -> date:
    now = now or utcnow()
    return (now + timedelta(hours=settings.local_utc_offset_hours)).date()


def seed_normative(db: Session) -> None:
    """Carga la referencia normativa por defecto si la tabla está vacía."""
    if db.scalar(select(NormativeReference).limit(1)) is not None:
        return
    for metric, (med, mad) in DEFAULT_NORMATIVE.items():
        db.add(
            NormativeReference(
                metric=metric, median=med, mad=mad, source=NORMATIVE_SOURCE
            )
        )
    db.commit()


def load_normative(db: Session) -> Refs:
    rows = {r.metric: r for r in db.scalars(select(NormativeReference))}
    return {
        m: Ref(rows[m].median, rows[m].mad) if m in rows else Ref(*DEFAULT_NORMATIVE[m])
        for m in METRICS
    }


def to_screening(s: IntakeScreening) -> Screening:
    return Screening(
        day=s.local_date, phq9=s.phq9, gad7=s.gad7, item9=s.phq9_item9, phase=s.phase
    )


@dataclass
class UserEngineView:
    checkins: list[Checkin]
    screenings: list[IntakeScreening]
    evals: list[DayEval]
    state: BaselineState
    normative: Refs


def compute(db: Session, user_id: int, settings: Settings) -> UserEngineView:
    """Corre el motor sobre el historial del usuario sin escribir nada."""
    since = local_today(settings) - timedelta(days=HISTORY_DAYS)
    checkins = list(
        db.scalars(
            select(Checkin)
            .where(Checkin.user_id == user_id, Checkin.local_date >= since)
            .order_by(Checkin.local_date)
        )
    )
    screenings = list(
        db.scalars(
            select(IntakeScreening)
            .where(IntakeScreening.user_id == user_id)
            .order_by(IntakeScreening.ts)
        )
    )
    normative = load_normative(db)
    days = [
        DayRecord(c.local_date, {m: float(getattr(c, m)) for m in METRICS})
        for c in checkins
    ]
    result = run_engine(
        days,
        [to_screening(s) for s in screenings],
        normative,
        EngineParams.from_settings(settings),
    )
    return UserEngineView(checkins, screenings, result.evals, result.state, normative)


def _open_alerts(db: Session, user_id: int, detector: str) -> list[Alert]:
    return list(
        db.scalars(
            select(Alert).where(
                Alert.user_id == user_id,
                Alert.detector == detector,
                Alert.status.in_(OPEN),
            )
        )
    )


def raise_alert(
    db: Session,
    user_id: int,
    detector: str,
    metrics: list[str],
    score: float | None = None,
) -> Alert:
    alert = Alert(
        user_id=user_id, detector=detector, score=score, metrics_triggered=metrics
    )
    db.add(alert)
    db.flush()
    for card in cards_for_metrics(metrics):
        db.add(Intervention(alert_id=alert.id, user_id=user_id, type=card))
    return alert


def _save_baselines(db: Session, user_id: int, view: UserEngineView, p) -> None:
    state = view.state
    existing = {
        (b.metric, b.kind): b
        for b in db.scalars(select(Baseline).where(Baseline.user_id == user_id))
    }
    if not state.active:
        for b in existing.values():
            db.delete(b)
        return
    w = p.w_personal if state.quality == "comprometida" else 1.0
    for kind, refs in (("movil", state.reference), ("referencia", state.frozen)):
        for metric, ref in refs.items():
            row = existing.get((metric, kind)) or Baseline(
                user_id=user_id, metric=metric, kind=kind
            )
            row.median = ref.median
            row.mad = ref.mad
            row.window_days = p.window_days
            row.quality = state.quality
            row.w_personal = w
            row.calibrated_at = state.recalibrated_at or state.calibrated_at
            row.updated_at = utcnow()
            db.add(row)


def evaluate_user(db: Session, user_id: int, settings: Settings) -> list[Alert]:
    """Recalcula el motor, guarda la línea base y abre/cierra alertas.

    Devuelve las alertas nuevas. Las de crisis las crea el endpoint de intake
    de inmediato; aquí se manejan nivel, cambio y tendencia.
    """
    p = EngineParams.from_settings(settings)
    view = compute(db, user_id, settings)

    for c, ev in zip(view.checkins, view.evals, strict=True):
        c.excluded_from_baseline = ev.excluded
    _save_baselines(db, user_id, view, p)

    last = view.evals[-1] if view.evals else None
    latest_scr = view.screenings[-1] if view.screenings else None
    is_current = last is not None and last.day == local_today(settings)

    # El nivel por tamizaje vale aunque el último check-in sea de otro día.
    level = set(screening_level(to_screening(latest_scr), p)) if latest_scr else set()
    if is_current:
        level |= set(last.level)
    firing: dict[str, tuple[list[str], float | None]] = {}
    if level:
        firing["nivel"] = (sorted(level), None)
    if is_current and last.change_firing:
        firing["cambio"] = (last.change_metrics, last.change_score)
    if is_current and last.trend:
        firing["tendencia"] = (sorted(last.trend), max(last.trend.values()))

    new_alerts = []
    for detector in ("nivel", "cambio", "tendencia"):
        open_alerts = _open_alerts(db, user_id, detector)
        if detector in firing:
            metrics, score = firing[detector]
            if open_alerts:
                for a in open_alerts:  # se actualiza la alerta abierta
                    a.metrics_triggered = sorted(
                        set(a.metrics_triggered) | set(metrics)
                    )
            else:
                new_alerts.append(raise_alert(db, user_id, detector, metrics, score))
        elif is_current or detector == "nivel":
            for a in open_alerts:
                a.status = "resolved"
                a.resolved_at = utcnow()
    db.flush()
    return new_alerts


def quality_label(view: UserEngineView) -> str:
    return view.state.quality if view.checkins else CALIBRANDO
