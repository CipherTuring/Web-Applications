"""Pasada día a día del motor de anomalías.

El motor no guarda estado propio: recibe el historial completo (check-ins y
tamizajes) y lo recorre en orden. Así el resultado es determinista, se puede
recalcular en cada petición y el benchmark usa exactamente el mismo código.

Con ``protections=False`` se obtiene el "z-score puro" de comparación: línea
base personal móvil sin detector de nivel, sin calidad ni referencia híbrida,
sin actualización asimétrica, sin base congelada y sin tendencia.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.engine.baseline import (
    CALIBRANDO,
    COMPROMETIDA,
    CONFIABLE,
    INSUFICIENTE,
    DayRecord,
    Refs,
    Screening,
    classify_quality,
    goodness,
    hybrid_ref,
    personal_ref,
    screening_at_risk,
)
from app.engine.detectors import (
    change_score,
    crisis_check,
    level_breaches,
    level_detector,
    trend_detector,
)
from app.engine.params import EngineParams


@dataclass
class BaselineState:
    quality: str = CALIBRANDO
    calibrated_at: object | None = None
    recalibrated_at: object | None = None
    personal: Refs = field(default_factory=dict)  # móvil, solo datos personales
    reference: Refs = field(default_factory=dict)  # la que usa el detector
    frozen: Refs = field(default_factory=dict)  # mejor ventana histórica

    @property
    def active(self) -> bool:
        return self.quality in (CONFIABLE, COMPROMETIDA)


@dataclass
class DayEval:
    day: object
    quality: str
    level: list[str] = field(default_factory=list)
    change_score: float | None = None
    change_metrics: list[str] = field(default_factory=list)
    anomalous: bool = False
    change_firing: bool = False
    trend: dict[str, float] = field(default_factory=dict)
    excluded: bool = False
    crisis: bool = False

    @property
    def detectors(self) -> list[str]:
        out = []
        if self.crisis:
            out.append("crisis")
        if self.level:
            out.append("nivel")
        if self.change_firing:
            out.append("cambio")
        if self.trend:
            out.append("tendencia")
        return out

    @property
    def alert(self) -> bool:
        return bool(self.detectors)


@dataclass
class EngineResult:
    evals: list[DayEval]
    state: BaselineState


def run_engine(
    days: Sequence[DayRecord],
    screenings: Sequence[Screening],
    normative: Refs,
    p: EngineParams,
    protections: bool = True,
) -> EngineResult:
    days = sorted(days, key=lambda r: r.day)
    screenings = sorted(screenings, key=lambda s: s.day)
    state = BaselineState()
    evals: list[DayEval] = []
    if not days:
        return EngineResult(evals, state)

    first = days[0].day
    excluded: list[bool] = []
    anomalous: list[bool] = []
    recal_days = 7 * p.recalibration_weeks
    prev_day = None

    for i, rec in enumerate(days):
        d = rec.day
        past = days[:i]
        scr_upto = [s for s in screenings if s.day <= d]
        latest_scr = scr_upto[-1] if scr_upto else None
        new_scr = [s for s in scr_upto if prev_day is None or s.day > prev_day]
        ev = DayEval(day=d, quality=state.quality)

        # --- Cierre de la calibración (o extensión si fue insuficiente) ---
        if (
            state.quality in (CALIBRANDO, INSUFICIENTE)
            and (d - first).days >= p.calibration_days
        ):
            if not protections:
                if len(past) >= 3:
                    state.personal = personal_ref(past, p)
                    state.reference = state.personal
                    state.quality = CONFIABLE
                    state.calibrated_at = d
            elif len(past) < p.calibration_min_checkins:
                state.quality = INSUFICIENTE
            else:
                eligible = [r for r, x in zip(past, excluded, strict=True) if not x]
                if len(eligible) < p.min_window_points:
                    eligible = list(past)
                state.personal = personal_ref(eligible, p)
                state.quality = classify_quality(state.personal, normative, scr_upto, p)
                state.reference = _effective_ref(state, normative, p)
                state.frozen = dict(state.reference)
                state.calibrated_at = d

        if protections and state.active:
            # Un tamizaje nuevo en riesgo degrada una base confiable.
            if state.quality == CONFIABLE and any(
                screening_at_risk(s, p) for s in new_scr
            ):
                state.quality = COMPROMETIDA
                state.reference = _effective_ref(state, normative, p)

            # Recalibración: X semanas seguidas bajo los umbrales.
            if state.quality == COMPROMETIDA:
                since = state.recalibrated_at or state.calibrated_at
                recent = [r for r in past if (d - r.day).days <= recal_days]
                if (
                    (d - since).days >= recal_days
                    and len(recent) >= p.calibration_min_checkins
                    and latest_scr is not None
                    and (d - latest_scr.day).days <= recal_days
                    and not screening_at_risk(latest_scr, p)
                    and not any(level_breaches(r.values, p) for r in recent)
                ):
                    candidate = personal_ref(recent, p)
                    if (
                        classify_quality(candidate, normative, [latest_scr], p)
                        == CONFIABLE
                    ):
                        state.personal = candidate
                        state.quality = CONFIABLE
                        state.reference = candidate
                        state.recalibrated_at = d
                        if not state.frozen or goodness(
                            candidate, normative
                        ) > goodness(state.frozen, normative):
                            state.frozen = dict(candidate)

        # --- Actualización de la línea base móvil ---
        if state.active:
            window = [
                r
                for r, x in zip(past, excluded, strict=True)
                if (d - r.day).days <= p.window_days and not (protections and x)
            ]
            if len(window) >= p.min_window_points:
                state.personal = personal_ref(window, p)
                state.reference = (
                    _effective_ref(state, normative, p)
                    if protections
                    else state.personal
                )
                # Guardar la mejor ventana confiable como referencia congelada.
                if (
                    protections
                    and state.quality == CONFIABLE
                    and goodness(state.personal, normative)
                    > goodness(state.frozen, normative)
                ):
                    state.frozen = dict(state.personal)
        ev.quality = state.quality

        # --- Detectores ---
        breaches = level_breaches(rec.values, p) if protections else set()
        if protections:
            ev.level = level_detector(days[: i + 1], latest_scr, p)
            ev.crisis = any(crisis_check(s) for s in new_scr)
            recent = [
                r for r in days[: i + 1] if (d - r.day).days < p.trend_window_days
            ]
            ev.trend = trend_detector(recent, normative, p)

        if state.active and state.reference:
            refs = [state.reference]
            if protections and state.frozen:
                refs.append(state.frozen)
            score, per_metric = change_score(rec.values, refs, p)
            ev.change_score = round(score, 3)
            ev.anomalous = score >= p.z_threshold
            ev.change_metrics = [m for m, v in per_metric.items() if v >= p.z_threshold]
        anomalous.append(ev.anomalous)
        n = p.consecutive_days
        ev.change_firing = len(anomalous) >= n and all(anomalous[-n:])

        # Actualización asimétrica: lo anómalo o sobre el umbral no entra.
        ev.excluded = protections and (ev.anomalous or bool(breaches))
        excluded.append(ev.excluded)

        evals.append(ev)
        prev_day = d

    return EngineResult(evals, state)


def _effective_ref(state: BaselineState, normative: Refs, p: EngineParams) -> Refs:
    if state.quality == COMPROMETIDA:
        return hybrid_ref(state.personal, normative, p.w_personal)
    return dict(state.personal)
