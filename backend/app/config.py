"""Application settings and single-source-of-truth brand config loader."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import List

from app.schemas.models import BrandConfig, CampusProfilesConfig

BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent


@dataclass(frozen=True)
class Settings:
    app_env: str
    app_version: str
    storage_mode: str
    sqlite_db_path: Path
    brand_config_path: Path
    campus_profiles_path: Path
    cors_origins: List[str]


def _resolve_path(raw_value: str, base_dir: Path) -> Path:
    candidate = Path(raw_value)
    if candidate.is_absolute():
        return candidate
    return (base_dir / candidate).resolve()


def get_settings() -> Settings:
    app_env = os.getenv("APP_ENV", "development").strip() or "development"
    app_version = os.getenv("APP_VERSION", "0.1.0").strip() or "0.1.0"
    storage_mode = os.getenv("STORAGE_MODE", "sqlite_local").strip() or "sqlite_local"

    raw_db_path = os.getenv("SQLITE_DB_PATH", "data/skripsi_copilot.db")
    sqlite_db_path = _resolve_path(raw_db_path, BACKEND_ROOT)

    raw_brand_path = os.getenv("BRAND_CONFIG_PATH", str(REPO_ROOT / "config" / "brand.config.json"))
    brand_config_path = _resolve_path(raw_brand_path, BACKEND_ROOT)

    raw_campus_path = os.getenv(
        "CAMPUS_PROFILES_PATH",
        str(REPO_ROOT / "config" / "campus_profiles.json"),
    )
    campus_profiles_path = _resolve_path(raw_campus_path, BACKEND_ROOT)

    raw_origins = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
    cors_origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]

    return Settings(
        app_env=app_env,
        app_version=app_version,
        storage_mode=storage_mode,
        sqlite_db_path=sqlite_db_path,
        brand_config_path=brand_config_path,
        campus_profiles_path=campus_profiles_path,
        cors_origins=cors_origins,
    )


def load_brand_config(config_path: Path | None = None) -> BrandConfig:
    path = config_path or get_settings().brand_config_path
    if not path.exists():
        raise FileNotFoundError(f"Brand config file not found: {path}")
    raw_data = json.loads(path.read_text(encoding="utf-8"))
    return BrandConfig.model_validate(raw_data)


def load_campus_profiles(config_path: Path | None = None) -> CampusProfilesConfig:
    path = config_path or get_settings().campus_profiles_path
    if not path.exists():
        raise FileNotFoundError(f"Campus profiles config file not found: {path}")
    raw_data = json.loads(path.read_text(encoding="utf-8"))
    return CampusProfilesConfig.model_validate(raw_data)
