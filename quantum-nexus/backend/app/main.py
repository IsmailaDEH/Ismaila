"""Point d'entrée FastAPI de QUANTUM NEXUS."""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import assistant, code, projects, reports, research, simulations
from app.assistant.providers import provider_status
from app.core.config import settings
from app.core.db import init_db
from app.reports.render import capabilities
from app.sandbox.executor import network_isolation_available
from app.sim import REGISTRY
from app.sim.base import ENGINE_VERSION

VERSION = "0.1.0"


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    init_db()
    yield


app = FastAPI(title="QUANTUM NEXUS API", version=VERSION, lifespan=lifespan,
              description="Laboratoire scientifique numérique : simulations validées, IDE isolé, recherche, rapports.")

# Le frontend de développement (Vite :5173) appelle l'API locale. Aucune origine distante autorisée.
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"], expose_headers=["X-Report-Warnings", "Content-Disposition"])


# Les résultats (animations, champs) peuvent dépasser 1 Mo de JSON : compression ×3–5
app.add_middleware(GZipMiddleware, minimum_size=2048, compresslevel=5)


@app.middleware("http")
async def security_headers(request: Request, call_next):  # noqa: ANN001, ANN201
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
    return response


for r in (simulations.router, projects.router, code.router, assistant.router, research.router, reports.router):
    app.include_router(r, prefix="/api")


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {"status": "ok", "version": VERSION, "engine_version": ENGINE_VERSION, "simulations": len(REGISTRY),
            "capabilities": {"reports": capabilities(), "sandbox_network_isolated": network_isolation_available(),
                             "assistant": provider_status()["provider"], "research_offline": settings.research_offline}}


@app.exception_handler(ValueError)
async def value_error(_: Request, exc: ValueError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


# --- frontend compilé (mode « application ») ------------------------------------------
dist = settings.frontend_dist
if dist.is_dir() and (dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path.startswith("api/") or path == "api":
            raise HTTPException(404, "route d'API inconnue")
        f = (dist / path).resolve()
        if path and f.is_file() and dist.resolve() in f.parents:
            return FileResponse(f)
        return FileResponse(dist / "index.html")
