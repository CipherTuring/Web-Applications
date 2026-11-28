"""Validación estricta del dominio institucional.

Se separa el correo en ``local@dominio`` y se exige que el dominio sea
*exactamente* el permitido. Un ``endswith`` sobre el texto completo aceptaría
``a@evilyachaytech.edu.ec``, y uno sobre el dominio aceptaría subdominios.
"""

import re

# Parte local conservadora: letras, dígitos y . _ % + - (sin puntos al inicio,
# al final ni consecutivos).
_LOCAL_RE = re.compile(r"^[a-z0-9_%+\-]+(\.[a-z0-9_%+\-]+)*$")


class InvalidInstitutionalEmail(ValueError):
    pass


def normalize_institutional_email(raw: str, allowed_domain: str) -> str:
    """Devuelve el correo normalizado o lanza InvalidInstitutionalEmail."""
    if not isinstance(raw, str):
        raise InvalidInstitutionalEmail("Correo inválido")

    email = raw.strip().lower()
    if len(email) > 254 or email.count("@") != 1:
        raise InvalidInstitutionalEmail("Correo inválido")

    local, domain = email.split("@")
    if not local or len(local) > 64 or not _LOCAL_RE.match(local):
        raise InvalidInstitutionalEmail("Correo inválido")

    if domain != allowed_domain.strip().lower():
        raise InvalidInstitutionalEmail(f"Solo se permiten correos @{allowed_domain}")

    return email
