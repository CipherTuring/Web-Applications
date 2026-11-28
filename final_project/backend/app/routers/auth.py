from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.deps import current_user
from app.email_domain import InvalidInstitutionalEmail, normalize_institutional_email
from app.mailer import Mailer, get_mailer
from app.models import Identity, OtpCode, User, utcnow
from app.rate_limit import ip_limiter
from app.roles import audit, resolve_role_on_login, user_by_email
from app.schemas import MeOut, OtpRequestIn, OtpRequestOut, OtpVerifyIn
from app.security import (
    SESSION_COOKIE,
    create_session_token,
    generate_otp,
    hash_otp,
    otp_matches,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

GENERIC_INVALID = "Código inválido o vencido. Pide uno nuevo si es necesario."


def _email_or_400(raw: str, settings: Settings) -> str:
    try:
        return normalize_institutional_email(raw, settings.allowed_email_domain)
    except InvalidInstitutionalEmail as exc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, str(exc)) from exc


def _check_ip(request: Request, bucket: str, settings: Settings) -> None:
    ip = request.client.host if request.client else "unknown"
    window = settings.otp_request_window_minutes * 60
    if not ip_limiter.allow(f"{bucket}:{ip}", settings.otp_max_requests_per_ip, window):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Demasiadas solicitudes. Intenta de nuevo en unos minutos.",
        )


def to_me(user: User) -> MeOut:
    return MeOut(
        pseudonym_id=user.pseudonym_id,
        email=user.identity.email,
        role=user.role.value,
        created_at=user.created_at,
    )


@router.post(
    "/otp/request", response_model=OtpRequestOut, status_code=status.HTTP_202_ACCEPTED
)
def request_otp(
    body: OtpRequestIn,
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
    mailer: Mailer = Depends(get_mailer),
):
    _check_ip(request, "otp-request", settings)
    email = _email_or_400(body.email, settings)
    now = utcnow()

    window_start = now - timedelta(minutes=settings.otp_request_window_minutes)
    recent = db.scalar(
        select(func.count())
        .select_from(OtpCode)
        .where(OtpCode.email == email, OtpCode.created_at >= window_start)
    )
    if recent >= settings.otp_max_requests_per_email:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            "Ya pediste varios códigos. Espera unos minutos antes de pedir otro.",
        )

    # Solo vale el último código: los anteriores quedan anulados.
    db.execute(
        update(OtpCode)
        .where(OtpCode.email == email, OtpCode.used_at.is_(None))
        .values(used_at=now)
    )

    code = generate_otp(settings.otp_length)
    db.add(
        OtpCode(
            email=email,
            code_hash=hash_otp(code, email, settings.jwt_secret),
            created_at=now,
            expires_at=now + timedelta(minutes=settings.otp_ttl_minutes),
        )
    )
    db.commit()

    try:
        mailer.send_otp(email, code, settings.otp_ttl_minutes)
    except Exception as exc:  # noqa: BLE001 - cualquier fallo SMTP
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "No pudimos enviar el correo. Intenta más tarde.",
        ) from exc

    return OtpRequestOut(
        message=(
            "Te enviamos un código a tu correo institucional. "
            "Si no lo ves, revisa la carpeta 'Correo no deseado'."
        ),
        ttl_minutes=settings.otp_ttl_minutes,
    )


@router.post("/otp/verify", response_model=MeOut)
def verify_otp(
    body: OtpVerifyIn,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
):
    _check_ip(request, "otp-verify", settings)
    email = _email_or_400(body.email, settings)
    now = utcnow()

    otp = db.scalar(
        select(OtpCode)
        .where(
            OtpCode.email == email,
            OtpCode.used_at.is_(None),
            OtpCode.expires_at > now,
        )
        .order_by(OtpCode.created_at.desc(), OtpCode.id.desc())
        .limit(1)
    )
    if otp is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, GENERIC_INVALID)

    if not otp_matches(body.code.strip(), email, otp.code_hash, settings.jwt_secret):
        otp.attempts += 1
        if otp.attempts >= settings.otp_max_attempts:
            otp.used_at = now  # se quema el código
        db.commit()
        raise HTTPException(status.HTTP_400_BAD_REQUEST, GENERIC_INVALID)

    otp.used_at = now

    user = user_by_email(db, email)
    if user is None:
        user = User()
        db.add(user)
        db.flush()
        db.add(Identity(user_id=user.id, email=email, email_verified_at=now))
        db.flush()
        db.refresh(user)
        audit(db, "user_created", target=user.pseudonym_id)

    resolve_role_on_login(db, user, email, settings)
    user.identity.last_login = now
    audit(db, "login", actor_id=user.id, target=user.pseudonym_id)
    db.commit()

    if user.status != "active":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Cuenta desactivada")

    response.set_cookie(
        SESSION_COOKIE,
        create_session_token(user.id, settings),
        max_age=settings.session_hours * 3600,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )
    return to_me(user)


@router.get("/me", response_model=MeOut)
def me(user: User = Depends(current_user)):
    return to_me(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response):
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
