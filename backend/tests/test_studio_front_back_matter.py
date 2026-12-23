"""Unit & API tests for Sprint H6.6: 9-Part Full Thesis Structure (Cover, Kata Pengantar, Daftar Isi, Bab I-V Penutup, Daftar Pustaka)."""

from __future__ import annotations

import io
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from fastapi.testclient import TestClient

from app.db import create_user_with_wallet, get_connection

W_NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}


def _create_project(api_client: TestClient, headers: dict[str, str], campus_code: str = "ugm") -> str:
    res = api_client.post(
        "/api/projects",
        headers=headers,
        json={
            "topic": "Pengaruh Layanan Digital QRIS terhadap Kinerja Penjualan UMKM Kuliner",
            "major": "Manajemen Pemasaran",
            "degreeLevel": "S1",
            "researchObject": "UMKM Kuliner Kota Yogyakarta",
            "campusCode": campus_code,
            "citationStyle": "APA7",
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_front_matter_defaults_patch_and_preserve_on_outline_generation(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="frontmatter.test@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=25,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_project(api_client, headers, campus_code="ugm")

    # 1. GET default frontMatter (auto-filled university, city, year, & polite Kata Pengantar template)
    get_res = api_client.get(f"/api/projects/{project_id}", headers=headers)
    assert get_res.status_code == 200
    data = get_res.json()
    fm = data["frontMatter"]
    assert fm["authorName"] == ""
    assert fm["studentId"] == ""
    assert fm["university"] == "Universitas Gadjah Mada"
    assert fm["city"] == "Yogyakarta"
    assert fm["year"] == "2026"
    assert "Puji syukur" in fm["kataPengantarHtml"]

    # 2. PATCH Cover fields only (0 credits)
    patch_cover = api_client.patch(
        f"/api/projects/{project_id}",
        headers=headers,
        json={
            "frontMatter": {
                "authorName": "Raka Pratama Wijaya",
                "studentId": "21/481920/EK/23890",
                "faculty": "Fakultas Ekonomika dan Bisnis",
                "university": "Universitas Gadjah Mada",
                "city": "Yogyakarta",
                "year": "2026",
                "advisor1": "Dr. Hendra Kusuma, M.B.A.",
                "advisor2": "Nadia Putri, S.E., M.Sc.",
            }
        },
    )
    assert patch_cover.status_code == 200
    fm_after_cover = patch_cover.json()["frontMatter"]
    assert fm_after_cover["authorName"] == "Raka Pratama Wijaya"
    assert fm_after_cover["studentId"] == "21/481920/EK/23890"
    assert fm_after_cover["faculty"] == "Fakultas Ekonomika dan Bisnis"
    assert fm_after_cover["advisor1"] == "Dr. Hendra Kusuma, M.B.A."
    assert fm_after_cover["advisor2"] == "Nadia Putri, S.E., M.Sc."

    # 3. PATCH Kata Pengantar only -> Cover fields must remain intact (0 credits)
    custom_kp_html = (
        "<p>Puji syukur penulis haturkan atas selesainya skripsi tentang QRIS UMKM kuliner Yogyakarta ini.</p>"
        "<p>Ucapan terima kasih khusus penulis sampaikan kepada Bapak Dr. Hendra Kusuma, M.B.A. dan keluarga besar.</p>"
    )
    patch_kp = api_client.patch(
        f"/api/projects/{project_id}",
        headers=headers,
        json={"frontMatter": {"kataPengantarHtml": custom_kp_html}},
    )
    assert patch_kp.status_code == 200
    fm_after_kp = patch_kp.json()["frontMatter"]
    assert fm_after_kp["authorName"] == "Raka Pratama Wijaya"
    assert fm_after_kp["studentId"] == "21/481920/EK/23890"
    assert "Ucapan terima kasih khusus penulis sampaikan" in fm_after_kp["kataPengantarHtml"]

    # Wallet untouched after GET + PATCH (0 credits)
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 25
        assert wallet["daily_used"] == 0

    # 4. Generate outline (5 credits) -> saved frontMatter MUST be preserved!
    out_res = api_client.post(f"/api/projects/{project_id}/generate-outline", headers=headers, json={})
    assert out_res.status_code == 200
    fm_after_outline = out_res.json()["project"]["frontMatter"]
    assert fm_after_outline["authorName"] == "Raka Pratama Wijaya"
    assert fm_after_outline["studentId"] == "21/481920/EK/23890"
    assert "Ucapan terima kasih khusus penulis sampaikan" in fm_after_outline["kataPengantarHtml"]


def test_validator_detects_missing_partial_and_complete_front_matter(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="validator.frontmatter@kampus.ac.id",
        plan_code="free",
        initial_credits=0,
        daily_cap=0,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_project(api_client, headers, campus_code="ui")

    # 1. Brand new project -> Cover Nama & NIM empty => status "missing", 0 credits
    v1 = api_client.post(f"/api/projects/{project_id}/validate", headers=headers)
    assert v1.status_code == 200
    d1 = v1.json()
    assert d1["credits_debited"] == 0
    assert d1["front_matter_ready"] is False
    assert d1["front_matter_check"]["code"] == "front_matter"
    assert d1["front_matter_check"]["status"] == "missing"
    assert "Nama Penulis (Cover)" in d1["front_matter_missing_fields"]
    assert "NIM/NPM (Cover)" in d1["front_matter_missing_fields"]
    # Ensure campus display in export_readiness does NOT duplicate "(UI) (UI)"
    exp_chk = next(c for c in d1["checks"] if c["code"] == "export_readiness")
    assert "(UI) (UI)" not in exp_chk["message"]

    # 2. Fill authorName only & add placeholder in Kata Pengantar => status "warn"
    p_part = api_client.patch(
        f"/api/projects/{project_id}",
        headers=headers,
        json={
            "frontMatter": {
                "authorName": "Siti Aisyah",
                "kataPengantarHtml": "<p>Puji syukur ke hadirat Tuhan atas tersusunnya naskah penelitian ini bersama [Nama Dosen Pembimbing] dan seluruh pihak terkait.</p>",
            }
        },
    )
    assert p_part.status_code == 200

    v2 = api_client.post(f"/api/projects/{project_id}/validate", headers=headers)
    assert v2.status_code == 200
    d2 = v2.json()
    assert d2["front_matter_ready"] is False
    assert d2["front_matter_check"]["status"] == "warn"
    assert "NIM/NPM (Cover)" in d2["front_matter_missing_fields"]
    assert any("placeholder" in item.lower() for item in d2["front_matter_missing_fields"])

    # 3. Fill complete Cover & clean Kata Pengantar => status "pass"
    p_full = api_client.patch(
        f"/api/projects/{project_id}",
        headers=headers,
        json={
            "frontMatter": {
                "authorName": "Siti Aisyah",
                "studentId": "2206812345",
                "faculty": "Fakultas Ilmu Administrasi",
                "kataPengantarHtml": (
                    "<p>Puji syukur penulis panjatkan ke hadirat Tuhan Yang Maha Esa atas rahmat dan karunia-Nya "
                    "sehingga skripsi mengenai layanan pembayaran digital ini dapat terselesaikan dengan baik dan tepat waktu.</p>"
                ),
            }
        },
    )
    assert p_full.status_code == 200

    v3 = api_client.post(f"/api/projects/{project_id}/validate", headers=headers)
    assert v3.status_code == 200
    d3 = v3.json()
    assert d3["credits_debited"] == 0
    assert d3["front_matter_ready"] is True
    assert d3["front_matter_check"]["status"] == "pass"
    assert d3["front_matter_missing_fields"] == []
    assert "Siti Aisyah" in d3["front_matter_check"]["message"]
    assert "2206812345" in d3["front_matter_check"]["message"]


def test_export_docx_contains_full_9_parts_with_custom_front_matter_and_headings(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="export.9bagian@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=30,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_project(api_client, headers, campus_code="ugm")

    # 1. Save custom Cover & Kata Pengantar
    custom_kp = (
        "<p>Puji syukur yang mendalam penulis sampaikan karena naskah skripsi tentang adopsi QRIS UMKM "
        "di kawasan Malioboro ini dapat dirampungkan dengan lancar.</p>"
        "<p>Penghargaan setinggi-tingginya penulis haturkan kepada Ibu Prof. Dr. Ratna Dewi atas bimbingan sabar.</p>"
    )
    patch_res = api_client.patch(
        f"/api/projects/{project_id}",
        headers=headers,
        json={
            "frontMatter": {
                "authorName": "Dimas Nugroho Putra",
                "studentId": "21/479901/EK/23555",
                "faculty": "Fakultas Ekonomika dan Bisnis",
                "university": "Universitas Gadjah Mada",
                "city": "Yogyakarta",
                "year": "2026",
                "advisor1": "Prof. Dr. Ratna Dewi, M.Si.",
                "advisor2": "Dr. Bagus Santoso, M.B.A.",
                "kataPengantarHtml": custom_kp,
            }
        },
    )
    assert patch_res.status_code == 200

    # 2. Fill Bab I through Bab V (Penutup)
    chapter_bodies = {
        1: "<h3>1.1 Latar Belakang Masalah</h3><p>Pertumbuhan transaksi digital QRIS mendorong efisiensi UMKM kuliner.</p>",
        2: "<h3>2.1 Landasan Teori</h3><p>Model penerimaan teknologi menjelaskan persepsi kemudahan dan kemanfaatan.</p>",
        3: "<h3>3.1 Pendekatan Penelitian</h3><p>Penelitian menggunakan survei kuantitatif terhadap pelaku usaha kuliner.</p>",
        4: "<h3>4.1 Hasil dan Pembahasan</h3><p>Mayoritas pelaku usaha mencatat kenaikan kecepatan layanan pembayaran.</p>",
        5: "<h3>5.1 Kesimpulan</h3><p>QRIS meningkatkan efisiensi transaksi harian.</p><h3>5.2 Saran</h3><p>Perlu pendampingan pencatatan keuangan.</p>",
    }
    for ch_num, html_val in chapter_bodies.items():
        r_ch = api_client.put(
            f"/api/projects/{project_id}/chapters/{ch_num}",
            headers=headers,
            json={"contentHtml": html_val},
        )
        assert r_ch.status_code == 200

    # 3. Save 1 verified reference for Daftar Pustaka
    r_ref = api_client.post(
        f"/api/projects/{project_id}/references",
        headers=headers,
        json={
            "doi": "10.33086/amj.v6i2.3028",
            "title": "Digital Payment Adoption Among Culinary SMEs",
            "authors": ["Santoso, B."],
            "year": 2024,
            "journalName": "Accounting and Management Journal",
            "citationApa7": "Santoso, B. (2024). Digital Payment Adoption Among Culinary SMEs. Accounting and Management Journal.",
        },
    )
    assert r_ref.status_code == 200

    # 4. Export full .docx (5 credits)
    exp_res = api_client.post(f"/api/projects/{project_id}/export-docx", headers=headers)
    assert exp_res.status_code == 200
    assert exp_res.headers["X-Credits-Debited"] == "5"
    assert exp_res.headers["X-Credits-Remaining"] == "25"

    with zipfile.ZipFile(io.BytesIO(exp_res.content)) as zf:
        doc_xml_str = zf.read("word/document.xml").decode("utf-8")
        settings_xml_str = zf.read("word/settings.xml").decode("utf-8")

    assert "updateFields" in settings_xml_str
    assert "TOC" in doc_xml_str

    root = ET.fromstring(doc_xml_str)
    full_text = " ".join(t.text for t in root.findall(".//w:t", W_NS) if t.text)

    # Verify all 9 parts + custom student front matter appear cleanly in word/document.xml
    for expected in (
        "Dimas Nugroho Putra",
        "21/479901/EK/23555",
        "FAKULTAS EKONOMIKA DAN BISNIS",
        "UNIVERSITAS GADJAH MADA",
        "YOGYAKARTA",
        "2026",
        "Prof. Dr. Ratna Dewi, M.Si.",
        "Dr. Bagus Santoso, M.B.A.",
        "KATA PENGANTAR",
        "kawasan Malioboro ini dapat dirampungkan dengan lancar",
        "Prof. Dr. Ratna Dewi atas bimbingan sabar",
        "Yogyakarta, 2026",
        "DAFTAR ISI",
        "BAB I PENDAHULUAN",
        "BAB II TINJAUAN PUSTAKA",
        "BAB III METODE PENELITIAN",
        "BAB IV HASIL DAN PEMBAHASAN",
        "BAB V PENUTUP",
        "5.1 Kesimpulan",
        "5.2 Saran",
        "DAFTAR PUSTAKA",
        "Digital Payment Adoption Among Culinary SMEs",
    ):
        assert expected in full_text, f"Missing expected text in exported .docx: {expected}"

    # Verify Heading 1 styles exist for KATA PENGANTAR, BAB I..V PENUTUP, and DAFTAR PUSTAKA so Word TOC picks them up
    heading1_texts: list[str] = []
    for p in root.findall(".//w:p", W_NS):
        p_style = p.find("./w:pPr/w:pStyle", W_NS)
        if p_style is not None and p_style.attrib.get(f"{{{W_NS['w']}}}val") == "Heading1":
            p_txt = "".join(t.text for t in p.findall(".//w:t", W_NS) if t.text).strip()
            heading1_texts.append(p_txt)

    for expected_h1 in (
        "KATA PENGANTAR",
        "BAB I PENDAHULUAN",
        "BAB II TINJAUAN PUSTAKA",
        "BAB III METODE PENELITIAN",
        "BAB IV HASIL DAN PEMBAHASAN",
        "BAB V PENUTUP",
        "DAFTAR PUSTAKA",
    ):
        assert expected_h1 in heading1_texts, f"Missing Heading1 for TOC: {expected_h1}; found={heading1_texts}"
