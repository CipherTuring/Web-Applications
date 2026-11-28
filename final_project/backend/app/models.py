"""Modelo de datos — Etapa 1: identidad, acceso y auditoría.

Todas las fechas se guardan como UTC "naive" para comportarse igual en
PostgreSQL y en SQLite (usado en las pruebas).
"""

import enum
import secrets
from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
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
