"""Modelo de datos: identidad y acceso, datos de bienestar, motor y consentimiento.

Todas las fechas se guardan como UTC "naive" para comportarse igual en
PostgreSQL y en SQLite (usado en las pruebas).
"""

import enum
import secrets
from datetime import UTC, date, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def new_pseudonym() -> str:
    return "YT-" + secrets.token_hex(4).upper()


class Role(str, enum.Enum):
    student = "student"
    professional = "professional"
    admin = "admin"


class RoleSource(str, enum.Enum):
    """De dónde salió el rol actual (para saber qué revocar)."""

    default = "default"  # todo usuario nuevo: student
    allowlist = "allowlist"  # profesional por lista blanca
    request = "request"  # profesional por solicitud aprobada
    admin_env = "admin_env"  # admin por ADMIN_EMAILS


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    pseudonym_id: Mapped[str] = mapped_column(
        String(16), unique=True, default=new_pseudonym
    )
    role: Mapped[Role] = mapped_column(
        Enum(Role, native_enum=False, length=16), default=Role.student
    )
    role_source: Mapped[RoleSource] = mapped_column(
        Enum(RoleSource, native_enum=False, length=16), default=RoleSource.default
    )
    status: Mapped[str] = mapped_column(String(16), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)

    identity: Mapped["Identity"] = relationship(back_populates="user", uselist=False)


class Identity(Base):
    """Identidad real, separada de los datos de bienestar (que usan user_id)."""

    __tablename__ = "identities"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime)
    last_login: Mapped[datetime | None] = mapped_column(DateTime)

    user: Mapped[User] = relationship(back_populates="identity")


class OtpCode(Base):
    __tablename__ = "otp_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(254), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)


class ProfessionalAllowlist(Base):
    __tablename__ = "professional_allowlist"

    email: Mapped[str] = mapped_column(String(254), primary_key=True)
    cargo: Mapped[str | None] = mapped_column(String(120))
    unidad: Mapped[str | None] = mapped_column(String(120))
    added_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    added_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(64))
    target: Mapped[str | None] = mapped_column(String(254))
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow, index=True)
    detail: Mapped[dict | None] = mapped_column(JSON)


# --------------------------------------------------------------------------
# Datos de bienestar (referencian user_id, nunca el correo)
# --------------------------------------------------------------------------


class IntakeScreening(Base):
    """Tamizaje PHQ-9 + GAD-7. Los totales se calculan en el servidor."""

    __tablename__ = "intake_screenings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    local_date: Mapped[date] = mapped_column(Date)
    phq9_items: Mapped[list] = mapped_column(JSON)
    gad7_items: Mapped[list] = mapped_column(JSON)
    phq9: Mapped[int] = mapped_column(Integer)
    phq9_item9: Mapped[int] = mapped_column(Integer)
    gad7: Mapped[int] = mapped_column(Integer)
    phase: Mapped[str] = mapped_column(String(20))  # intake|fin_calibracion|seguimiento


class Checkin(Base):
    """Check-in diario (uno por día local; el segundo reemplaza al primero)."""

    __tablename__ = "checkins"
    __table_args__ = (UniqueConstraint("user_id", "local_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    local_date: Mapped[date] = mapped_column(Date)
    mood: Mapped[float] = mapped_column(Float)
    anxiety: Mapped[float] = mapped_column(Float)
    sleep_hours: Mapped[float] = mapped_column(Float)
    social: Mapped[float] = mapped_column(Float)
    stress: Mapped[float] = mapped_column(Float)
    excluded_from_baseline: Mapped[bool] = mapped_column(Boolean, default=False)


class CognitiveResult(Base):
    __tablename__ = "cognitive_results"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    game: Mapped[str] = mapped_column(String(32))
    rt_mean: Mapped[float] = mapped_column(Float)  # ms
    errors: Mapped[int] = mapped_column(Integer)
    duration: Mapped[float] = mapped_column(Float)  # s


# --------------------------------------------------------------------------
# Motor de anomalías e intervenciones
# --------------------------------------------------------------------------


class Baseline(Base):
    """Foto de la última línea base calculada (kind: movil | referencia)."""

    __tablename__ = "baselines"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    metric: Mapped[str] = mapped_column(String(20), primary_key=True)
    kind: Mapped[str] = mapped_column(String(12), primary_key=True)
    median: Mapped[float] = mapped_column(Float)
    mad: Mapped[float] = mapped_column(Float)
    window_days: Mapped[int] = mapped_column(Integer)
    quality: Mapped[str] = mapped_column(String(16))
    w_personal: Mapped[float] = mapped_column(Float)
    calibrated_at: Mapped[date | None] = mapped_column(Date)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class NormativeReference(Base):
    __tablename__ = "normative_reference"

    metric: Mapped[str] = mapped_column(String(20), primary_key=True)
    median: Mapped[float] = mapped_column(Float)
    mad: Mapped[float] = mapped_column(Float)
    source: Mapped[str] = mapped_column(String(200))


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    detector: Mapped[str] = mapped_column(String(16))  # nivel|cambio|tendencia|crisis
    score: Mapped[float | None] = mapped_column(Float)
    metrics_triggered: Mapped[list] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(12), default="active")
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime)


class Intervention(Base):
    __tablename__ = "interventions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alert_id: Mapped[int | None] = mapped_column(ForeignKey("alerts.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    type: Mapped[str] = mapped_column(String(32))
    shown_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    completed: Mapped[bool] = mapped_column(Boolean, default=False)


# --------------------------------------------------------------------------
# Rol profesional y consentimiento
# --------------------------------------------------------------------------


class ProfessionalRequest(Base):
    __tablename__ = "professional_requests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    senescyt_registro: Mapped[str] = mapped_column(String(40))
    cargo: Mapped[str] = mapped_column(String(120))
    unidad: Mapped[str] = mapped_column(String(120))
    justificacion: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime)
    motivo: Mapped[str | None] = mapped_column(Text)


class Consent(Base):
    """El estudiante (user_id) autoriza a un profesional a ver sus datos."""

    __tablename__ = "consents"
    __table_args__ = (UniqueConstraint("user_id", "professional_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    professional_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    granted: Mapped[bool] = mapped_column(Boolean, default=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
