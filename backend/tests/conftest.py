"""Shared pytest fixtures using isolated temporary SQLite databases."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import load_brand_config
from app.db import init_db
from app.main import create_app


@pytest.fixture()
def temp_db_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db_file = tmp_path / "test_skripsi_copilot.db"
    monkeypatch.setenv("SQLITE_DB_PATH", str(db_file))
    monkeypatch.setenv("STORAGE_MODE", "sqlite_local")
    init_db(db_file)
    return db_file


@pytest.fixture()
def api_client(temp_db_path: Path) -> TestClient:
    app = create_app()
    with TestClient(app) as client:
        yield client


@pytest.fixture()
def brand_config():
    return load_brand_config()
