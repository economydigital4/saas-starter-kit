"""Application entrypoint and FastAPI wiring.

Creates the FastAPI app, mounts the API routers, configures CORS for the SPA,
and ensures the schema exists on startup so a fresh SQLite file "just works".
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app import __version__
from app.api import auth, export_cases, organizations, projects
from app.core.config import get_settings
from app.core.database import create_all

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Application startup/shutdown hook.

    On startup we ensure the schema exists so a fresh SQLite file "just works".
    The operation is idempotent; for a real Postgres deployment you would run
    migrations (e.g. Alembic) instead of creating tables at boot.
    """

    create_all()
    yield


app = FastAPI(
    title=settings.app_name,
    version=__version__,
    summary="Multi-tenant SaaS starter kit: auth, organizations, roles, and projects.",
    description=(
        "A production-style, multi-tenant backend. Users authenticate with "
        "JWTs, belong to one or more organizations (tenants), hold a role in "
        "each, and operate on tenant-isolated resources. See the routers for "
        "the full contract."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", tags=["system"], summary="Liveness probe")
def health() -> JSONResponse:
    return JSONResponse(
        {
            "status": "ok",
            "service": settings.app_name,
            "version": __version__,
            "environment": settings.environment,
        }
    )


app.include_router(auth.router)
app.include_router(organizations.router)
app.include_router(projects.router)
app.include_router(export_cases.router)
