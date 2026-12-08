from datetime import date, timedelta

import pytest

from app.engine.baseline import (
    COMPROMETIDA,
    CONFIABLE,
    INSUFICIENTE,
    DayRecord,
    Ref,
    Screening,
    classify_quality,
    hybrid_ref,
)
from app.engine.core import run_engine
from app.engine.detectors import (
    change_score,
    crisis_check,
    level_detector,
    trend_detector,
)
from app.engine.params import DEFAULT_NORMATIVE, EngineParams

P = EngineParams()
NORM = {m: Ref(*v) for m, v in DEFAULT_NORMATIVE.items()}
HEALTHY = {"mood": 7, "anxiety": 3, "sleep_hours": 7, "social": 6, "stress": 4}
BAD = {"mood": 2, "anxiety": 8, "sleep_hours": 4.5, "social": 2, "stress": 8}
D0 = date(2026, 3, 2)
OK_SCR = Screening(day=D0, phq9=3, gad7=2)


def days(*values, start=D0):
    return [DayRecord(start + timedelta(days=k), dict(v)) for k, v in enumerate(values)]


def jitter(k):
    """Variación pequeña y determinista alrededor del estado sano."""
    v = dict(HEALTHY)
    v["mood"] += (k % 3) - 1
    v["stress"] += ((k + 1) % 3) - 1
    return v


# --- Detector de nivel ---------------------------------------------------------


def test_level_needs_consecutive_days():
    assert level_detector(days(HEALTHY, BAD), None, P) == []
    fired = level_detector(days(HEALTHY, BAD, BAD), None, P)
    assert "mood" in fired
    assert "stress" not in fired  # 8 < 9
    assert "sleep_hours" not in fired  # exige 3 días seguidos
    assert "sleep_hours" in level_detector(days(BAD, BAD, BAD), None, P)


def test_level_from_screening_thresholds():
    assert level_detector([], Screening(D0, phq9=10, gad7=3), P) == ["phq9"]
    assert level_detector([], Screening(D0, phq9=9, gad7=12), P) == ["gad7"]
    assert level_detector([], Screening(D0, phq9=9, gad7=9), P) == []


def test_crisis_on_item9():
    assert crisis_check(Screening(D0, phq9=3, gad7=0, item9=1))
    assert not crisis_check(Screening(D0, phq9=20, gad7=15, item9=0))


# --- Detector de cambio --------------------------------------------------------


def test_change_score_counts_only_adverse_direction():
    ref = {m: Ref(v, 1.0) for m, v in HEALTHY.items()}
    better = dict(HEALTHY, mood=10, stress=0, sleep_hours=9)
    score, per = change_score(better, [ref], P)
    assert score == 0 and all(v == 0 for v in per.values())
    score, per = change_score(BAD, [ref], P)
    assert score > P.z_threshold and per["mood"] > 0 and per["stress"] > 0


def test_change_score_uses_worst_of_two_references():
    moving = {m: Ref(v, 1.0) for m, v in BAD.items()}  # base "absorbida"
    frozen = {m: Ref(v, 1.0) for m, v in HEALTHY.items()}
    only_moving, _ = change_score(BAD, [moving], P)
    both, _ = change_score(BAD, [moving, frozen], P)
    assert only_moving == 0 and both > P.z_threshold


def test_hybrid_reference_formula():
    personal = {m: Ref(3.0, 1.0) for m in NORM}
    h = hybrid_ref(personal, NORM, 0.3)
    assert h["mood"].median == pytest.approx(0.3 * 3 + 0.7 * 7)
    assert h["mood"].mad == pytest.approx(0.3 * 1 + 0.7 * 1.5)


# --- Calidad de la línea base ---------------------------------------------------


def test_quality_confiable_when_healthy():
    personal = {m: Ref(v, 1.0) for m, v in HEALTHY.items()}
    assert classify_quality(personal, NORM, [OK_SCR], P) == CONFIABLE


def test_quality_comprometida_by_screening():
    personal = {m: Ref(v, 1.0) for m, v in HEALTHY.items()}
    risky = Screening(D0, phq9=14, gad7=3)
    assert classify_quality(personal, NORM, [risky], P) == COMPROMETIDA


def test_quality_comprometida_by_median_out_of_range():
    personal = {m: Ref(v, 1.0) for m, v in BAD.items()}
    assert classify_quality(personal, NORM, [OK_SCR], P) == COMPROMETIDA


def test_calibration_insufficient_with_few_checkins():
    # 3 check-ins en 20 días: no alcanza el mínimo de 10.
    recs = [
        DayRecord(D0, HEALTHY),
        DayRecord(D0 + timedelta(days=5), HEALTHY),
        DayRecord(D0 + timedelta(days=20), HEALTHY),
    ]
    result = run_engine(recs, [OK_SCR], NORM, P)
    assert result.state.quality == INSUFICIENTE
    assert result.evals[-1].change_score is None  # solo nivel funciona


# --- Pasada completa -----------------------------------------------------------


def test_asymmetric_update_excludes_anomalous_days():
    recs = days(*[jitter(k) for k in range(20)], BAD, BAD, HEALTHY)
    result = run_engine(recs, [OK_SCR], NORM, P)
    assert result.state.quality == CONFIABLE
    bad_evals = result.evals[20:22]
    assert all(e.excluded for e in bad_evals)
    assert bad_evals[1].change_firing  # N=2 días seguidos
    assert not result.evals[22].excluded  # la mejora sí entra
    # La línea base no se movió hacia el mal estado.
    assert result.state.reference["mood"].median >= 6


def test_new_risky_screening_degrades_confiable_baseline():
    recs = days(*[jitter(k) for k in range(20)])
    risky = Screening(D0 + timedelta(days=18), phq9=15, gad7=4)
    result = run_engine(recs, [OK_SCR, risky], NORM, P)
    assert result.state.quality == COMPROMETIDA


def test_trend_detects_gradual_decline():
    recs = days(
        *[dict(HEALTHY, mood=7 - k * 0.15, stress=4 + k * 0.15) for k in range(28)]
    )
    fired = trend_detector(recs, NORM, P)
    assert "mood" in fired and "stress" in fired


def test_trend_ignores_improvement():
    recs = days(*[dict(HEALTHY, mood=3 + k * 0.15) for k in range(28)])
    assert trend_detector(recs, NORM, P) == {}


def test_pure_mode_has_no_protections():
    recs = days(*[BAD] * 30)
    scr = [Screening(D0, phq9=18, gad7=14)]
    full = run_engine(recs, scr, NORM, P).evals[-1]
    pure = run_engine(recs, scr, NORM, P, protections=False).evals[-1]
    assert full.alert and "nivel" in full.detectors
    assert not pure.alert
