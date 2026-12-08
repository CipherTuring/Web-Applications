from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuración leída de variables de entorno (o de un archivo .env)."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "development"
    database_url: str = "sqlite:///./dev.db"

    # Dominio institucional permitido (comparación exacta, ver email_domain.py)
    allowed_email_domain: str = "yachaytech.edu.ec"

    # Admins iniciales: lista separada por comas. No se crean desde la UI.
    admin_emails: str = ""

    # Sesión
    jwt_secret: str = "cambia-esto-en-produccion"
    jwt_algorithm: str = "HS256"
    session_hours: int = 8
    cookie_secure: bool = False  # True en producción (HTTPS)

    # OTP
    otp_length: int = 6
    otp_ttl_minutes: int = 10
    otp_max_attempts: int = 5
    otp_max_requests_per_email: int = 3  # por ventana
    otp_max_requests_per_ip: int = 10  # por ventana
    otp_request_window_minutes: int = 15

    # Correo (Mailpit en desarrollo)
    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_user: str = ""
    smtp_pass: str = ""
    smtp_starttls: bool = False
    mail_from: str = "Bienestar YT <no-reply@bienestar.local>"

    # Día local (Ecuador continental: UTC-5, sin horario de verano)
    local_utc_offset_hours: int = -5

    # Motor de anomalías (ver app/engine y PLANIFICACION.md §5)
    engine_phq9_threshold: int = 10  # Kroenke et al., 2001 (moderado)
    engine_gad7_threshold: int = 10  # Spitzer et al., 2006 (moderado)
    engine_z_threshold: float = 1.0  # score compuesto (media ponderada de |z|)
    engine_consecutive_days: int = 2  # N días seguidos sobre el umbral
    engine_w_personal: float = 0.3  # peso personal en la referencia híbrida
    engine_calibration_days: int = 14
    engine_calibration_min_checkins: int = 10
    engine_window_days: int = 28  # ventana móvil de la línea base
    engine_recalibration_weeks: int = 3
    engine_trend_window_days: int = 28
    engine_trend_threshold: float = 2.0  # cambio adverso en MADs normativos

    @field_validator("allowed_email_domain")
    @classmethod
    def _lower_domain(cls, v: str) -> str:
        return v.strip().lower()

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def is_production(self) -> bool:
        return self.env.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()
