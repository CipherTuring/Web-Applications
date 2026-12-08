# Bienestar YT

PWA de monitoreo de bienestar para estudiantes de Yachay Tech, con detección de desviaciones respecto a la línea base personal. La planificación completa está en [PLANIFICACION.md](PLANIFICACION.md).

> No diagnostica ni reemplaza la atención profesional.

## Estado

| Etapa | Contenido | Estado |
|---|---|---|
| 1 | Login por código al correo `@yachaytech.edu.ec`, roles, lista blanca de profesionales, panel admin, auditoría | ✅ |
| 2 | Intake PHQ-9/GAD-7, check-ins, dashboard del estudiante | ✅ |
| 3 | Motor de anomalías (nivel, cambio, tendencia, crisis), alertas, intervenciones, recursos de crisis | ✅ |
| 4 | Juego cognitivo (tiempo de reacción) | ✅ |
| 5 | Solicitud de rol profesional (SENESCYT), consentimiento, dashboard profesional, PWA | ✅ |
| — | Benchmark sintético del motor y reporte IEEE Access | ✅ |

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

### Datos de demostración

```bash
docker compose exec api python -m app.seed_demo --reset
```

Crea un estudiante por escenario del benchmark (`demo.escenarioa@…` a `demo.escenarioe@…`, con 2 meses de historial que termina hoy) y una profesional (`demo.psicologa@…`) a la que todos dieron consentimiento. Entra con esos correos: el código llega a Mailpit.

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
python -m app.seed_demo          # datos de demostración (solo desarrollo)
python -m benchmark.run_benchmark  # benchmark del motor -> benchmark/results.md
```

## Páginas

| Página | Para | Contenido |
|---|---|---|
| `/` | todos | Login con código al correo |
| `/app.html` | todos | Dashboard: tendencias, línea base, alertas, recomendaciones |
| `/intake.html` | estudiante | PHQ-9 + GAD-7 (inicial, cierre de calibración, semanal) |
| `/checkin.html` | estudiante | Check-in diario de 2 minutos |
| `/game.html` | estudiante | Juego de tiempo de reacción (Canvas) |
| `/cards.html` | todos | Respiración guiada y tarjetas de psicoeducación |
| `/crisis.html` | todos (sin sesión) | Recursos de crisis |
| `/profile.html` | todos | Consentimiento a profesionales y solicitud de rol |
| `/professional.html` | profesional | Estudiantes que consintieron, por seudónimo |
| `/admin.html` | admin | Solicitudes, lista blanca, usuarios, auditoría |

## Motor de anomalías

Código en [backend/app/engine/](backend/app/engine/) (funciones puras, sin BD) y parámetros en `ENGINE_*` (ver `.env.example`).

- **Nivel (absoluto):** activo desde el día 1. PHQ-9 ≥ 10 o GAD-7 ≥ 10 en el último tamizaje, ánimo ≤ 2 o estrés/ansiedad ≥ 9 dos días seguidos, sueño < 5 h tres días seguidos.
- **Cambio (personal):** z robusto `0.6745·(x − mediana)/MAD` solo en la dirección adversa, score = media ponderada, alerta si supera 1.0 dos días seguidos. Compara contra la base móvil (28 días) y la base congelada, y usa la peor desviación.
- **Calidad de la línea base** al cerrar la calibración (14 días, ≥ 10 check-ins): `confiable`, `comprometida` (referencia híbrida `0.3·personal + 0.7·normativa`) o `insuficiente` (se extiende la calibración).
- **Actualización asimétrica:** los días anómalos o sobre un umbral de nivel no entran en la base.
- **Tendencia:** pendiente de Theil-Sen en 28 días; alerta si el cambio adverso supera 2 MADs normativos.
- **Crisis:** ítem 9 del PHQ-9 > 0 → recursos de crisis de inmediato y aviso (solo con seudónimo) a los profesionales con consentimiento.
- **Recalibración:** una base comprometida pasa a confiable tras 3 semanas bajo los umbrales.

Los valores normativos son provisionales (tabla `normative_reference`, marcada como *placeholder*).

## Reporte

El reporte en formato IEEE Access está en [report/final-project-report.tex](report/final-project-report.tex). Se compila en Overleaf (instrucciones en la cabecera del archivo) y la lista de capturas está en [report/GUIA-CAPTURAS.md](report/GUIA-CAPTURAS.md).

## Roles

- **student**: es el rol por defecto. Nadie elige su rol.
- **professional**: se asigna si el correo está en la lista blanca (que gestiona el admin) o si el admin aprueba una solicitud con número de registro SENESCYT. Si el admin quita a alguien de la lista o revoca el rol, el cambio aplica en la siguiente petición. Un profesional solo ve a los estudiantes que le dieron consentimiento, por seudónimo, y cada acceso queda en la auditoría.
- **admin**: se asigna solo a los correos de la variable `ADMIN_EMAILS`. No se crean admins desde la UI.

## Estructura

```
final_project/
├── backend/
│   ├── app/
│   │   ├── main.py          # app FastAPI, CSRF, archivos estáticos
│   │   ├── config.py        # variables de entorno (incluye ENGINE_*)
│   │   ├── email_domain.py  # validación exacta del dominio
│   │   ├── models.py        # identidad, bienestar, motor, consentimiento
│   │   ├── roles.py         # reglas de asignación de roles
│   │   ├── security.py      # OTP (hash HMAC) y JWT de sesión
│   │   ├── dashboard.py     # datos del dashboard (estudiante y profesional)
│   │   ├── engine/          # motor de anomalías (puro) + service.py (BD)
│   │   ├── content/         # tarjetas de psicoeducación y recursos de crisis
│   │   ├── seed_demo.py     # datos de demostración
│   │   └── routers/         # auth, admin, wellbeing, support, professional
│   ├── benchmark/           # benchmark sintético (§8 de la planificación)
│   └── tests/
├── frontend/                # HTML/CSS/JS sin build + PWA (manifest, sw.js)
├── report/                  # reporte IEEE Access (LaTeX)
├── docker-compose.yml       # api + postgres + mailpit
└── PLANIFICACION.md
```
