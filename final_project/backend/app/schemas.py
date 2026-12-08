from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, Field


class OtpRequestIn(BaseModel):
    email: str = Field(max_length=254)


class OtpRequestOut(BaseModel):
    message: str
    ttl_minutes: int


class OtpVerifyIn(BaseModel):
    email: str = Field(max_length=254)
    code: str = Field(min_length=4, max_length=10)


class MeOut(BaseModel):
    pseudonym_id: str
    email: str
    role: str
    created_at: datetime


class AllowlistIn(BaseModel):
    email: str = Field(max_length=254)
    cargo: str | None = Field(default=None, max_length=120)
    unidad: str | None = Field(default=None, max_length=120)


class AllowlistOut(BaseModel):
    email: str
    cargo: str | None
    unidad: str | None
    active: bool
    added_at: datetime


class AdminUserOut(BaseModel):
    id: int
    pseudonym_id: str
    email: str
    role: str
    role_source: str
    status: str
    last_login: datetime | None


class AuditOut(BaseModel):
    id: int
    actor_id: int | None
    action: str
    target: str | None
    ts: datetime
    detail: dict | None


# --------------------------------------------------------------------------
# Bienestar
# --------------------------------------------------------------------------

Item03 = Annotated[int, Field(ge=0, le=3)]
Scale010 = Annotated[int, Field(ge=0, le=10)]


class IntakeIn(BaseModel):
    phq9_items: list[Item03] = Field(min_length=9, max_length=9)
    gad7_items: list[Item03] = Field(min_length=7, max_length=7)


class AlertOut(BaseModel):
    id: int
    ts: datetime
    detector: str
    score: float | None
    metrics_triggered: list[str]
    status: str


class IntakeOut(BaseModel):
    id: int
    ts: datetime
    phase: str
    phq9: int
    gad7: int
    phq9_severity: str
    gad7_severity: str
    crisis: bool
    new_alerts: list[AlertOut]


class IntakeStatusOut(BaseModel):
    intake_done: bool
    fin_calibracion_due: bool
    seguimiento_available: bool
    next_phase: str
    last: IntakeOut | None = None
    history: list[dict] = []


class CheckinIn(BaseModel):
    mood: Scale010
    anxiety: Scale010
    sleep_hours: float = Field(ge=0, le=16)
    social: Scale010
    stress: Scale010


class CheckinOut(BaseModel):
    id: int
    local_date: date
    mood: float
    anxiety: float
    sleep_hours: float
    social: float
    stress: float
    excluded_from_baseline: bool


class CheckinResultOut(BaseModel):
    checkin: CheckinOut
    new_alerts: list[AlertOut]
    baseline_quality: str


class CognitiveIn(BaseModel):
    game: str = Field(default="reaction_time", pattern="^[a-z_]{3,32}$")
    rt_mean: float = Field(gt=50, lt=5000)
    errors: int = Field(ge=0, le=100)
    duration: float = Field(gt=0, le=3600)


class CognitiveOut(BaseModel):
    id: int
    ts: datetime
    game: str
    rt_mean: float
    errors: int
    duration: float


class InterventionOut(BaseModel):
    id: int
    alert_id: int | None
    type: str
    title: str
    shown_at: datetime
    completed: bool


# --------------------------------------------------------------------------
# Rol profesional y consentimiento
# --------------------------------------------------------------------------


class ProfessionalRequestIn(BaseModel):
    senescyt_registro: str = Field(min_length=4, max_length=40)
    cargo: str = Field(min_length=2, max_length=120)
    unidad: str = Field(min_length=2, max_length=120)
    justificacion: str | None = Field(default=None, max_length=1000)


class ProfessionalRequestOut(BaseModel):
    id: int
    senescyt_registro: str
    cargo: str
    unidad: str
    justificacion: str | None
    status: str
    created_at: datetime
    reviewed_at: datetime | None
    motivo: str | None
    email: str | None = None  # solo en la vista admin
    pseudonym_id: str | None = None


class RejectIn(BaseModel):
    motivo: str = Field(min_length=3, max_length=500)


class ProfessionalOut(BaseModel):
    pseudonym_id: str
    email: str
    cargo: str | None
    unidad: str | None
    consented: bool


class ConsentIn(BaseModel):
    professional: str = Field(max_length=16)  # pseudonym_id del profesional
    granted: bool
