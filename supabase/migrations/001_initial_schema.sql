-- ============================================================================
-- TuntasSkripsi / Skripsi Copilot — Initial PostgreSQL Schema (Supabase Ready)
-- Migration: 001_initial_schema.sql
-- Scope: 8 Core Tables (users, credit_wallets, credit_ledger, projects,
--        documents, orders, referrals, campus_profiles)
-- ============================================================================

CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. campus_profiles: Profil format pedoman kampus berbasis JSON (tanpa hardcode)
CREATE TABLE IF NOT EXISTS public.campus_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug TEXT NOT NULL UNIQUE,
    campus_name TEXT NOT NULL,
    degree_level TEXT NOT NULL DEFAULT 'S1' CHECK (degree_level IN ('D3', 'D4', 'S1', 'S2', 'S3', 'KTI')),
    config_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_verified BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. users: Akun mahasiswa / pengguna aplikasi (kompatibel dengan auth.users Supabase)
CREATE TABLE IF NOT EXISTS public.users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL UNIQUE,
    full_name TEXT NOT NULL DEFAULT '',
    campus_slug TEXT NULL,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'affiliate', 'admin')),
    plan_code TEXT NOT NULL DEFAULT 'free' CHECK (plan_code IN ('free', 'kepepet_14d', 'pro_monthly', 'pro_quarterly')),
    plan_expires_at TIMESTAMPTZ NULL,
    referral_code TEXT NOT NULL UNIQUE,
    referred_by_user_id UUID NULL REFERENCES public.users(id) ON DELETE SET NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT chk_users_no_self_ref CHECK (referred_by_user_id IS NULL OR referred_by_user_id <> id)
);

-- 3. credit_wallets: Dompet saldo kredit & batas FUP harian per pengguna (anti-boncos)
CREATE TABLE IF NOT EXISTS public.credit_wallets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES public.users(id) ON DELETE CASCADE,
    balance INTEGER NOT NULL DEFAULT 0 CHECK (balance >= 0),
    period_quota INTEGER NOT NULL DEFAULT 20 CHECK (period_quota >= 0),
    daily_used INTEGER NOT NULL DEFAULT 0 CHECK (daily_used >= 0),
    daily_cap INTEGER NOT NULL DEFAULT 10 CHECK (daily_cap >= 0),
    last_daily_reset_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    total_spent INTEGER NOT NULL DEFAULT 0 CHECK (total_spent >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 4. credit_ledger: Catatan transaksi penambahan & pemotongan kredit (audit trail & biaya API)
CREATE TABLE IF NOT EXISTS public.credit_ledger (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    wallet_id UUID NOT NULL REFERENCES public.credit_wallets(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    entry_type TEXT NOT NULL CHECK (entry_type IN ('grant', 'debit', 'refund', 'expire', 'adjustment')),
    feature_code TEXT NULL,
    amount INTEGER NOT NULL CHECK (amount > 0),
    balance_after INTEGER NOT NULL CHECK (balance_after >= 0),
    estimated_api_cost_idr INTEGER NOT NULL DEFAULT 0 CHECK (estimated_api_cost_idr >= 0),
    reference_id TEXT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 5. projects: Proyek skripsi / tesis / KTI milik pengguna
CREATE TABLE IF NOT EXISTS public.projects (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    degree_level TEXT NOT NULL DEFAULT 'S1' CHECK (degree_level IN ('D3', 'D4', 'S1', 'S2', 'S3', 'KTI')),
    campus_profile_id UUID NULL REFERENCES public.campus_profiles(id) ON DELETE SET NULL,
    citation_style TEXT NOT NULL DEFAULT 'APA7' CHECK (citation_style IN ('APA7', 'IEEE', 'HARVARD', 'CHICAGO')),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'formatting', 'revising', 'ready_defense', 'completed')),
    word_count INTEGER NOT NULL DEFAULT 0 CHECK (word_count >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 6. documents: Metadata file .docx, .pdf, .pptx, .csv milik proyek
CREATE TABLE IF NOT EXISTS public.documents (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    doc_type TEXT NOT NULL CHECK (doc_type IN ('source_docx', 'formatted_docx', 'export_pdf', 'defense_pptx', 'dataset_csv', 'revision_note')),
    file_name TEXT NOT NULL,
    storage_path TEXT NOT NULL,
    mime_type TEXT NOT NULL,
    file_size_bytes BIGINT NOT NULL DEFAULT 0 CHECK (file_size_bytes >= 0),
    status TEXT NOT NULL DEFAULT 'uploaded' CHECK (status IN ('uploaded', 'processing', 'ready', 'failed')),
    metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 7. orders: Transaksi pembayaran QRIS / VA (Mayar / Midtrans / Simulator Lokal)
CREATE TABLE IF NOT EXISTS public.orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    plan_code TEXT NOT NULL CHECK (plan_code IN ('free', 'kepepet_14d', 'pro_monthly', 'pro_quarterly')),
    amount_idr INTEGER NOT NULL CHECK (amount_idr >= 0),
    credits_granted INTEGER NOT NULL DEFAULT 0 CHECK (credits_granted >= 0),
    payment_provider TEXT NOT NULL DEFAULT 'local_simulator' CHECK (payment_provider IN ('local_simulator', 'mayar', 'midtrans', 'xendit')),
    payment_method TEXT NOT NULL DEFAULT 'qris',
    external_ref TEXT NULL UNIQUE,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'paid', 'expired', 'failed', 'refunded')),
    paid_at TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 8. referrals: Pencatatan komisi afiliasi 20-25% dengan proteksi anti self-referral
CREATE TABLE IF NOT EXISTS public.referrals (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    referrer_user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    referred_user_id UUID NOT NULL REFERENCES public.users(id) ON DELETE CASCADE,
    order_id UUID NULL REFERENCES public.orders(id) ON DELETE SET NULL,
    commission_rate NUMERIC(5, 4) NOT NULL DEFAULT 0.2000 CHECK (commission_rate >= 0 AND commission_rate <= 0.5000),
    commission_amount_idr INTEGER NOT NULL DEFAULT 0 CHECK (commission_amount_idr >= 0),
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'paid', 'rejected')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    paid_out_at TIMESTAMPTZ NULL,
    CONSTRAINT chk_referrals_no_self_referral CHECK (referrer_user_id <> referred_user_id)
);

-- Indeks operasional utama
CREATE INDEX IF NOT EXISTS idx_users_plan_code ON public.users(plan_code);
CREATE INDEX IF NOT EXISTS idx_credit_ledger_user_created ON public.credit_ledger(user_id, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_projects_user_id ON public.projects(user_id);
CREATE INDEX IF NOT EXISTS idx_documents_project_id ON public.documents(project_id);
CREATE INDEX IF NOT EXISTS idx_orders_user_status ON public.orders(user_id, status);
CREATE INDEX IF NOT EXISTS idx_referrals_referrer_status ON public.referrals(referrer_user_id, status);
