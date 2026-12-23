-- TuntasSkripsi (Skripsi Copilot) - Migration 003: Skripsi Studio (project_chapters & project_references)
-- Menambah kolom konteks proyek di public.projects serta tabel Bab I-V & Daftar Pustaka DOI (Total 10 tabel).

ALTER TABLE public.projects
    ADD COLUMN IF NOT EXISTS topic TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS major TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS research_object TEXT NOT NULL DEFAULT '',
    ADD COLUMN IF NOT EXISTS campus_code TEXT NOT NULL DEFAULT 'ui',
    ADD COLUMN IF NOT EXISTS outline_meta_json JSONB NOT NULL DEFAULT '{}'::jsonb;

-- 9. project_chapters: Struktur Bab I-V, kerangka subbab, isi naskah, status, & catatan AI
CREATE TABLE IF NOT EXISTS public.project_chapters (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    chapter_number INTEGER NOT NULL CHECK (chapter_number BETWEEN 1 AND 5),
    chapter_code TEXT NOT NULL,
    title TEXT NOT NULL,
    outline_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    content_html TEXT NOT NULL DEFAULT '',
    content_text TEXT NOT NULL DEFAULT '',
    word_count INTEGER NOT NULL DEFAULT 0 CHECK (word_count >= 0),
    status TEXT NOT NULL DEFAULT 'not_started' CHECK (
        status IN ('not_started', 'outlined', 'drafting', 'revised', 'completed')
    ),
    ai_notes_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_project_chapters_project_number UNIQUE (project_id, chapter_number)
);

-- 10. project_references: Koleksi referensi jurnal DOI nyata milik proyek (idempoten per DOI)
CREATE TABLE IF NOT EXISTS public.project_references (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id UUID NOT NULL REFERENCES public.projects(id) ON DELETE CASCADE,
    doi TEXT NOT NULL,
    doi_url TEXT NOT NULL,
    title TEXT NOT NULL,
    authors_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    year INTEGER NULL CHECK (year IS NULL OR (year >= 1800 AND year <= 2100)),
    journal_name TEXT NOT NULL DEFAULT '',
    citation_apa7 TEXT NOT NULL DEFAULT '',
    citation_ieee TEXT NOT NULL DEFAULT '',
    citation_harvard TEXT NOT NULL DEFAULT '',
    in_text_apa7 TEXT NOT NULL DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_project_references_project_doi UNIQUE (project_id, doi)
);

CREATE INDEX IF NOT EXISTS idx_project_chapters_project_num
    ON public.project_chapters(project_id, chapter_number);

CREATE INDEX IF NOT EXISTS idx_project_references_project_created
    ON public.project_references(project_id, created_at DESC);
