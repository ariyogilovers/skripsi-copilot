"""Brand configuration router reading config/brand.config.json."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.config import get_settings, load_brand_config
from app.schemas.models import BrandConfig

router = APIRouter(prefix="/api/config", tags=["config"])


@router.get("/brand", response_model=BrandConfig)
def get_brand_config() -> BrandConfig:
    settings = get_settings()
    try:
        return load_brand_config(settings.brand_config_path)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
