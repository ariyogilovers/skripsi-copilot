"""Tests for H6: Deterministic Spreadsheet (.csv/.xlsx) Bab IV analysis & 1-Click Full Studio .docx Export."""

from __future__ import annotations

import csv
import io
import math
import statistics
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import openpyxl
from fastapi.testclient import TestClient

from app.db import create_user_with_wallet, get_connection

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "app" / "data" / "samples"
W_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def _pearson_reference(xs: list[float], ys: list[float]) -> float:
    mx = sum(xs) / len(xs)
    my = sum(ys) / len(ys)
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den = math.sqrt(sum((x - mx) ** 2 for x in xs) * sum((y - my) ** 2 for y in ys))
    return num / den if den else 0.0


def _read_csv_numeric_columns(csv_path: Path) -> dict[str, list[float]]:
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    numeric_cols: dict[str, list[float]] = {}
    for col in rows[0].keys():
        vals: list[float] = []
        ok = True
        for row in rows:
            try:
                vals.append(float(row[col]))
            except (TypeError, ValueError):
                ok = False
                break
        if ok and len(vals) >= 3:
            numeric_cols[col] = vals
    return numeric_cols


def _create_studio_project(
    api_client: TestClient,
    headers: dict[str, str],
    campus_code: str = "ui",
) -> str:
    res = api_client.post(
        "/api/projects",
        headers=headers,
        json={
            "topic": "Pengaruh Promosi Media Sosial dan Kemudahan QRIS terhadap Minat Beli UMKM",
            "major": "Manajemen Pemasaran",
            "degreeLevel": "S1",
            "researchObject": "UMKM Kuliner Kota Bandung",
            "campusCode": campus_code,
            "citationStyle": "APA7",
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_spreadsheet_analyze_umkm_qris_csv_accuracy_and_credits(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="umkm.sheet@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=40,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_studio_project(api_client, headers)

    csv_path = SAMPLES_DIR / "sample_kuesioner_umkm_qris.csv"
    expected_cols = _read_csv_numeric_columns(csv_path)

    res = api_client.post(
        f"/api/projects/{project_id}/spreadsheet/analyze",
        headers=headers,
        files={"file": ("sample_kuesioner_umkm_qris.csv", csv_path.read_bytes(), "text/csv")},
        data={"focus_note": "Fokus hubungan kemudahan QRIS dengan minat beli UMKM"},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["credits_debited"] == 8
    assert data["credits_remaining"] == 32
    assert data["total_rows"] == 30
    assert len(data["preview_rows"]) == 10
    assert "100% angka dihitung langsung dari data file Anda, bukan karangan AI" in data["ethical_notice"]
    assert "<table>" in data["table_html"]
    assert "Tabel 4.1" in data["table_html"]
    assert "Tabel 4.2" in data["table_html"]
    assert "<p>" in data["narrative_html"]

    # Verifikasi 100% akurasi deterministik per kolom (abs(diff) < 1e-4)
    summary_by_col = {item["column"]: item for item in data["numeric_summary"]}
    assert set(summary_by_col.keys()) == set(expected_cols.keys())
    for col, vals in expected_cols.items():
        s = summary_by_col[col]
        assert s["n"] == len(vals)
        assert abs(s["mean"] - statistics.fmean(vals)) < 1e-4
        assert abs(s["std_dev"] - statistics.stdev(vals)) < 1e-4
        assert abs(s["min"] - min(vals)) < 1e-4
        assert abs(s["max"] - max(vals)) < 1e-4
        assert abs(s["median"] - statistics.median(vals)) < 1e-4

    # Verifikasi akurasi Korelasi Pearson r untuk semua pasangan kolom
    corr_map = {(c["var_x"], c["var_y"]): c for c in data["correlations"]}
    col_names = list(expected_cols.keys())
    for i in range(len(col_names)):
        for j in range(i + 1, len(col_names)):
            cx, cy = col_names[i], col_names[j]
            expected_r = _pearson_reference(expected_cols[cx], expected_cols[cy])
            actual = corr_map[(cx, cy)]
            assert abs(actual["r"] - expected_r) < 1e-4
            assert actual["n"] == 30
            assert actual["direction"] == "Positif"

    # Cek saldo wallet & riwayat dokumen dataset_csv di DB
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 32
        assert wallet["daily_used"] == 8

        doc_row = conn.execute(
            "SELECT doc_type, file_name, status FROM documents WHERE id = ?",
            (data["document_id"],),
        ).fetchone()
        assert doc_row is not None
        assert doc_row["doc_type"] == "dataset_csv"
        assert doc_row["file_name"] == "sample_kuesioner_umkm_qris.csv"
        assert doc_row["status"] == "ready"


def test_spreadsheet_analyze_burnout_sample_positive_and_negative_correlations(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="burnout.sheet@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=30,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_studio_project(api_client, headers)

    csv_path = SAMPLES_DIR / "sample_kuesioner_burnout_mahasiswa.csv"
    expected_cols = _read_csv_numeric_columns(csv_path)

    res = api_client.post(
        f"/api/projects/{project_id}/spreadsheet/analyze",
        headers=headers,
        data={"sample_name": "burnout_mahasiswa"},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["is_sample"] is True
    assert "[CONTOH UJI SIMULASI]" in data["sample_label"]
    assert data["credits_debited"] == 8
    assert data["credits_remaining"] == 22

    summary_by_col = {item["column"]: item for item in data["numeric_summary"]}
    for col, vals in expected_cols.items():
        s = summary_by_col[col]
        assert abs(s["mean"] - statistics.fmean(vals)) < 1e-4
        assert abs(s["std_dev"] - statistics.stdev(vals)) < 1e-4
        assert abs(s["min"] - min(vals)) < 1e-4
        assert abs(s["max"] - max(vals)) < 1e-4
        assert abs(s["median"] - statistics.median(vals)) < 1e-4

    # Pastikan distribusi frekuensi Likert tersedia pada dukungan_sosial
    duk_freq = summary_by_col["dukungan_sosial"]["frequency_distribution"]
    assert len(duk_freq) == 5
    assert abs(sum(f["percent"] for f in duk_freq) - 100.0) < 0.2

    corr_map = {(c["var_x"], c["var_y"]): c for c in data["correlations"]}
    neg_pair = corr_map[("dukungan_sosial", "kecemasan_skripsi")]
    pos_pair = corr_map[("kelelahan_akademik", "kecemasan_skripsi")]

    exp_neg = _pearson_reference(expected_cols["dukungan_sosial"], expected_cols["kecemasan_skripsi"])
    exp_pos = _pearson_reference(expected_cols["kelelahan_akademik"], expected_cols["kecemasan_skripsi"])

    assert abs(neg_pair["r"] - exp_neg) < 1e-4
    assert neg_pair["direction"] == "Negatif"
    assert neg_pair["r"] < -0.8
    assert neg_pair["strength"] == "Sangat Kuat"

    assert abs(pos_pair["r"] - exp_pos) < 1e-4
    assert pos_pair["direction"] == "Positif"
    assert pos_pair["r"] > 0.8
    assert pos_pair["strength"] == "Sangat Kuat"


def test_spreadsheet_analyze_xlsx_created_with_openpyxl(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="xlsx.sheet@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=25,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_studio_project(api_client, headers)

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "DataResponden"
    ws.append(["kode_mhs", "jam_belajar", "skor_latihan", "nilai_ujian"])
    sample_rows = [
        ("M01", 2.0, 60, 65),
        ("M02", 3.5, 70, 74),
        ("M03", 4.0, 75, 78),
        ("M04", 5.5, 85, 86),
        ("M05", 6.0, 90, 92),
        ("M06", 7.0, 95, 96),
    ]
    for row in sample_rows:
        ws.append(list(row))

    buf = io.BytesIO()
    wb.save(buf)
    xlsx_bytes = buf.getvalue()

    res = api_client.post(
        f"/api/projects/{project_id}/spreadsheet/analyze",
        headers=headers,
        files={
            "file": (
                "uji_belajar.xlsx",
                xlsx_bytes,
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert res.status_code == 200
    data = res.json()
    assert data["credits_debited"] == 8
    assert data["credits_remaining"] == 17
    assert data["total_rows"] == 6

    jam = [r[1] for r in sample_rows]
    nilai = [r[3] for r in sample_rows]
    summary_by_col = {item["column"]: item for item in data["numeric_summary"]}
    assert "kode_mhs" not in summary_by_col
    assert abs(summary_by_col["jam_belajar"]["mean"] - statistics.fmean(jam)) < 1e-4
    assert abs(summary_by_col["jam_belajar"]["std_dev"] - statistics.stdev(jam)) < 1e-4
    assert abs(summary_by_col["nilai_ujian"]["mean"] - statistics.fmean(nilai)) < 1e-4
    assert abs(summary_by_col["nilai_ujian"]["std_dev"] - statistics.stdev(nilai)) < 1e-4

    corr_map = {(c["var_x"], c["var_y"]): c for c in data["correlations"]}
    r_jam_nilai = corr_map[("jam_belajar", "nilai_ujian")]["r"]
    assert abs(r_jam_nilai - _pearson_reference(jam, nilai)) < 1e-4


def test_spreadsheet_validation_failures_charge_zero_credits_and_402_when_low(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="val.sheet@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=20,
        daily_cap=50,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_studio_project(api_client, headers)

    # 1. File bukan .csv / .xlsx
    r1 = api_client.post(
        f"/api/projects/{project_id}/spreadsheet/analyze",
        headers=headers,
        files={"file": ("data.pdf", b"%PDF-1.4 dummy", "application/pdf")},
    )
    assert r1.status_code == 400
    assert "tidak terpotong" in r1.json()["detail"].lower()

    # 2. Kurang dari 3 baris data
    r2 = api_client.post(
        f"/api/projects/{project_id}/spreadsheet/analyze",
        headers=headers,
        files={"file": ("sedikit.csv", b"id,skor\nR1,4\nR2,5\n", "text/csv")},
    )
    assert r2.status_code == 400

    # 3. Tanpa kolom numerik valid
    r3 = api_client.post(
        f"/api/projects/{project_id}/spreadsheet/analyze",
        headers=headers,
        files={"file": ("teks.csv", b"nama,kota\nAndi,Bandung\nBudi,Jakarta\nCitra,Surabaya\n", "text/csv")},
    )
    assert r3.status_code == 400

    # 4. Ukuran > 5 MB
    oversized = b"a,b\n" + (b"1,2\n" * (1_400_000))
    assert len(oversized) > 5 * 1024 * 1024
    r4 = api_client.post(
        f"/api/projects/{project_id}/spreadsheet/analyze",
        headers=headers,
        files={"file": ("besar.csv", oversized, "text/csv")},
    )
    assert r4.status_code == 400

    # Jaminan 0 kredit terpotong untuk seluruh kegagalan validasi
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 20
        assert wallet["daily_used"] == 0

    # Pengguna dengan saldo < 8 kredit -> HTTP 402
    low_uid, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="low.sheet@kampus.ac.id",
        plan_code="free",
        initial_credits=7,
        daily_cap=10,
    )
    low_headers = {"X-User-Id": low_uid}
    low_project = _create_studio_project(api_client, low_headers)

    r_low = api_client.post(
        f"/api/projects/{low_project}/spreadsheet/analyze",
        headers=low_headers,
        data={"sample_name": "umkm_qris"},
    )
    assert r_low.status_code == 402
    assert r_low.json()["detail"]["code"] == "INSUFFICIENT_CREDITS"
    assert r_low.json()["detail"]["requiredCredits"] == 8

    with get_connection(temp_db_path) as conn:
        w_low = conn.execute(
            "SELECT balance FROM credit_wallets WHERE user_id = ?",
            (low_uid,),
        ).fetchone()
        assert w_low["balance"] == 7


def test_export_project_docx_full_bab1_to_bab5_table_and_daftar_pustaka_xml(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="export.studio@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=30,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}
    # Pakai kampus UGM (margin 4-4-3-3 cm) agar bisa diverifikasi presisi di XML
    project_id = _create_studio_project(api_client, headers, campus_code="ugm")

    # 1. Jalankan analisis spreadsheet untuk dapat tabel & narasi Bab IV nyata
    sheet_res = api_client.post(
        f"/api/projects/{project_id}/spreadsheet/analyze",
        headers=headers,
        data={"sample_name": "umkm_qris"},
    )
    assert sheet_res.status_code == 200
    sheet_data = sheet_res.json()

    # 2. Isi Bab I s.d. Bab V (termasuk tabel Bab IV dari hasil analisis spreadsheet)
    chapter_payloads = {
        1: "<h3>1.1 Latar Belakang</h3><p>Adopsi pembayaran digital QRIS berkembang pesat pada UMKM kuliner di Kota Bandung.</p>",
        2: "<h3>2.1 Landasan Teori</h3><p>Kemudahan penggunaan memengaruhi minat adopsi teknologi pembayaran.</p><ul><li>Kemudahan transaksi</li><li>Kecepatan pencatatan</li></ul>",
        3: "<h3>3.1 Metode Penelitian</h3><p>Penelitian ini menggunakan pendekatan kuantitatif survei pada 30 responden simulasi.</p>",
        4: f"{sheet_data['table_html']}{sheet_data['narrative_html']}",
        5: "<h3>5.1 Kesimpulan</h3><p>Kemudahan QRIS dan promosi media sosial berkorelasi erat dengan minat beli pelanggan.</p>",
    }
    for ch_num, html_content in chapter_payloads.items():
        upd = api_client.put(
            f"/api/projects/{project_id}/chapters/{ch_num}",
            headers=headers,
            json={"contentHtml": html_content},
        )
        assert upd.status_code == 200

    # 3. Simpan 2 referensi ke Daftar Pustaka
    refs = [
        {
            "doi": "10.33086/amj.v6i2.3028",
            "title": "Digital Payment Adoption Among Culinary SMEs",
            "authors": ["Santoso, B.", "Wijaya, R."],
            "year": 2024,
            "journalName": "Accounting and Management Journal",
            "citationApa7": "Santoso, B., & Wijaya, R. (2024). Digital Payment Adoption Among Culinary SMEs. Accounting and Management Journal. https://doi.org/10.33086/amj.v6i2.3028",
        },
        {
            "doi": "10.1016/j.jretconser.2023.103400",
            "title": "QR Code Payment Ease of Use and Purchase Intention",
            "authors": ["Pratama, A."],
            "year": 2023,
            "journalName": "Journal of Retailing and Consumer Services",
            "citationApa7": "Pratama, A. (2023). QR Code Payment Ease of Use and Purchase Intention. Journal of Retailing and Consumer Services. https://doi.org/10.1016/j.jretconser.2023.103400",
        },
    ]
    for ref in refs:
        r_save = api_client.post(f"/api/projects/{project_id}/references", headers=headers, json=ref)
        assert r_save.status_code == 200

    # 4. Ekspor 1-klik .docx utuh (potong 5 kredit: 22 -> 17)
    exp_res = api_client.post(
        f"/api/projects/{project_id}/export-docx",
        headers=headers,
    )
    assert exp_res.status_code == 200
    assert exp_res.headers["X-Campus-Code"] == "ugm"
    assert exp_res.headers["X-Credits-Debited"] == "5"
    assert exp_res.headers["X-Credits-Remaining"] == "17"
    assert exp_res.headers["X-Chapters-Detected"] == "5"
    assert ".docx" in exp_res.headers["Content-Disposition"]

    # 5. Inspeksi mendalam XML .docx utuh
    with zipfile.ZipFile(io.BytesIO(exp_res.content)) as zf:
        doc_xml_str = zf.read("word/document.xml").decode("utf-8")
        settings_xml_str = zf.read("word/settings.xml").decode("utf-8")

    assert "updateFields" in settings_xml_str
    assert "lowerRoman" in doc_xml_str
    assert "decimal" in doc_xml_str
    assert "TOC" in doc_xml_str

    root = ET.fromstring(doc_xml_str)
    # Cek margin UGM: top=4cm (~2268 twips), left=4cm (~2268 twips), bottom=3cm (~1701 twips), right=3cm (~1701 twips)
    pg_mars = root.findall(".//w:pgMar", W_NS)
    assert len(pg_mars) >= 2
    for pm in pg_mars:
        top_tw = int(pm.attrib[f"{{{W_NS['w']}}}top"])
        left_tw = int(pm.attrib[f"{{{W_NS['w']}}}left"])
        bottom_tw = int(pm.attrib[f"{{{W_NS['w']}}}bottom"])
        right_tw = int(pm.attrib[f"{{{W_NS['w']}}}right"])
        assert abs(top_tw - 2268) <= 20
        assert abs(left_tw - 2268) <= 20
        assert abs(bottom_tw - 1701) <= 20
        assert abs(right_tw - 1701) <= 20

    # Cek keberadaan tabel Word (<w:tbl>) dari Bab IV
    tables = root.findall(".//w:tbl", W_NS)
    assert len(tables) >= 2

    # Cek seluruh teks Bab I-V, tabel Bab IV, dan Daftar Pustaka benar-benar ada
    full_text = " ".join(t.text for t in root.findall(".//w:t", W_NS) if t.text)
    for expected_snippet in (
        "KATA PENGANTAR",
        "DAFTAR ISI",
        "BAB I PENDAHULUAN",
        "Adopsi pembayaran digital QRIS berkembang pesat",
        "BAB II TINJAUAN PUSTAKA",
        "Kemudahan penggunaan memengaruhi minat adopsi",
        "BAB III METODE PENELITIAN",
        "pendekatan kuantitatif survei pada 30 responden",
        "BAB IV HASIL DAN PEMBAHASAN",
        "Tabel 4.1 Ringkasan Statistik Deskriptif",
        "Tabel 4.2 Ringkasan Korelasi Antarvariabel",
        "BAB V PENUTUP",
        "Kemudahan QRIS dan promosi media sosial berkorelasi erat",
        "DAFTAR PUSTAKA",
        "Digital Payment Adoption Among Culinary SMEs",
        "QR Code Payment Ease of Use and Purchase Intention",
    ):
        assert expected_snippet in full_text, f"Missing snippet in exported .docx: {expected_snippet}"

    # Cek saldo wallet & catatan riwayat ekspor di DB
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 17

        exp_doc = conn.execute(
            "SELECT COUNT(*) FROM documents WHERE project_id = ? AND doc_type = 'formatted_docx'",
            (project_id,),
        ).fetchone()[0]
        assert exp_doc == 1

    # Cek HTTP 402 bila saldo < 5 kredit
    poor_uid, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="poor.export@kampus.ac.id",
        plan_code="free",
        initial_credits=4,
        daily_cap=10,
    )
    poor_headers = {"X-User-Id": poor_uid}
    poor_project = _create_studio_project(api_client, poor_headers)

    r_poor = api_client.post(f"/api/projects/{poor_project}/export-docx", headers=poor_headers)
    assert r_poor.status_code == 402
    assert r_poor.json()["detail"]["code"] == "INSUFFICIENT_CREDITS"
    assert r_poor.json()["detail"]["requiredCredits"] == 5
