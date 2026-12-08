"""Usuarios sintéticos con anomalías inyectadas (PLANIFICACION.md §8).

Cada día tiene una "severidad" s en [0, 1]: 0 = estado sano propio del
usuario, 1 = estado depresivo. La etiqueta de verdad es ``s >= 0.4``
(estado de riesgo que el sistema debería señalar).

Escenarios:
  a) sano con una caída brusca de 10 días;
  b) arranca en estado depresivo y se mantiene igual;
  c) deterioro gradual a lo largo de 4 semanas;
  d) arranca mal y mejora (no debe haber falsas alarmas después);
  e) control: sano todo el tiempo (mide falsas alarmas).
"""

import random
from dataclasses import dataclass
from datetime import date, timedelta

from app.engine.baseline import DayRecord, Screening

START = date(2026, 1, 5)
RISK_SEVERITY = 0.4

# (sano, deprimido, ruido) por métrica
PROFILE = {
    "mood": (7.0, 3.0, 1.0),
    "anxiety": (3.0, 6.5, 1.0),
    "sleep_hours": (7.0, 5.5, 0.6),
    "social": (6.0, 3.0, 1.2),
    "stress": (4.0, 7.0, 1.0),
}

SCENARIOS = {
    "a": "Healthy user with a sudden drop",
    "b": "Starts depressed and stays the same",
    "c": "Gradual decline over 4 weeks",
    "d": "Starts depressed and improves",
    "e": "Healthy throughout (control)",
}


@dataclass
class SyntheticUser:
    scenario: str
    days: list[DayRecord]
    screenings: list[Screening]
    labels: dict[date, bool]


def severity_curve(scenario: str) -> list[float]:
    if scenario == "a":
        return [0.0] * 40 + [0.8] * 10 + [0.0] * 10
    if scenario == "b":
        return [0.85] * 56
    if scenario == "c":
        ramp = [0.9 * k / 27 for k in range(28)]
        return [0.0] * 28 + ramp + [0.9] * 7
    if scenario == "d":
        ramp = [0.85 * (1 - k / 13) for k in range(14)]
        return [0.85] * 21 + ramp + [0.0] * 35
    if scenario == "e":
        return [0.0] * 60
    raise ValueError(scenario)


def _clip(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


def make_user(scenario: str, seed: int, skip_prob: float = 0.1) -> SyntheticUser:
    rng = random.Random(f"{scenario}-{seed}")
    # Cada usuario tiene su propio "sano", algo distinto de la norma.
    offsets = {m: rng.uniform(-0.7, 0.7) for m in PROFILE}
    curve = severity_curve(scenario)
    days, labels, screenings = [], {}, []
    for k, s in enumerate(curve):
        d = START + timedelta(days=k)
        labels[d] = s >= RISK_SEVERITY
        # Tamizaje: al registrarse, al cerrar la calibración y luego semanal.
        if k == 0 or k % 7 == 0:
            phase = "seguimiento"
            if k == 0:
                phase = "intake"
            elif k == 14:
                phase = "fin_calibracion"
            screenings.append(
                Screening(
                    day=d,
                    phq9=int(_clip(round(3 + 13 * s + rng.gauss(0, 1.5)), 0, 27)),
                    gad7=int(_clip(round(3 + 10 * s + rng.gauss(0, 1.5)), 0, 21)),
                    item9=0,
                    phase=phase,
                )
            )
        if k > 0 and rng.random() < skip_prob:
            continue
        values = {}
        for m, (healthy, depressed, noise) in PROFILE.items():
            base = healthy + offsets[m]
            x = base + s * (depressed - base) + rng.gauss(0, noise)
            if m == "sleep_hours":
                values[m] = round(_clip(x, 0, 14) * 2) / 2
            else:
                values[m] = float(_clip(round(x), 0, 10))
        days.append(DayRecord(day=d, values=values))
    return SyntheticUser(scenario, days, screenings, labels)
