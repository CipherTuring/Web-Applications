"""Línea base: referencia personal, calidad y referencia híbrida."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.engine.params import METRICS, EngineParams
from app.engine.stats import mad, median, robust_z

CONFIABLE = "confiable"
COMPROMETIDA = "comprometida"
INSUFICIENTE = "insuficiente"
CALIBRANDO = "calibrando"


@dataclass(frozen=True)
class Ref:
    median: float
    mad: float


@dataclass(frozen=True)
class DayRecord:
    """Un check-in diario: fecha local y valor de cada métrica."""

    day: object  # datetime.date (object para no atar el tipo en el benchmark)
    values: dict[str, float]


@dataclass(frozen=True)
class Screening:
    day: object
    phq9: int
    gad7: int
    item9: int = 0
    phase: str = "seguimiento"


Refs = dict[str, Ref]


def personal_ref(records: Sequence[DayRecord], p: EngineParams) -> Refs:
    out: Refs = {}
    for m in METRICS:
        xs = [r.values[m] for r in records]
        out[m] = Ref(median(xs), max(mad(xs), p.mad_floor[m]))
    return out


def hybrid_ref(personal: Refs, normative: Refs, w: float) -> Refs:
    """ref = w·personal + (1−w)·normativa (shrinkage hacia estudiantes sanos)."""
    return {
        m: Ref(
            w * personal[m].median + (1 - w) * normative[m].median,
            w * personal[m].mad + (1 - w) * normative[m].mad,
        )
        for m in METRICS
    }


def adverse_vs_normative(personal: Refs, normative: Refs) -> dict[str, float]:
    """Cuántos MADs normativos se aleja cada mediana personal hacia lo malo."""
    out = {}
    for m, direction in METRICS.items():
        z = robust_z(personal[m].median, normative[m].median, normative[m].mad)
        out[m] = max(0.0, -direction * z)
    return out


def screening_at_risk(s: Screening | None, p: EngineParams) -> bool:
    return bool(s and (s.phq9 >= p.phq9_threshold or s.gad7 >= p.gad7_threshold))


def classify_quality(
    personal: Refs,
    normative: Refs,
    screenings: Sequence[Screening],
    p: EngineParams,
) -> str:
    """confiable solo si todos los tamizajes dados están bajo los umbrales
    clínicos y las medianas personales están dentro del rango normativo."""
    if any(screening_at_risk(s, p) for s in screenings):
        return COMPROMETIDA
    if any(
        v > p.normative_range_z
        for v in adverse_vs_normative(personal, normative).values()
    ):
        return COMPROMETIDA
    return CONFIABLE


def goodness(ref: Refs, normative: Refs) -> float:
    """Más alto = más sano. Sirve para elegir la mejor ventana a congelar."""
    if not ref:
        return float("-inf")
    return sum(
        direction * robust_z(ref[m].median, normative[m].median, normative[m].mad)
        for m, direction in METRICS.items()
    )
