"""Tests for H5 Studio Editor AI endpoints: copilot (6 cr), revise (8 cr), import-docx (0 cr), delete ref."""

from __future__ import annotations

import io
from pathlib import Path

from docx import Document
from fastapi.testclient import TestClient

from app.db import create_user_with_wallet, get_connection


def _create_sample_project(api_client: TestClient, headers: dict[str, str]) -> str:
    res = api_client.post(
        "/api/projects",
        headers=headers,
        json={
            "topic": "Pemanfaatan Pembayaran QRIS pada UMKM Kuliner",
            "major": "Manajemen Pemasaran",
            "degreeLevel": "S1",
            "researchObject": "UMKM Kedai Kopi Kota Bandung",
            "campusCode": "ui",
            "citationStyle": "APA7",
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_chapter_copilot_deducts_six_credits_and_avoids_fabricated_numbers(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="copilot@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=30,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_sample_project(api_client, headers)

    res = api_client.post(
        f"/api/projects/{project_id}/chapters/1/copilot",
        headers=headers,
        json={
            "action": "draft_subchapter",
            "subchapterTitle": "1.1 Latar Belakang Masalah",
            "guidancePoints": "Kendala adopsi QRIS pada kedai kopi lokal dan tren transaksi nontunai",
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["creditsDebited"] == 6
    assert data["creditsRemaining"] == 24
    assert data["providerUsed"] == "local_structured"
    assert "[Lengkapi dengan data lapangan/observasi Anda]" in data["suggestedText"]
    assert "<p>" in data["suggestedHtml"]
    assert "100% Karya Sendiri" in data["ethicsReminder"]

    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 24
        assert wallet["daily_used"] == 6


def test_chapter_copilot_validation_failures_charge_zero_credits(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="copilot.val@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=20,
        daily_cap=50,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_sample_project(api_client, headers)

    # Kosong -> 400 & 0 kredit terpotong
    empty_res = api_client.post(
        f"/api/projects/{project_id}/chapters/1/copilot",
        headers=headers,
        json={"action": "draft_subchapter", "subchapterTitle": "", "guidancePoints": "", "currentText": ""},
    )
    assert empty_res.status_code == 400

    # > 12.000 karakter -> 400 & 0 kredit terpotong
    long_res = api_client.post(
        f"/api/projects/{project_id}/chapters/1/copilot",
        headers=headers,
        json={"action": "draft_subchapter", "guidancePoints": "A" * 12100},
    )
    assert long_res.status_code == 400

    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 20
        assert wallet["daily_used"] == 0


def test_chapter_revise_passes_maudy_five_contoh_uji_cases_and_deducts_eight_credits(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="revisi.uji@kampus.ac.id",
        plan_code="pro_quarterly",
        initial_credits=100,
        daily_cap=100,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_sample_project(api_client, headers)

    # Kasus 1 [CONTOH UJI]: Bab I Latar Belakang (answer_advisor)
    k1 = api_client.post(
        f"/api/projects/{project_id}/chapters/1/revise",
        headers=headers,
        json={
            "mode": "answer_advisor",
            "advisorNotes": "Paragraf pembuka terlalu melebar ke seluruh dunia. Fokus ke UMKM kedai kopi di Bandung.",
            "sourceText": (
                "[CONTOH UJI] Perkembangan teknologi internet di zaman sekarang memang sudah sangat maju sekali "
                "dan membawa banyak perubahan di berbagai bidang kehidupan manusia. Hampir semua orang di dunia "
                "saat ini menggunakan ponsel pintar setiap hari untuk beraktivitas. Di Indonesia sendiri, banyak "
                "kedai kopi lokal di Kota Bandung yang mulai memakai pembayaran digital. Oleh karena itu, penulis "
                "tertarik untuk meneliti hal ini lebih jauh dalam skripsi."
            ),
        },
    )
    assert k1.status_code == 200
    k1_data = k1.json()
    assert k1_data["creditsDebited"] == 8
    assert k1_data["creditsRemaining"] == 92
    assert "100% Karya Sendiri" in k1_data["ethicsReminder"]
    assert len(k1_data["blocks"]) == 1
    assert "hampir semua orang di dunia" not in k1_data["blocks"][0]["after"].lower()
    assert k1_data["blocks"][0]["reason"]

    # Kasus 2 [CONTOH UJI]: Bab II Tinjauan Pustaka (concise_flow)
    k2 = api_client.post(
        f"/api/projects/{project_id}/chapters/2/revise",
        headers=headers,
        json={
            "mode": "concise_flow",
            "advisorNotes": "Buat alurnya mengalir antara kualitas pelayanan, kepuasan, dan loyalitas.",
            "sourceText": (
                "Kepuasan pelanggan adalah perasaan senang atau kecewa seseorang setelah membandingkan kinerja produk. "
                "Kualitas pelayanan juga penting bagi perusahaan jasa. Jika pelayanan cepat, pelanggan nyaman. "
                "Loyalitas pelanggan berarti pelanggan membeli ulang secara terus-menerus."
            ),
        },
    )
    assert k2.status_code == 200
    assert k2.json()["creditsRemaining"] == 84
    assert len(k2.json()["blocks"]) == 1

    # Kasus 3 [CONTOH UJI]: Bab III Metodologi (academic_polish)
    k3 = api_client.post(
        f"/api/projects/{project_id}/chapters/3/revise",
        headers=headers,
        json={
            "mode": "academic_polish",
            "advisorNotes": "",
            "sourceText": (
                "Di penelitian ini, aku pakai metode kuantitatif soalnya datanya dari kuesioner lewat Google Form "
                "ke teman-teman mahasiswa semester akhir. Jumlah respondennya sekitar 100 orang saja biar gampang "
                "dihitung dan waktunya cukup. Nantinya data yang udah masuk bakal dicek dulu valid apa nggak, "
                "terus diolah pakai aplikasi statistik biar kelihatan pengaruhnya gede atau kecil."
            ),
        },
    )
    assert k3.status_code == 200
    k3_after = k3.json()["blocks"][0]["after"]
    assert "aku" not in k3_after.lower()
    assert "soalnya" not in k3_after.lower()
    assert "udah" not in k3_after.lower()
    assert "100" in k3_after

    # Kasus 4 [CONTOH UJI]: Bab IV Pembahasan (answer_advisor — angka asli wajib terjaga)
    k4 = api_client.post(
        f"/api/projects/{project_id}/chapters/4/revise",
        headers=headers,
        json={
            "mode": "answer_advisor",
            "advisorNotes": "Belum menjawab rumusan masalah tentang peran dukungan keluarga terhadap kepatuhan.",
            "sourceText": (
                "Berdasarkan hasil kuesioner simulasi dari 85 responden di Puskesmas Harapan, sebanyak 72 persen "
                "responden menyatakan keluarga selalu mengingatkan jadwal minum obat, dan 68 persen rutin cek gula darah."
            ),
        },
    )
    assert k4.status_code == 200
    k4_after = k4.json()["blocks"][0]["after"]
    assert "85" in k4_after and "72" in k4_after and "68" in k4_after
    assert "rumusan masalah" in k4_after.lower()

    # Kasus 5 [CONTOH UJI]: Abstrak bertele-tele (concise_flow — lebih ringkas & angka 120 terjaga)
    k5_source = (
        "Di tengah perkembangan layanan pemerintahan yang semakin modern saat ini, banyak sekali instansi daerah "
        "yang berlomba-lomba membuat aplikasi digital demi mempermudah warga mengurus dokumen kependudukan tanpa "
        "harus antre berjam-jam di kantor dinas. Namun dalam pelaksanaannya di lapangan masih sering terdengar "
        "keluhan masyarakat mengenai aplikasi yang lambat dan panduan penggunaan yang kurang dipahami oleh warga "
        "lanjut usia. Oleh karena itulah penelitian ini disusun dengan maksud dan tujuan untuk menganalisis serta "
        "mengetahui secara lebih mendalam bagaimana sebenarnya kualitas layanan aplikasi kependudukan digital "
        "terhadap tingkat kepuasan masyarakat di Kecamatan Maju Jaya. Metode yang dipakai dalam penelitian ini "
        "adalah metode survei deskriptif kuantitatif dengan menyebarkan daftar pertanyaan kuesioner kepada sejumlah "
        "120 warga pengguna aplikasi. Dari hasil pengolahan data yang telah dilakukan dapat diketahui bahwa "
        "kemudahan penggunaan berpengaruh positif, meskipun kendala tampilan menu pada warga lanjut usia masih perlu "
        "disederhanakan lagi agar layanan bisa dirasakan manfaatnya oleh semua lapisan warga."
    )
    k5 = api_client.post(
        f"/api/projects/{project_id}/chapters/5/revise",
        headers=headers,
        json={
            "mode": "concise_flow",
            "advisorNotes": "Abstrak terlalu bertele-tele, ringkas agar padat.",
            "sourceText": k5_source,
        },
    )
    assert k5.status_code == 200
    k5_after = k5.json()["blocks"][0]["after"]
    assert "120" in k5_after
    assert len(k5_after) < len(k5_source)


def test_chapter_revise_validation_failures_charge_zero_credits(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="revisi.val@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=24,
        daily_cap=50,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_sample_project(api_client, headers)

    # 1. Naskah kosong
    r1 = api_client.post(
        f"/api/projects/{project_id}/chapters/1/revise",
        headers=headers,
        json={"sourceText": "", "advisorNotes": "Rapikan", "mode": "answer_advisor"},
    )
    assert r1.status_code == 400

    # 2. Mode answer_advisor tapi catatan dosen kosong
    r2 = api_client.post(
        f"/api/projects/{project_id}/chapters/1/revise",
        headers=headers,
        json={"sourceText": "Paragraf uji revisi.", "advisorNotes": "   ", "mode": "answer_advisor"},
    )
    assert r2.status_code == 400

    # 3. Panjang > 12.000 karakter
    r3 = api_client.post(
        f"/api/projects/{project_id}/chapters/1/revise",
        headers=headers,
        json={"sourceText": "X" * 12050, "advisorNotes": "Ringkas", "mode": "concise_flow"},
    )
    assert r3.status_code == 400

    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 24
        assert wallet["daily_used"] == 0


def test_copilot_and_revise_return_402_when_credits_insufficient(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="saldo.kurang@kampus.ac.id",
        plan_code="free",
        initial_credits=5,
        daily_cap=10,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_sample_project(api_client, headers)

    cop_res = api_client.post(
        f"/api/projects/{project_id}/chapters/1/copilot",
        headers=headers,
        json={"guidancePoints": "Bantu tulis latar belakang QRIS UMKM"},
    )
    assert cop_res.status_code == 402
    assert cop_res.json()["detail"]["code"] == "INSUFFICIENT_CREDITS"
    assert cop_res.json()["detail"]["requiredCredits"] == 6

    rev_res = api_client.post(
        f"/api/projects/{project_id}/chapters/1/revise",
        headers=headers,
        json={"sourceText": "Paragraf singkat untuk diuji.", "mode": "academic_polish"},
    )
    assert rev_res.status_code == 402
    assert rev_res.json()["detail"]["requiredCredits"] == 8

    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 5


def test_import_docx_to_chapter_and_delete_reference(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="importer@kampus.ac.id",
        plan_code="free",
        initial_credits=20,
        daily_cap=10,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_sample_project(api_client, headers)

    # Buat .docx valid di memori
    doc = Document()
    doc.add_heading("BAB I PENDAHULUAN", level=1)
    doc.add_heading("1.1 Latar Belakang", level=2)
    doc.add_paragraph("UMKM kuliner di Kota Bandung semakin aktif memanfaatkan pembayaran digital QRIS.")
    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)

    imp_res = api_client.post(
        f"/api/projects/{project_id}/chapters/1/import-docx",
        headers=headers,
        files={"file": ("bab1_draf.docx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert imp_res.status_code == 200
    imp_data = imp_res.json()
    assert imp_data["creditsDebited"] == 0
    assert imp_data["importedParagraphs"] == 3
    assert "<h2>BAB I PENDAHULUAN</h2>" in imp_data["chapter"]["contentHtml"]
    assert "<h3>1.1 Latar Belakang</h3>" in imp_data["chapter"]["contentHtml"]
    assert imp_data["chapter"]["wordCount"] > 10

    # Saldo tidak berkurang (0 kredit)
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 20

    # Tolak non-.docx -> 400
    bad_file_res = api_client.post(
        f"/api/projects/{project_id}/chapters/1/import-docx",
        headers=headers,
        files={"file": ("catatan.txt", b"teks biasa", "text/plain")},
    )
    assert bad_file_res.status_code == 400

    # Simpan lalu hapus referensi
    save_ref = api_client.post(
        f"/api/projects/{project_id}/references",
        headers=headers,
        json={
            "doi": "10.33086/amj.v6i2.3028",
            "title": "Digital Payment Adoption Among SMEs",
            "authors": ["Santoso, B."],
            "year": 2024,
            "journalName": "AMJ",
        },
    )
    assert save_ref.status_code == 200
    ref_id = save_ref.json()["reference"]["id"]

    del_res = api_client.delete(
        f"/api/projects/{project_id}/references/{ref_id}",
        headers=headers,
    )
    assert del_res.status_code == 200
    assert del_res.json()["deletedId"] == ref_id
    assert del_res.json()["totalReferences"] == 0

    # Hapus ulang -> 404
    del_again = api_client.delete(
        f"/api/projects/{project_id}/references/{ref_id}",
        headers=headers,
    )
    assert del_again.status_code == 404
