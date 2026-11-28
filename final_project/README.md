# Bienestar YT

PWA de monitoreo de bienestar para estudiantes de Yachay Tech, con detección de desviaciones respecto a la línea base personal. La planificación completa está en [PLANIFICACION.md](PLANIFICACION.md).

> No diagnostica ni reemplaza la atención profesional.

## Estado

| Etapa | Contenido | Estado |
|---|---|---|
| 1 | Login por código al correo `@yachaytech.edu.ec`, roles, lista blanca de profesionales, panel admin, auditoría | ✅ |
| 2 | Intake PHQ-9/GAD-7, check-ins, dashboard del estudiante | ⏳ |
| 3 | Motor de anomalías, alertas, intervenciones, recursos de crisis | ⏳ |
| 4 | Juego cognitivo | ⏳ |
| 5 | Solicitud de rol profesional (SENESCYT), consentimiento, dashboard profesional | ⏳ |

## Ejecutar con Docker (recomendado)

```bash
cp .env.example .env        # y pon tu correo en ADMIN_EMAILS
docker compose up --build
```

| Servicio | URL |
|---|---|
| App | http://localhost:8000 |
| Bandeja de correo de desarrollo (Mailpit) | http://localhost:8025 |
| Documentación de la API | http://localhost:8000/docs |

Para entrar, escribe tu correo `@yachaytech.edu.ec`. El código llega a Mailpit, no a tu buzón real. Si tu correo está en `ADMIN_EMAILS`, entras como admin y ves el enlace **Administración**.

Para que los códigos lleguen a buzones reales en la demo, configura en `.env` un SMTP propio, por ejemplo Gmail con contraseña de aplicación. Las instrucciones están en `.env.example`.

## Desarrollo local sin Docker

```bash
cd backend
python -m venv .venv
.venv/Scripts/activate          # Windows; en Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pytest -v                        # pruebas
ruff check . && ruff format --check .
uvicorn app.main:app --reload    # usa SQLite (dev.db) y SMTP en localhost:1025
```

## Roles

- **student**: es el rol por defecto. Nadie elige su rol.
- **professional**: se asigna solo si el correo está en la lista blanca, que gestiona el admin. Si el admin quita a alguien de la lista o revoca el rol, el cambio aplica en la siguiente petición.
- **admin**: se asigna solo a los correos de la variable `ADMIN_EMAILS`. No se crean admins desde la UI.

## Estructura

```
final_project/
├── backend/
│   ├── app/
│   │   ├── main.py          # app FastAPI, CSRF, archivos estáticos
│   │   ├── config.py        # variables de entorno
│   │   ├── email_domain.py  # validación exacta del dominio
│   │   ├── models.py        # users, identities, otp_codes, allowlist, audit_log
│   │   ├── roles.py         # reglas de asignación de roles
│   │   ├── security.py      # OTP (hash HMAC) y JWT de sesión
│   │   └── routers/         # auth.py, admin.py
│   └── tests/
├── frontend/                # HTML/CSS/JS sin build
├── docker-compose.yml       # api + postgres + mailpit
└── PLANIFICACION.md
```
