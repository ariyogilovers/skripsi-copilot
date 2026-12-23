"""Local SQLite database setup aligned 1:1 with supabase/migrations/001..003."""

from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Tuple

DEMO_USER_ID = "demo-student-local"
DEMO_USER_EMAIL = "demo@tuntasskripsi.local"

EXPECTED_TABLES: Tuple[str, ...] = (
    "campus_profiles",
    "users",
    "credit_wallets",
    "credit_ledger",
    "projects",
    "project_chapters",
    "project_references",
    "documents",
    "orders",
    "referrals",
)
REQUIRED_TABLES: Tuple[str, ...] = EXPECTED_TABLES

SQLITE_SCHEMA_STATEMENTS: Tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS campus_profiles (
        id TEXT PRIMARY KEY,
        slug TEXT NOT NULL UNIQUE,
        campus_name TEXT NOT NULL,
        degree_level TEXT NOT NULL DEFAULT 'S1' CHECK (degree_level IN ('D3', 'D4', 'S1', 'S2', 'S3', 'KTI')),
        config_json TEXT NOT NULL DEFAULT '{}',
        is_verified INTEGER NOT NULL DEFAULT 0 CHECK (is_verified IN (0, 1)),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY,
        email TEXT NOT NULL UNIQUE,
        full_name TEXT NOT NULL DEFAULT '',
        campus_slug TEXT NULL,
        role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'affiliate', 'admin')),
        plan_code TEXT NOT NULL DEFAULT 'free' CHECK (plan_code IN ('free', 'kepepet_14d', 'pro_monthly', 'pro_quarterly')),
        plan_expires_at TEXT NULL,
        referral_code TEXT NOT NULL UNIQUE,
        referred_by_user_id TEXT NULL REFERENCES users(id) ON DELETE SET NULL,
        is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        CHECK (referred_by_user_id IS NULL OR referred_by_user_id <> id)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS credit_wallets (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
        balance INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0),
        period_quota INTEGER NOT NULL DEFAULT 20 CHECK (period_quota >= 0),
        daily_used INTEGER NOT NULL DEFAULT 0 CHECK (daily_used >= 0),
        daily_cap INTEGER NOT NULL DEFAULT 10 CHECK (daily_cap >= 0),
        last_daily_reset_at TEXT NOT NULL,
        total_spent INTEGER NOT NULL DEFAULT 0 CHECK (total_spent >= 0),
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS credit_ledger (
        id TEXT PRIMARY KEY,
        wallet_id TEXT NOT NULL REFERENCES credit_wallets(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        entry_type TEXT NOT NULL CHECK (entry_type IN ('grant', 'debit', 'refund', 'expire', 'adjustment')),
        feature_code TEXT NULL,
        amount INTEGER NOT NULL CHECK (amount > 0),
        balance_after INTEGER NOT NULL CHECK (balance_after >= 0),
        estimated_api_cost_idr INTEGER NOT NULL DEFAULT 0 CHECK (estimated_api_cost_idr >= 0),
        reference_id TEXT NULL,
        description TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS projects (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        title TEXT NOT NULL,
        topic TEXT NOT NULL DEFAULT '',
        major TEXT NOT NULL DEFAULT '',
        research_object TEXT NOT NULL DEFAULT '',
        degree_level TEXT NOT NULL DEFAULT 'S1' CHECK (degree_level IN ('D3', 'D4', 'S1', 'S2', 'S3', 'KTI')),
        campus_code TEXT NOT NULL DEFAULT 'ui',
        campus_profile_id TEXT NULL REFERENCES campus_profiles(id) ON DELETE SET NULL,
        citation_style TEXT NOT NULL DEFAULT 'APA7' CHECK (citation_style IN ('APA7', 'IEEE', 'HARVARD', 'CHICAGO')),
        status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'formatting', 'revising', 'ready_defense', 'completed')),
        word_count INTEGER NOT NULL DEFAULT 0 CHECK (word_count >= 0),
        outline_meta_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS project_chapters (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        chapter_number INTEGER NOT NULL CHECK (chapter_number BETWEEN 1 AND 5),
        chapter_code TEXT NOT NULL,
        title TEXT NOT NULL,
        outline_json TEXT NOT NULL DEFAULT '{}',
        content_html TEXT NOT NULL DEFAULT '',
        content_text TEXT NOT NULL DEFAULT '',
        word_count INTEGER NOT NULL DEFAULT 0 CHECK (word_count >= 0),
        status TEXT NOT NULL DEFAULT 'not_started' CHECK (
            status IN ('not_started', 'outlined', 'drafting', 'revised', 'completed')
        ),
        ai_notes_json TEXT NOT NULL DEFAULT '[]',
        updated_at TEXT NOT NULL,
        created_at TEXT NOT NULL,
        UNIQUE (project_id, chapter_number)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS project_references (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        doi TEXT NOT NULL,
        doi_url TEXT NOT NULL,
        title TEXT NOT NULL,
        authors_json TEXT NOT NULL DEFAULT '[]',
        year INTEGER NULL CHECK (year IS NULL OR (year >= 1800 AND year <= 2100)),
        journal_name TEXT NOT NULL DEFAULT '',
        citation_apa7 TEXT NOT NULL DEFAULT '',
        citation_ieee TEXT NOT NULL DEFAULT '',
        citation_harvard TEXT NOT NULL DEFAULT '',
        in_text_apa7 TEXT NOT NULL DEFAULT '',
        created_at TEXT NOT NULL,
        UNIQUE (project_id, doi)
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS documents (
        id TEXT PRIMARY KEY,
        project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        doc_type TEXT NOT NULL CHECK (doc_type IN ('source_docx', 'formatted_docx', 'export_pdf', 'defense_pptx', 'dataset_csv', 'revision_note')),
        file_name TEXT NOT NULL,
        storage_path TEXT NOT NULL,
        mime_type TEXT NOT NULL,
        file_size_bytes INTEGER NOT NULL DEFAULT 0 CHECK (file_size_bytes >= 0),
        status TEXT NOT NULL DEFAULT 'uploaded' CHECK (status IN ('uploaded', 'processing', 'ready', 'failed')),
        metadata_json TEXT NOT NULL DEFAULT '{}',
        created_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS orders (
        id TEXT PRIMARY KEY,
        user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        plan_code TEXT NOT NULL CHECK (plan_code IN ('free', 'kepepet_14d', 'pro_monthly', 'pro_quarterly')),
        amount_idr INTEGER NOT NULL CHECK (amount_idr >= 0),
        credits_granted INTEGER NOT NULL DEFAULT 0 CHECK (credits_granted >= 0),
        payment_provider TEXT NOT NULL DEFAULT 'local_simulator' CHECK (payment_provider IN ('local_simulator', 'mayar', 'midtrans', 'xendit')),
        payment_method TEXT NOT NULL DEFAULT 'qris',
        external_ref TEXT NULL UNIQUE,
        status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid', 'expired', 'failed', 'refunded')),
        paid_at TEXT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS referrals (
        id TEXT PRIMARY KEY,
        referrer_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        referred_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        order_id TEXT NULL REFERENCES orders(id) ON DELETE SET NULL,
        commission_rate REAL NOT NULL DEFAULT 0.20 CHECK (commission_rate >= 0 AND commission_rate <= 0.50),
        commission_amount_idr INTEGER NOT NULL DEFAULT 0 CHECK (commission_amount_idr >= 0),
        status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'paid', 'rejected')),
        created_at TEXT NOT NULL,
        paid_out_at TEXT NULL,
        CHECK (referrer_user_id <> referred_user_id)
    )
    """,
    "CREATE INDEX IF NOT EXISTS idx_users_plan_code ON users(plan_code)",
    "CREATE INDEX IF NOT EXISTS idx_credit_ledger_user_created ON credit_ledger(user_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_projects_user_id ON projects(user_id)",
    "CREATE INDEX IF NOT EXISTS idx_project_chapters_project_num ON project_chapters(project_id, chapter_number)",
    "CREATE INDEX IF NOT EXISTS idx_project_references_project_created ON project_references(project_id, created_at DESC)",
    "CREATE INDEX IF NOT EXISTS idx_documents_project_id ON documents(project_id)",
    "CREATE INDEX IF NOT EXISTS idx_orders_user_status ON orders(user_id, status)",
    "CREATE INDEX IF NOT EXISTS idx_referrals_referrer_status ON referrals(referrer_user_id, status)",
)

PROJECTS_EXTRA_COLUMNS: Tuple[Tuple[str, str], ...] = (
    ("topic", "TEXT NOT NULL DEFAULT ''"),
    ("major", "TEXT NOT NULL DEFAULT ''"),
    ("research_object", "TEXT NOT NULL DEFAULT ''"),
    ("campus_code", "TEXT NOT NULL DEFAULT 'ui'"),
    ("outline_meta_json", "TEXT NOT NULL DEFAULT '{}'"),
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _ensure_projects_studio_columns(conn: sqlite3.Connection) -> None:
    """Idempotently add Studio metadata columns when upgrading existing local SQLite DBs."""
    rows = conn.execute("PRAGMA table_info(projects)").fetchall()
    existing_cols = {str(row["name"]) for row in rows}
    for col_name, col_def in PROJECTS_EXTRA_COLUMNS:
        if col_name not in existing_cols:
            conn.execute(f"ALTER TABLE projects ADD COLUMN {col_name} {col_def}")


def init_db(db_path: Path, campus_profiles_path: Path | None = None) -> List[str]:
    with get_connection(db_path) as conn:
        for statement in SQLITE_SCHEMA_STATEMENTS:
            conn.execute(statement)
        _ensure_projects_studio_columns(conn)
        conn.commit()
    seed_campus_profiles(db_path, campus_profiles_path=campus_profiles_path)
    return get_ready_tables(db_path)


def seed_campus_profiles(db_path: Path, campus_profiles_path: Path | None = None) -> int:
    """Seed 10 Indonesian campus profiles from config/campus_profiles.json into SQLite."""
    default_path = Path(__file__).resolve().parent.parent.parent / "config" / "campus_profiles.json"
    source_path = campus_profiles_path or default_path
    if not source_path.exists():
        return 0

    raw = json.loads(source_path.read_text(encoding="utf-8"))
    campuses = raw.get("campuses", [])
    now = utc_now_iso()
    seeded = 0

    with get_connection(db_path) as conn:
        for campus in campuses:
            slug = str(campus["code"]).strip().lower()
            campus_name = str(campus["campusName"]).strip()
            degree_level = str(campus.get("degreeLevel", "S1")).strip()
            config_blob = json.dumps(campus, ensure_ascii=False)
            conn.execute(
                """
                INSERT INTO campus_profiles (
                    id, slug, campus_name, degree_level, config_json, is_verified, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    campus_name = excluded.campus_name,
                    degree_level = excluded.degree_level,
                    config_json = excluded.config_json,
                    is_verified = 1,
                    updated_at = excluded.updated_at
                """,
                (str(uuid.uuid4()), slug, campus_name, degree_level, config_blob, now, now),
            )
            seeded += 1
        conn.commit()
    return seeded


def ensure_demo_user(
    db_path: Path,
    initial_credits: int = 20,
    daily_cap: int = 10,
) -> Dict[str, object]:
    """Ensure local demo student account exists for offline Studio/Format/Journal testing."""
    with get_connection(db_path) as conn:
        existing = conn.execute(
            """
            SELECT u.id AS user_id, u.plan_code, w.balance, w.daily_used, w.daily_cap
            FROM users u
            JOIN credit_wallets w ON w.user_id = u.id
            WHERE u.id = ?
            """,
            (DEMO_USER_ID,),
        ).fetchone()
        if existing is not None:
            return dict(existing)

        now = utc_now_iso()
        wallet_id = "demo-wallet-local"
        conn.execute(
            """
            INSERT INTO users (id, email, full_name, role, plan_code, referral_code, is_active, created_at, updated_at)
            VALUES (?, ?, 'Mahasiswa Demo Lokal', 'student', 'free', 'REF-DEMO-LOKAL', 1, ?, ?)
            """,
            (DEMO_USER_ID, DEMO_USER_EMAIL, now, now),
        )
        conn.execute(
            """
            INSERT INTO credit_wallets (id, user_id, balance, period_quota, daily_used, daily_cap, last_daily_reset_at, total_spent, updated_at)
            VALUES (?, ?, ?, ?, 0, ?, ?, 0, ?)
            """,
            (wallet_id, DEMO_USER_ID, initial_credits, initial_credits, daily_cap, now, now),
        )
        conn.execute(
            """
            INSERT INTO credit_ledger (
                id, wallet_id, user_id, entry_type, feature_code, amount,
                balance_after, estimated_api_cost_idr, reference_id, description, created_at
            )
            VALUES (?, ?, ?, 'grant', NULL, ?, ?, 0, 'init-demo', 'Alokasi awal akun uji coba lokal', ?)
            """,
            (str(uuid.uuid4()), wallet_id, DEMO_USER_ID, initial_credits, initial_credits, now),
        )
        conn.commit()
        return {
            "user_id": DEMO_USER_ID,
            "plan_code": "free",
            "balance": initial_credits,
            "daily_used": 0,
            "daily_cap": daily_cap,
        }


def get_ready_tables(db_path: Path) -> List[str]:
    if not db_path.exists():
        return []
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        ).fetchall()
    existing = {row["name"] for row in rows}
    return [table for table in EXPECTED_TABLES if table in existing]


def create_user_with_wallet(
    db_path: Path,
    email: str,
    full_name: str = "Mahasiswa Uji",
    plan_code: str = "free",
    initial_credits: int = 20,
    daily_cap: int = 10,
    referral_code: str | None = None,
) -> tuple[str, str]:
    """Create a user, wallet, and initial grant ledger record in local SQLite."""
    now = utc_now_iso()
    user_id = str(uuid.uuid4())
    wallet_id = str(uuid.uuid4())
    ref_code = referral_code or f"REF-{user_id[:8].upper()}"

    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO users (id, email, full_name, role, plan_code, referral_code, is_active, created_at, updated_at)
            VALUES (?, ?, ?, 'student', ?, ?, 1, ?, ?)
            """,
            (user_id, email, full_name, plan_code, ref_code, now, now),
        )
        conn.execute(
            """
            INSERT INTO credit_wallets (id, user_id, balance, period_quota, daily_used, daily_cap, last_daily_reset_at, total_spent, updated_at)
            VALUES (?, ?, ?, ?, 0, ?, ?, 0, ?)
            """,
            (wallet_id, user_id, initial_credits, initial_credits, daily_cap, now, now),
        )
        if initial_credits > 0:
            conn.execute(
                """
                INSERT INTO credit_ledger (
                    id, wallet_id, user_id, entry_type, feature_code, amount,
                    balance_after, estimated_api_cost_idr, reference_id, description, created_at
                )
                VALUES (?, ?, ?, 'grant', NULL, ?, ?, 0, ?, ?, ?)
                """,
                (
                    str(uuid.uuid4()),
                    wallet_id,
                    user_id,
                    initial_credits,
                    initial_credits,
                    f"init-{plan_code}",
                    f"Alokasi awal paket {plan_code}",
                    now,
                ),
            )
        conn.commit()
    return user_id, wallet_id
