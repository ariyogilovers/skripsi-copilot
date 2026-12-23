"""Tests for local SQLite schema parity and Supabase SQL migrations (10 tables)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from app.config import REPO_ROOT
from app.db import EXPECTED_TABLES, create_user_with_wallet, get_connection, get_ready_tables


def test_local_sqlite_initializes_all_ten_expected_tables(temp_db_path: Path) -> None:
    ready_tables = get_ready_tables(temp_db_path)
    assert len(ready_tables) == 10
    assert set(ready_tables) == {
        "users",
        "credit_wallets",
        "credit_ledger",
        "projects",
        "project_chapters",
        "project_references",
        "documents",
        "orders",
        "referrals",
        "campus_profiles",
    }


def test_supabase_migrations_sql_define_all_ten_tables() -> None:
    mig_001 = REPO_ROOT / "supabase" / "migrations" / "001_initial_schema.sql"
    mig_003 = REPO_ROOT / "supabase" / "migrations" / "003_project_chapters.sql"
    assert mig_001.exists()
    assert mig_003.exists()

    combined_sql = mig_001.read_text(encoding="utf-8") + "\n" + mig_003.read_text(encoding="utf-8")
    for table_name in EXPECTED_TABLES:
        assert f"CREATE TABLE IF NOT EXISTS public.{table_name}" in combined_sql


def test_sqlite_constraints_block_self_referral_and_negative_balance(temp_db_path: Path) -> None:
    user_id, wallet_id = create_user_with_wallet(
        db_path=temp_db_path,
        email="mahasiswa@kampus.ac.id",
        initial_credits=20,
        daily_cap=10,
    )

    with get_connection(temp_db_path) as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                "UPDATE credit_wallets SET balance = -5 WHERE id = ?",
                (wallet_id,),
            )

        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO referrals (
                    id, referrer_user_id, referred_user_id, commission_rate,
                    commission_amount_idr, status, created_at
                )
                VALUES ('ref-self', ?, ?, 0.20, 15800, 'pending', '2026-12-23T00:00:00Z')
                """,
                (user_id, user_id),
            )
