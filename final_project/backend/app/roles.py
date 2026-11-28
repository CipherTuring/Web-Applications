"""Reglas de asignación de roles. El rol nunca lo elige el usuario."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.models import (
    AuditLog,
    Identity,
    ProfessionalAllowlist,
    Role,
    RoleSource,
    User,
)


def audit(
    db: Session,
    action: str,
    *,
    actor_id: int | None = None,
    target: str | None = None,
    detail: dict | None = None,
) -> None:
    db.add(AuditLog(actor_id=actor_id, action=action, target=target, detail=detail))


def set_role(
    db: Session,
    user: User,
    role: Role,
    source: RoleSource,
    *,
    actor_id: int | None,
    reason: str,
) -> None:
    if user.role == role and user.role_source == source:
        return
    old = user.role.value
    user.role = role
    user.role_source = source
    audit(
        db,
        "role_change",
        actor_id=actor_id,
        target=user.pseudonym_id,
        detail={"from": old, "to": role.value, "source": source.value, "why": reason},
    )


def is_allowlisted(db: Session, email: str) -> bool:
    entry = db.get(ProfessionalAllowlist, email)
    return bool(entry and entry.active)


def resolve_role_on_login(
    db: Session, user: User, email: str, settings: Settings
) -> None:
    """Recalcula el rol en cada login según ADMIN_EMAILS y la lista blanca."""
    if email in settings.admin_email_set:
        set_role(
            db,
            user,
            Role.admin,
            RoleSource.admin_env,
            actor_id=None,
            reason="ADMIN_EMAILS",
        )
        return

    # Ya no está en ADMIN_EMAILS -> pierde el rol admin.
    if user.role == Role.admin and user.role_source == RoleSource.admin_env:
        set_role(
            db,
            user,
            Role.student,
            RoleSource.default,
            actor_id=None,
            reason="removed from ADMIN_EMAILS",
        )

    allowed = is_allowlisted(db, email)
    if allowed and user.role == Role.student:
        set_role(
            db,
            user,
            Role.professional,
            RoleSource.allowlist,
            actor_id=None,
            reason="allowlist",
        )
    elif (
        not allowed
        and user.role == Role.professional
        and user.role_source == RoleSource.allowlist
    ):
        set_role(
            db,
            user,
            Role.student,
            RoleSource.default,
            actor_id=None,
            reason="allowlist entry inactive",
        )


def user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).join(Identity).where(Identity.email == email))
