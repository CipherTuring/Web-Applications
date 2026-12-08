from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import require_roles
from app.email_domain import InvalidInstitutionalEmail, normalize_institutional_email
from app.models import (
    AuditLog,
    Identity,
    ProfessionalAllowlist,
    ProfessionalRequest,
    Role,
    RoleSource,
    User,
    utcnow,
)
from app.roles import audit, set_role, user_by_email
from app.routers.professional import request_out
from app.schemas import (
    AdminUserOut,
    AllowlistIn,
    AllowlistOut,
    AuditOut,
    ProfessionalRequestOut,
    RejectIn,
)

router = APIRouter(prefix="/api/admin", tags=["admin"])
require_admin = require_roles(Role.admin)


def _email_or_400(raw: str, settings: Settings) -> str:
    try:
        return normalize_institutional_email(raw, settings.allowed_email_domain)
    except InvalidInstitutionalEmail as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


def _allow_out(e: ProfessionalAllowlist) -> AllowlistOut:
    return AllowlistOut(
        email=e.email,
        cargo=e.cargo,
        unidad=e.unidad,
        active=e.active,
        added_at=e.added_at,
    )


@router.get("/allowlist", response_model=list[AllowlistOut])
def list_allowlist(db: Session = Depends(get_db), _: User = Depends(require_admin)):
    rows = db.scalars(
        select(ProfessionalAllowlist).order_by(ProfessionalAllowlist.added_at.desc())
    )
    return [_allow_out(e) for e in rows]


@router.post(
    "/allowlist", response_model=AllowlistOut, status_code=status.HTTP_201_CREATED
)
def add_to_allowlist(
    body: AllowlistIn,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    admin: User = Depends(require_admin),
):
    email = _email_or_400(body.email, settings)
    entry = db.get(ProfessionalAllowlist, email)
    if entry is None:
        entry = ProfessionalAllowlist(email=email, added_by=admin.id)
        db.add(entry)
    entry.cargo = body.cargo
    entry.unidad = body.unidad
    entry.active = True
    audit(
        db,
        "allowlist_add",
        actor_id=admin.id,
        target=email,
        detail={"cargo": body.cargo, "unidad": body.unidad},
    )

    # Si la persona ya tiene cuenta de estudiante, se promueve de inmediato.
    user = user_by_email(db, email)
    if user and user.role == Role.student:
        set_role(
            db,
            user,
            Role.professional,
            RoleSource.allowlist,
            actor_id=admin.id,
            reason="allowlist",
        )
    db.commit()
    db.refresh(entry)
    return _allow_out(entry)


@router.delete("/allowlist/{email}", status_code=status.HTTP_204_NO_CONTENT)
def remove_from_allowlist(
    email: str,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    admin: User = Depends(require_admin),
):
    email = _email_or_400(email, settings)
    entry = db.get(ProfessionalAllowlist, email)
    if entry is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No está en la lista")
    entry.active = False
    audit(db, "allowlist_remove", actor_id=admin.id, target=email)

    user = user_by_email(db, email)
    if (
        user
        and user.role == Role.professional
        and user.role_source == RoleSource.allowlist
    ):
        set_role(
            db,
            user,
            Role.student,
            RoleSource.default,
            actor_id=admin.id,
            reason="allowlist entry removed",
        )
    db.commit()


@router.get("/users", response_model=list[AdminUserOut])
def list_users(
    role: Role | None = None,
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    q = select(User, Identity).join(Identity).order_by(User.created_at.desc())
    if role:
        q = q.where(User.role == role)
    return [
        AdminUserOut(
            id=u.id,
            pseudonym_id=u.pseudonym_id,
            email=i.email,
            role=u.role.value,
            role_source=u.role_source.value,
            status=u.status,
            last_login=i.last_login,
        )
        for u, i in db.execute(q)
    ]


@router.post("/users/{user_id}/revoke-professional", status_code=status.HTTP_200_OK)
def revoke_professional(
    user_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Usuario no encontrado")
    if user.role != Role.professional:
        raise HTTPException(status.HTTP_409_CONFLICT, "El usuario no es profesional")

    set_role(
        db,
        user,
        Role.student,
        RoleSource.default,
        actor_id=admin.id,
        reason="revoked by admin",
    )
    # Sin esto, el siguiente login lo volvería a promover por la lista blanca.
    entry = db.get(ProfessionalAllowlist, user.identity.email)
    if entry and entry.active:
        entry.active = False
        audit(
            db,
            "allowlist_remove",
            actor_id=admin.id,
            target=entry.email,
            detail={"why": "revoke-professional"},
        )
    db.commit()
    return {"pseudonym_id": user.pseudonym_id, "role": user.role.value}


@router.get("/audit", response_model=list[AuditOut])
def list_audit(
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(limit))
    return [
        AuditOut(
            id=a.id,
            actor_id=a.actor_id,
            action=a.action,
            target=a.target,
            ts=a.ts,
            detail=a.detail,
        )
        for a in rows
    ]


# --- Solicitudes de rol profesional (SENESCYT) -------------------------------


def _pending_or_404(db: Session, request_id: int) -> ProfessionalRequest:
    r = db.get(ProfessionalRequest, request_id)
    if r is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Solicitud no encontrada")
    if r.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "La solicitud ya fue revisada")
    return r


@router.get("/professional-requests", response_model=list[ProfessionalRequestOut])
def list_requests(
    status_filter: str | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    _: User = Depends(require_admin),
):
    q = select(ProfessionalRequest).order_by(ProfessionalRequest.created_at.desc())
    if status_filter:
        q = q.where(ProfessionalRequest.status == status_filter)
    return [request_out(r, admin_view=True, db=db) for r in db.scalars(q)]


@router.post(
    "/professional-requests/{request_id}/approve",
    response_model=ProfessionalRequestOut,
)
def approve_request(
    request_id: int,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    r = _pending_or_404(db, request_id)
    user = db.get(User, r.user_id)
    if user is None or user.role != Role.student:
        raise HTTPException(status.HTTP_409_CONFLICT, "El usuario ya no es estudiante")
    r.status = "approved"
    r.reviewed_by = admin.id
    r.reviewed_at = utcnow()
    set_role(
        db,
        user,
        Role.professional,
        RoleSource.request,
        actor_id=admin.id,
        reason=f"request {r.id} approved (SENESCYT {r.senescyt_registro})",
    )
    audit(
        db,
        "professional_request_approve",
        actor_id=admin.id,
        target=user.pseudonym_id,
        detail={"request_id": r.id},
    )
    db.commit()
    return request_out(r, admin_view=True, db=db)


@router.post(
    "/professional-requests/{request_id}/reject",
    response_model=ProfessionalRequestOut,
)
def reject_request(
    request_id: int,
    body: RejectIn,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
):
    r = _pending_or_404(db, request_id)
    r.status = "rejected"
    r.reviewed_by = admin.id
    r.reviewed_at = utcnow()
    r.motivo = body.motivo
    user = db.get(User, r.user_id)
    audit(
        db,
        "professional_request_reject",
        actor_id=admin.id,
        target=user.pseudonym_id if user else None,
        detail={"request_id": r.id, "motivo": body.motivo},
    )
    db.commit()
    return request_out(r, admin_view=True, db=db)
