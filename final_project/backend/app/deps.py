from collections.abc import Callable

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db import get_db
from app.models import Role, User
from app.security import SESSION_COOKIE, decode_session_token


def current_user(
    request: Request,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> User:
    token = request.cookies.get(SESSION_COOKIE)
    user_id = decode_session_token(token, settings) if token else None
    # El rol se lee de la BD en cada petición: una revocación aplica de inmediato.
    user = db.get(User, user_id) if user_id else None
    if not user or user.status != "active":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "No autenticado")
    return user


def require_roles(*roles: Role) -> Callable[..., User]:
    def checker(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Permiso insuficiente")
        return user

    return checker
