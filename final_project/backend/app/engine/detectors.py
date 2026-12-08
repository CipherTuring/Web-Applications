"""Detectores: nivel (absoluto), cambio (personal), tendencia y crisis."""

from collections.abc import Sequence

from app.engine.baseline import DayRecord, Refs, Screening, screening_at_risk
from app.engine.params import METRICS, EngineParams
from app.engine.stats import robust_z, theil_sen_slope


def level_breaches(values: dict[str, float], p: EngineParams) -> set[str]:
    """Métricas que hoy cruzan un umbral absoluto (aunque sea un solo día)."""
    return {r.metric for r in p.level_rules if r.breached(values[r.metric])}


def level_detector(
    records: Sequence[DayRecord],
    latest_screening: Screening | None,
    p: EngineParams,
) -> list[str]:
    """Activo desde el día 1. ``records`` termina en el día evaluado.

    Dispara si una regla se cumple en los últimos N check-ins seguidos o si el
    último tamizaje está sobre el umbral clínico (PHQ-9 o GAD-7 >= 10).
    """
    fired: list[str] = []
    for rule in p.level_rules:
        tail = records[-rule.days :]
        if len(tail) == rule.days and all(
            rule.breached(r.values[rule.metric]) for r in tail
        ):
            fired.append(rule.metric)
    if latest_screening and latest_screening.phq9 >= p.phq9_threshold:
        fired.append("phq9")
    if latest_screening and latest_screening.gad7 >= p.gad7_threshold:
        fired.append("gad7")
    return fired


def screening_level(s: Screening, p: EngineParams) -> list[str]:
    if not screening_at_risk(s, p):
        return []
    out = []
    if s.phq9 >= p.phq9_threshold:
        out.append("phq9")
    if s.gad7 >= p.gad7_threshold:
        out.append("gad7")
    return out


def change_score(
    values: dict[str, float], refs: Sequence[Refs], p: EngineParams
) -> tuple[float, dict[str, float]]:
    """Score compuesto = media ponderada del |z| adverso por métrica.

    Si hay varias referencias (móvil y congelada) se toma, por métrica, la
    peor desviación.
    """
    per_metric: dict[str, float] = {}
    for m, direction in METRICS.items():
        worst = 0.0
        for ref in refs:
            z = robust_z(values[m], ref[m].median, ref[m].mad)
            worst = max(worst, -direction * z)
        per_metric[m] = worst
    total_w = sum(p.weights.values())
    score = sum(p.weights[m] * v for m, v in per_metric.items()) / total_w
    return score, per_metric


def trend_detector(
    records: Sequence[DayRecord], normative: Refs, p: EngineParams
) -> dict[str, float]:
    """Pendiente de Theil-Sen en la ventana reciente, expresada como cambio
    adverso total en la ventana medido en MADs normativos."""
    if len(records) < p.trend_min_points:
        return {}
    xs = [float(r.day.toordinal()) for r in records]
    fired = {}
    for m, direction in METRICS.items():
        slope = theil_sen_slope(xs, [r.values[m] for r in records])
        change = -direction * slope * p.trend_window_days / normative[m].mad
        if change >= p.trend_threshold:
            fired[m] = round(change, 2)
    return fired


def crisis_check(s: Screening) -> bool:
    """Ítem 9 del PHQ-9 (ideación suicida) > 0: recursos de crisis sin espera."""
    return s.item9 > 0
