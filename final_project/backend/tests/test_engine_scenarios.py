"""Propiedades clave del motor sobre los escenarios sintéticos (§8)."""

from datetime import timedelta

from app.engine.baseline import COMPROMETIDA, CONFIABLE, Ref
from app.engine.core import run_engine
from app.engine.params import DEFAULT_NORMATIVE, EngineParams
from app.engine.synthetic import START, make_user

P = EngineParams()
NORM = {m: Ref(*v) for m, v in DEFAULT_NORMATIVE.items()}
SEEDS = range(8)


def _run(user, protections=True):
    return run_engine(user.days, user.screenings, NORM, P, protections=protections)


def test_b_depressed_from_start_full_engine_alerts_pure_z_does_not():
    for seed in SEEDS:
        user = make_user("b", seed)
        full = _run(user)
        pure = _run(user, protections=False)
        assert full.state.quality == COMPROMETIDA
        assert all(e.alert for e in full.evals), seed  # nivel desde el día 1
        assert not any(e.change_firing for e in pure.evals), seed


def test_b_hybrid_reference_keeps_deviation_visible():
    """Con la referencia híbrida, el mismo estado malo sigue dando score > 0."""
    for seed in SEEDS:
        full = _run(make_user("b", seed))
        pure = _run(make_user("b", seed), protections=False)
        after = [e for e in full.evals if e.change_score is not None]
        after_pure = [e for e in pure.evals if e.change_score is not None]
        mean_full = sum(e.change_score for e in after) / len(after)
        mean_pure = sum(e.change_score for e in after_pure) / len(after_pure)
        assert mean_full > 2 * mean_pure, seed


def test_a_sudden_drop_detected():
    for seed in SEEDS:
        user = make_user("a", seed)
        evals = _run(user).evals
        drop = [e for e in evals if user.labels[e.day]]
        assert sum(e.alert for e in drop) >= len(drop) // 2, seed


def test_c_gradual_decline_detected_by_trend_or_frozen_baseline():
    for seed in SEEDS:
        user = make_user("c", seed)
        evals = _run(user).evals
        risky = [e for e in evals if user.labels[e.day]]
        assert any(e.trend or e.change_firing for e in risky), seed


def test_d_improvement_recalibrates_without_false_alarms():
    late = START + timedelta(days=49)  # dos semanas después de mejorar
    for seed in SEEDS:
        user = make_user("d", seed)
        result = _run(user)
        assert result.state.quality == CONFIABLE, seed
        assert result.state.recalibrated_at is not None
        assert not any(e.alert for e in result.evals if e.day >= late), seed


def test_e_healthy_control_has_few_false_alarms():
    total = flagged = 0
    for seed in SEEDS:
        evals = _run(make_user("e", seed)).evals
        total += len(evals)
        flagged += sum(e.alert for e in evals)
    assert flagged / total < 0.05
