"""Estadística robusta: mediana, MAD, z-score robusto y pendiente de Theil-Sen."""

from collections.abc import Sequence
from statistics import median as _median

# 0.6745 = percentil 75 de la normal estándar: hace que |z| robusto sea
# comparable al z clásico cuando los datos son normales (Iglewicz y Hoaglin).
ROBUST_Z_CONST = 0.6745


def median(xs: Sequence[float]) -> float:
    if not xs:
        raise ValueError("median() de una secuencia vacía")
    return float(_median(xs))


def mad(xs: Sequence[float]) -> float:
    """Desviación absoluta mediana (sin escalar)."""
    m = median(xs)
    return median([abs(x - m) for x in xs])


def robust_z(x: float, med: float, mad_value: float, floor: float = 1e-6) -> float:
    """z = 0.6745 · (x − mediana) / MAD, con un piso para el MAD."""
    return ROBUST_Z_CONST * (x - med) / max(mad_value, floor)


def theil_sen_slope(xs: Sequence[float], ys: Sequence[float]) -> float:
    """Mediana de las pendientes entre todos los pares de puntos."""
    if len(xs) != len(ys):
        raise ValueError("xs y ys deben tener el mismo largo")
    slopes = [
        (ys[j] - ys[i]) / (xs[j] - xs[i])
        for i in range(len(xs))
        for j in range(i + 1, len(xs))
        if xs[j] != xs[i]
    ]
    return median(slopes) if slopes else 0.0
