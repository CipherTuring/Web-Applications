"""Rol profesional: solicitud (SENESCYT), consentimiento y dashboard.

Un profesional verificado solo ve a los estudiantes que le dieron
consentimiento, por seudónimo, y cada acceso queda en audit_log.
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.dashboard import build_dashboard, open_alerts
from app.db import get_db
from app.deps import current_user, require_roles
from app.models import (
    Checkin,
    Consent,
    ProfessionalAllowlist,
    ProfessionalRequest,
    Role,
    User,
    utcnow,
)
from app.roles import audit
from app.schemas import (
    ConsentIn,
    ProfessionalOut,
    ProfessionalRequestIn,
    ProfessionalRequestOut,
)

router = APIRouter(prefix="/api", tags=["profesional"])
require_professional = require_roles(Role.professional)


def request_out(r: ProfessionalRequest, admin_view: bool = False, db=None):
    out = ProfessionalRequestOut(
        id=r.id,
        senescyt_registro=r.senescyt_registro,
        cargo=r.cargo,
        unidad=r.unidad,
        justificacion=r.justificacion,
        status=r.status,
        created_at=r.created_at,
        reviewed_at=r.reviewed_at,
        motivo=r.motivo,
    )
    if admin_view and db is not None:
        u = db.get(User, r.user_id)
        out.email = u.identity.email if u and u.identity else None
        out.pseudonym_id = u.pseudonym_id if u else None
    return out


# --- Solicitud del rol (la hace un estudiante) -------------------------------


@router.post(
    "/professional-requests",
    response_model=ProfessionalRequestOut,
    status_code=status.HTTP_201_CREATED,
)
def create_request(
    body: ProfessionalRequestIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    if user.role != Role.student:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Tu cuenta ya tiene un rol especial"
        )
    pending = db.scalar(
        select(ProfessionalRequest).where(
            ProfessionalRequest.user_id == user.id,
            ProfessionalRequest.status == "pending",
        )
    )
    if pending:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Ya tienes una solicitud pendiente"
        )
    r = ProfessionalRequest(user_id=user.id, **body.model_dump())
    db.add(r)
    db.flush()
    audit(
        db,
        "professional_request",
        actor_id=user.id,
        target=user.pseudonym_id,
        detail={"request_id": r.id, "senescyt": body.senescyt_registro},
    )
    db.commit()
    return request_out(r)


@router.get("/professional-requests/me", response_model=list[ProfessionalRequestOut])
def my_requests(db: Session = Depends(get_db), user: User = Depends(current_user)):
    rows = db.scalars(
        select(ProfessionalRequest)
        .where(ProfessionalRequest.user_id == user.id)
        .order_by(ProfessionalRequest.created_at.desc())
    )
    return [request_out(r) for r in rows]


# --- Consentimiento (lo da un estudiante) ------------------------------------


def _professional_info(db: Session, pro: User) -> tuple[str | None, str | None]:
    entry = db.get(ProfessionalAllowlist, pro.identity.email)
    if entry and entry.active:
        return entry.cargo, entry.unidad
    req = db.scalar(
        select(ProfessionalRequest)
        .where(
            ProfessionalRequest.user_id == pro.id,
            ProfessionalRequest.status == "approved",
        )
        .order_by(ProfessionalRequest.reviewed_at.desc())
    )
    return (req.cargo, req.unidad) if req else (None, None)


@router.get("/professionals", response_model=list[ProfessionalOut])
def list_professionals(
    db: Session = Depends(get_db), user: User = Depends(current_user)
):
    granted = set(
        db.scalars(
            select(Consent.professional_id).where(
                Consent.user_id == user.id, Consent.granted.is_(True)
            )
        )
    )
    out = []
    for pro in db.scalars(select(User).where(User.role == Role.professional)):
        if pro.id == user.id or pro.status != "active" or pro.identity is None:
            continue
        cargo, unidad = _professional_info(db, pro)
        out.append(
            ProfessionalOut(
                pseudonym_id=pro.pseudonym_id,
                email=pro.identity.email,
                cargo=cargo,
                unidad=unidad,
                consented=pro.id in granted,
            )
        )
    return out


@router.post("/consents", response_model=ProfessionalOut)
def set_consent(
    body: ConsentIn,
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    pro = db.scalar(select(User).where(User.pseudonym_id == body.professional))
    if pro is None or pro.role != Role.professional or pro.id == user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Profesional no encontrado")
    c = db.scalar(
        select(Consent).where(
            Consent.user_id == user.id, Consent.professional_id == pro.id
        )
    )
    if c is None:
        c = Consent(user_id=user.id, professional_id=pro.id)
        db.add(c)
    c.granted = body.granted
    c.updated_at = utcnow()
    audit(
        db,
        "consent_grant" if body.granted else "consent_revoke",
        actor_id=user.id,
        target=user.pseudonym_id,
        detail={"professional": pro.pseudonym_id},
    )
    db.commit()
    cargo, unidad = _professional_info(db, pro)
    return ProfessionalOut(
        pseudonym_id=pro.pseudonym_id,
        email=pro.identity.email,
        cargo=cargo,
        unidad=unidad,
        consented=c.granted,
    )


# --- Dashboard del profesional -----------------------------------------------


def _consenting_students(db: Session, pro: User) -> list[User]:
    return list(
        db.scalars(
            select(User)
            .join(Consent, Consent.user_id == User.id)
            .where(Consent.professional_id == pro.id, Consent.granted.is_(True))
            .order_by(User.pseudonym_id)
        )
    )


@router.get("/dashboard/patients")
def list_patients(
    db: Session = Depends(get_db),
    pro: User = Depends(require_professional),
):
    out = []
    for st in _consenting_students(db, pro):
        alerts = open_alerts(db, st.id)
        last = db.scalar(
            select(Checkin.local_date)
            .where(Checkin.user_id == st.id)
            .order_by(Checkin.local_date.desc())
            .limit(1)
        )
        out.append(
            {
                "pseudonym_id": st.pseudonym_id,
                "open_alerts": len(alerts),
                "detectors": sorted({a.detector for a in alerts}),
                "crisis": any(a.detector == "crisis" for a in alerts),
                "last_checkin": last,
            }
        )
    audit(
        db,
        "professional_view_list",
        actor_id=pro.id,
        detail={"students": [o["pseudonym_id"] for o in out]},
    )
    db.commit()
    return out


@router.get("/dashboard/patients/{pseudonym}")
def patient_detail(
    pseudonym: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    pro: User = Depends(require_professional),
):
    st = db.scalar(select(User).where(User.pseudonym_id == pseudonym))
    consent = (
        db.scalar(
            select(Consent).where(
                Consent.user_id == st.id,
                Consent.professional_id == pro.id,
                Consent.granted.is_(True),
            )
        )
        if st
        else None
    )
    if consent is None:
        # 404 y no 403: no se revela si el seudónimo existe.
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Estudiante no encontrado")
    audit(db, "professional_view", actor_id=pro.id, target=st.pseudonym_id)
    data = build_dashboard(db, st.id, settings)
    db.commit()
    data.pop("interventions", None)
    return {"pseudonym_id": st.pseudonym_id, **data}
