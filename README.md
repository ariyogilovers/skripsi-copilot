# TuntasSkripsi (Skripsi Copilot)

Fondasi proyek **Platform AI Copilot & Auto-Format Akademik** ("Bukan Joki, 100% Karya Sendiri").

## Struktur Folder
- `config/brand.config.json` — *Single source of truth* untuk nama brand, tagline anti-joki, paket harga, kuota kredit/FUP, dan biaya kredit per fitur.
- `supabase/migrations/001_initial_schema.sql` — Skema PostgreSQL Supabase siap tempel (8 tabel utama).
- `backend/` — Layanan API Python FastAPI + SQLite lokal (sejalan dengan 8 tabel PostgreSQL Supabase) + Credit Guard anti-boncos.
- `frontend/` — Aplikasi web Next.js + TypeScript yang selaras dengan `config/brand.config.json`.

## Menjalankan Lokal

### Backend (FastAPI)
```powershell
cd E:\Github\BPK\skripsi-copilot\backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8010
```

### Pengujian Backend (Pytest)
```powershell
cd E:\Github\BPK\skripsi-copilot\backend
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend (Next.js)
```powershell
cd E:\Github\BPK\skripsi-copilot\frontend
npm install
npm run dev
```
