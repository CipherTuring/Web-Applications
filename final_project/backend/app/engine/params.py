"""Parámetros del motor de anomalías.

Los valores por defecto están en ``app.config.Settings`` (variables ENGINE_*)
para poder ajustarlos sin tocar código. Este módulo no depende de la BD, así
que también lo usa el benchmark sintético.
"""

from dataclasses import dataclass, field

# Métricas del check-in y su dirección: +1 = más alto es mejor,
# -1 = más alto es peor. Solo las desviaciones adversas cuentan.
METRICS: dict[str, int] = {
    "mood": 1,
    "anxiety": -1,
    "sleep_hours": 1,
    "social": 1,
    "stress": -1,
}

# Referencia normativa por defecto (mediana, MAD) para estudiantes sanos.
# Son valores provisionales: se reemplazan con literatura o con el piloto
# editando la tabla normative_reference.
DEFAULT_NORMATIVE: dict[str, tuple[float, float]] = {
    "mood": (7.0, 1.5),
    "anxiety": (3.0, 1.5),
    "sleep_hours": (7.0, 0.75),
    "social": (6.0, 1.5),
    "stress": (4.0, 1.5),
}
NORMATIVE_SOURCE = "placeholder — reemplazar con literatura/piloto"


@dataclass(frozen=True)
class LevelRule:
    """Umbral absoluto: ``metric op value`` durante ``days`` check-ins seguidos."""

    metric: str
    op: str  # "le" (<=), "lt" (<), "ge" (>=)
    value: float
    days: int

    def breached(self, x: float) -> bool:
        if self.op == "le":
            return x <= self.value
        if self.op == "lt":
            return x < self.value
        return x >= self.value


DEFAULT_LEVEL_RULES: tuple[LevelRule, ...] = (
    LevelRule("mood", "le", 2, 2),
    LevelRule("stress", "ge", 9, 2),
    LevelRule("anxiety", "ge", 9, 2),
    LevelRule("sleep_hours", "lt", 5, 3),
)


@dataclass
class EngineParams:
    phq9_threshold: int = 10
    gad7_threshold: int = 10
    z_threshold: float = 1.0
    consecutive_days: int = 2
    w_personal: float = 0.3
    calibration_days: int = 14
    calibration_min_checkins: int = 10
    window_days: int = 28
    min_window_points: int = 7
    recalibration_weeks: int = 3
    trend_window_days: int = 28
    trend_min_points: int = 14
    trend_threshold: float = 2.0
    # Una mediana personal a más de esta distancia adversa (en MADs
    # normativos) de la referencia normativa cuenta como "fuera de rango".
    normative_range_z: float = 1.5
    # Piso del MAD para no dividir por ~0 cuando el usuario es muy constante.
    mad_floor: dict[str, float] = field(
        default_factory=lambda: {
            "mood": 1.0,
            "anxiety": 1.0,
            "sleep_hours": 0.75,
            "social": 1.0,
            "stress": 1.0,
        }
    )
    weights: dict[str, float] = field(
        default_factory=lambda: dict.fromkeys(METRICS, 1.0)
    )
    level_rules: tuple[LevelRule, ...] = DEFAULT_LEVEL_RULES

    @classmethod
    def from_settings(cls, s) -> "EngineParams":
        return cls(
            phq9_threshold=s.engine_phq9_threshold,
            gad7_threshold=s.engine_gad7_threshold,
            z_threshold=s.engine_z_threshold,
            consecutive_days=s.engine_consecutive_days,
            w_personal=s.engine_w_personal,
            calibration_days=s.engine_calibration_days,
            calibration_min_checkins=s.engine_calibration_min_checkins,
            window_days=s.engine_window_days,
            recalibration_weeks=s.engine_recalibration_weeks,
            trend_window_days=s.engine_trend_window_days,
            trend_threshold=s.engine_trend_threshold,
        )
