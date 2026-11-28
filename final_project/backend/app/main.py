from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app import models  # noqa: F401  (registra las tablas en Base.metadata)
from app.config import get_settings
from app.db import Base, engine
from app.routers import admin, auth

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
    # Etapa 1: creación directa de tablas. Se migrará a Alembic más adelante.
    Base.metadata.create_all(engine)
    yield


app = FastAPI(title="Bienestar YT", version="0.1.0", lifespan=lifespan)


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

if FRONTEND_DIR:
    app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")
