"""FastAPI entrypoint for Skripsi Copilot backend."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import init_db
from app.routers.brand import router as brand_router
from app.routers.credits import router as credits_router
from app.routers.formatter import router as formatter_router
from app.routers.health import health_check, router as health_router
from app.routers.journals import router as journals_router
from app.routers.studio import router as studio_router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    if settings.storage_mode == "sqlite_local":
        init_db(settings.sqlite_db_path, campus_profiles_path=settings.campus_profiles_path)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="TuntasSkripsi API (Skripsi Copilot)",
        version=settings.app_version,
        description="Backend fondasi Platform Skripsi AI (Anti-Joki, Auto-Format, Jurnal DOI, Credit Guard).",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "Content-Disposition",
            "X-Campus-Code",
            "X-Campus-Name",
            "X-Credits-Debited",
            "X-Credits-Remaining",
            "X-Chapters-Detected",
        ],
    )
    app.include_router(health_router)
    app.add_api_route("/health", health_check, methods=["GET"], tags=["health"])
    app.include_router(brand_router)
    app.include_router(credits_router)
    app.include_router(formatter_router)
    app.include_router(journals_router)
    app.include_router(studio_router)
    return app


app = create_app()
