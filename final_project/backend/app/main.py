import mimetypes
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  (registra las tablas en Base.metadata)
from app.config import get_settings
from app.db import Base, SessionLocal, engine
from app.engine.service import seed_normative
from app.routers import admin, auth, professional, support, wellbeing

# En Windows el registro puede mapear .js a text/plain y romper los módulos ES.
mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("application/manifest+json", ".webmanifest")

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
CSRF_HEADER = "x-requested-with"

# En Docker el frontend se copia a /app/frontend; en local está en ../frontend.
_here = Path(__file__).resolve().parent
FRONTEND_DIR = next(
    (
        p
        for p in (_here.parent / "frontend", _here.parent.parent / "frontend")
        if p.is_dir()
    ),
    None,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    if settings.is_production and (
        settings.jwt_secret == "cambia-esto-en-produccion"
        or len(settings.jwt_secret) < 32
    ):
        raise RuntimeError("Define un JWT_SECRET de al menos 32 caracteres")
    # Creación directa de tablas (solo se agregan tablas nuevas, nunca se
    # alteran las existentes, así que un volumen de Postgres previo sigue sirviendo).
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed_normative(db)
    yield


app = FastAPI(title="Bienestar YT", version="1.0.0", lifespan=lifespan)


@app.middleware("http")
async def csrf_guard(request: Request, call_next):
    """Defensa CSRF extra (además de SameSite=Lax): las peticiones que cambian
    estado en /api deben traer una cabecera propia, que un formulario de otro
    sitio no puede añadir sin pasar por CORS."""
    if (
        request.method in UNSAFE_METHODS
        and request.url.path.startswith("/api/")
        and request.headers.get(CSRF_HEADER) != "fetch"
    ):
        return JSONResponse({"detail": "Falta la cabecera X-Requested-With"}, 403)
    return await call_next(request)


@app.get("/api/health")
def health():
    return {"status": "ok"}


app.include_router(auth.router)
app.include_router(admin.router)
app.include_router(wellbeing.router)
app.include_router(support.router)
app.include_router(professional.router)

if FRONTEND_DIR:
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
