"""Health check router."""

from __future__ import annotations

from fastapi import APIRouter

from app.config import get_settings
from app.db import EXPECTED_TABLES, get_ready_tables
from app.schemas.models import HealthResponse

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health_check() -> HealthResponse:
    settings = get_settings()
    ready_tables = get_ready_tables(settings.sqlite_db_path)
    status = "ok" if len(ready_tables) == len(EXPECTED_TABLES) else "degraded"
    return HealthResponse(
        status=status,
        service="skripsi-copilot-api",
        version=settings.app_version,
        storage_mode=settings.storage_mode,
        tables_ready=len(ready_tables),
        expected_tables=len(EXPECTED_TABLES),
        tables=ready_tables,
    )
