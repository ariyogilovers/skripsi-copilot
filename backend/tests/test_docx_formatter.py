"""Comprehensive Day 2 tests for 10 campus profiles, python-docx XML formatting, and credit deduction."""

from __future__ import annotations

import io
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from docx import Document
from fastapi.testclient import TestClient

from app.config import REPO_ROOT
from app.db import create_user_with_wallet, get_connection

W_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
TWIPS_PER_CM = 567.0


def _build_sample_messy_docx() -> bytes:
    """Create a realistic messy thesis manuscript .docx in memory."""
    doc = Document()
    doc.add_paragraph("ABSTRAK")
    doc.add_paragraph(
        "Penelitian ini mengkaji pengaruh literasi digital terhadap produktivitas mahasiswa tingkat akhir."
    )
    doc.add_paragraph("KATA PENGANTAR")
    doc.add_paragraph("Puji syukur penulis panjatkan ke hadirat Tuhan Yang Maha Esa.")
    doc.add_paragraph("BAB I PENDAHULUAN")
    doc.add_paragraph("1.1 Latar Belakang")
    doc.add_paragraph(
        "Penyusunan tugas akhir sering terkendala oleh aturan format kampus yang berbeda-beda."
    )
    doc.add_paragraph("BAB II TINJAUAN PUSTAKA")
    doc.add_paragraph("2.1 Landasan Teori")
    doc.add_paragraph("Kualitas penulisan akademik membutuhkan referensi ilmiah yang sahih.")

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def test_campuses_endpoint_and_seeded_sqlite_have_ten_top_campuses(
    api_client: TestClient, temp_db_path: Path
) -> None:
    response = api_client.get("/api/campuses")
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 10

    codes = {campus["code"] for campus in payload["campuses"]}
    assert codes == {"ui", "ugm", "itb", "ipb", "unair", "undip", "ub", "unpad", "its", "ut"}
    assert "customModeDefaults" in payload
    assert "customConstraints" in payload

    # Verifikasi tabel campus_profiles di SQLite lokal ter-seed 10 kampus
    with get_connection(temp_db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM campus_profiles").fetchone()[0]
        assert count == 10

    # Verifikasi seed SQL Supabase juga ada & lengkap 10 kampus
    seed_sql = (REPO_ROOT / "supabase" / "migrations" / "002_seed_campus_profiles.sql").read_text(
        encoding="utf-8"
    )
    for code in codes:
        assert f"'{code}'" in seed_sql


def test_format_docx_ugm_produces_valid_xml_margins_font_roman_arabic_toc_and_deducts_5_credits(
    api_client: TestClient, temp_db_path: Path
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="skripsi.ugm@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=25,
        daily_cap=50,
    )
    messy_bytes = _build_sample_messy_docx()

    response = api_client.post(
        "/api/format/docx",
        data={"campus_code": "ugm", "user_id": user_id},
        files={
            "file": (
                "draft_skripsi.docx",
                messy_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 200
    assert response.headers["x-campus-code"] == "ugm"
    assert response.headers["x-credits-debited"] == "5"
    assert response.headers["x-credits-remaining"] == "20"

    # Inspeksi saldo wallet di SQLite benar-benar berkurang 5 kredit
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used, total_spent FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 20
        assert wallet["daily_used"] == 5
        assert wallet["total_spent"] == 5

    # Inspeksi langsung OOXML di dalam file .docx hasil format
    out_bytes = response.content
    with zipfile.ZipFile(io.BytesIO(out_bytes)) as archive:
        doc_xml = ET.fromstring(archive.read("word/document.xml"))
        settings_xml = ET.fromstring(archive.read("word/settings.xml"))
        styles_xml = ET.fromstring(archive.read("word/styles.xml"))

    # 1. Cek updateFields = true pada settings.xml agar TOC auto-update saat dibuka di Word
    update_fields = settings_xml.find("w:updateFields", W_NS)
    assert update_fields is not None
    assert update_fields.attrib.get(f"{{{W_NS['w']}}}val") == "true"

    # 2. Cek ada 2 section: section 1 lowerRoman (start=1), section 2 decimal (start=1)
    sect_prs = doc_xml.findall(".//w:sectPr", W_NS)
    assert len(sect_prs) >= 2
    pg_num_fmts = [
        (
            el.attrib.get(f"{{{W_NS['w']}}}fmt"),
            el.attrib.get(f"{{{W_NS['w']}}}start"),
        )
        for sp in sect_prs
        for el in sp.findall("w:pgNumType", W_NS)
    ]
    assert ("lowerRoman", "1") in pg_num_fmts
    assert ("decimal", "1") in pg_num_fmts

    # 3. Cek margin UGM (top=4.0 cm, left=4.0 cm, bottom=3.0 cm, right=3.0 cm)
    for sp in sect_prs:
        pg_mar = sp.find("w:pgMar", W_NS)
        assert pg_mar is not None
        top_cm = int(pg_mar.attrib[f"{{{W_NS['w']}}}top"]) / TWIPS_PER_CM
        left_cm = int(pg_mar.attrib[f"{{{W_NS['w']}}}left"]) / TWIPS_PER_CM
        bottom_cm = int(pg_mar.attrib[f"{{{W_NS['w']}}}bottom"]) / TWIPS_PER_CM
        right_cm = int(pg_mar.attrib[f"{{{W_NS['w']}}}right"]) / TWIPS_PER_CM
        assert abs(top_cm - 4.0) < 0.05
        assert abs(left_cm - 4.0) < 0.05
        assert abs(bottom_cm - 3.0) < 0.05
        assert abs(right_cm - 3.0) < 0.05

    # 4. Cek field Daftar Isi (TOC) tersisip di document.xml
    instr_texts = [el.text or "" for el in doc_xml.findall(".//w:instrText", W_NS)]
    assert any("TOC" in txt for txt in instr_texts)

    # 5. Cek font Times New Roman terpasang pada style Normal & run teks
    rfonts_normal = [
        el.attrib.get(f"{{{W_NS['w']}}}ascii")
        for el in styles_xml.findall(".//w:rFonts", W_NS)
    ]
    assert "Times New Roman" in rfonts_normal

    # 6. Pastikan bisa dibuka ulang oleh python-docx tanpa error
    parsed_doc = Document(io.BytesIO(out_bytes))
    assert len(parsed_doc.sections) == 2
    assert any("BAB I PENDAHULUAN" in p.text for p in parsed_doc.paragraphs)


def test_format_docx_custom_mode_applies_user_margins_and_font(
    api_client: TestClient, temp_db_path: Path
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="custom@kampus.ac.id",
        plan_code="kepepet_14d",
        initial_credits=15,
        daily_cap=45,
    )
    response = api_client.post(
        "/api/format/docx",
        data={
            "campus_code": "custom",
            "user_id": user_id,
            "margin_top_cm": "3.5",
            "margin_left_cm": "4.5",
            "margin_bottom_cm": "2.5",
            "margin_right_cm": "2.5",
            "font_name": "Arial",
            "font_size_pt": "11",
            "line_spacing": "1.5",
        },
        files={
            "file": (
                "tesis_custom.docx",
                _build_sample_messy_docx(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 200
    assert response.headers["x-campus-code"] == "custom"

    parsed_doc = Document(io.BytesIO(response.content))
    body_sec = parsed_doc.sections[-1]
    assert abs(body_sec.left_margin.cm - 4.5) < 0.05
    assert abs(body_sec.top_margin.cm - 3.5) < 0.05
    assert abs(body_sec.right_margin.cm - 2.5) < 0.05
    assert abs(body_sec.bottom_margin.cm - 2.5) < 0.05
    assert parsed_doc.styles["Normal"].font.name == "Arial"


def test_format_docx_rejects_non_docx_file_without_charging_credits(
    api_client: TestClient, temp_db_path: Path
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="wrongfile@kampus.ac.id",
        initial_credits=20,
        daily_cap=10,
    )
    response = api_client.post(
        "/api/format/docx",
        data={"campus_code": "ui", "user_id": user_id},
        files={"file": ("skripsi.pdf", b"%PDF-1.4 dummy pdf content", "application/pdf")},
    )
    assert response.status_code == 400
    assert ".docx" in response.json()["detail"]

    # Kredit wajib tetap utuh 20 (tidak terpotong)
    with get_connection(temp_db_path) as conn:
        balance = conn.execute(
            "SELECT balance FROM credit_wallets WHERE user_id = ?", (user_id,)
        ).fetchone()[0]
        assert balance == 20


def test_format_docx_rejects_when_credits_insufficient(
    api_client: TestClient, temp_db_path: Path
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="lowcredit@kampus.ac.id",
        initial_credits=3,  # butuh 5 kredit
        daily_cap=10,
    )
    response = api_client.post(
        "/api/format/docx",
        data={"campus_code": "ui", "user_id": user_id},
        files={
            "file": (
                "naskah.docx",
                _build_sample_messy_docx(),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 402
    detail = response.json()["detail"]
    assert detail["code"] == "INSUFFICIENT_CREDITS"
    assert detail["requiredCredits"] == 5
    assert detail["currentBalance"] == 3
    assert detail["shortfallCredits"] == 2

    # Pastikan saldo tidak berubah
    with get_connection(temp_db_path) as conn:
        balance = conn.execute(
            "SELECT balance FROM credit_wallets WHERE user_id = ?", (user_id,)
        ).fetchone()[0]
        assert balance == 3
