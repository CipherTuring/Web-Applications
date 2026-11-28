from datetime import datetime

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
