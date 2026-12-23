"""Comprehensive unit & API tests for Sprint H6.5 Studio Validator (0 credits) & honest gap markers."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import create_user_with_wallet, get_connection


def _create_project(api_client: TestClient, headers: dict[str, str], campus: str = "ugm") -> str:
    res = api_client.post(
        "/api/projects",
        headers=headers,
        json={
            "topic": "Pemanfaatan Pembayaran QRIS pada UMKM Kuliner",
            "major": "Manajemen Pemasaran",
            "degreeLevel": "S1",
            "researchObject": "UMKM Kuliner di Kota Bandung",
            "campusCode": campus,
            "citationStyle": "APA7",
        },
    )
    assert res.status_code == 201
    return res.json()["id"]


def test_validate_new_empty_project_costs_zero_credits_even_with_zero_balance(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="nol.kredit@kampus.ac.id",
        plan_code="free",
        initial_credits=0,
        daily_cap=0,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_project(api_client, headers)

    res = api_client.post(f"/api/projects/{project_id}/validate", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["project_id"] == project_id
    assert data["credits_debited"] == 0
    assert data["readiness_score"] < 35
    assert data["readiness_label"] == "Belum Siap"
    assert len(data["stages"]) == 5
    assert [s["stageNumber"] for s in data["stages"]] == [1, 2, 3, 4, 5]
    assert len(data["checks"]) == 5
    assert len(data["chapter_stats"]) == 5
    assert all(cs["assessment"] == "empty" for cs in data["chapter_stats"])
    assert data["gap_markers"] == []
    assert data["summary"]

    # Verify wallet remains untouched at 0
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 0
        assert wallet["daily_used"] == 0


def test_validate_detects_gap_markers_and_unmatched_citations(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="celah.uji@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=50,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_project(api_client, headers)

    # Save 1 real reference (Santoso, 2024)
    ref_res = api_client.post(
        f"/api/projects/{project_id}/references",
        headers=headers,
        json={
            "doi": "10.33086/amj.v6i2.3028",
            "title": "Digital Payment Adoption Among Culinary SMEs",
            "authors": ["Santoso, B."],
            "year": 2024,
            "journalName": "Accounting and Management Journal",
            "citationApa7": "Santoso, B. (2024). Digital Payment Adoption Among Culinary SMEs.",
            "inTextApa7": "(Santoso, 2024)",
        },
    )
    assert ref_res.status_code == 200

    # Put matched citation (Santoso, 2024), unmatched citation (Wijaya, 2023), and honest gap markers in Bab I & Bab IV
    bab1_text = (
        "Adopsi QRIS pada UMKM kuliner meningkat pesat menurut temuan terdahulu (Santoso, 2024). "
        "Namun kajian pembanding lain (Wijaya, 2023) menunjukkan kendala literasi pencatatan keuangan. "
        "Data wawancara awal masih perlu dilengkapi [PERLU_DATA_LAPANGAN] dan rujukan tambahan [PERLU_SITASI]."
    )
    up1 = api_client.put(
        f"/api/projects/{project_id}/chapters/1",
        headers=headers,
        json={"contentText": bab1_text, "contentHtml": f"<p>{bab1_text}</p>"},
    )
    assert up1.status_code == 200

    bab4_text = "Pembahasan hasil sementara [BELUM_TERSEDIA] menunggu rekap kuesioner responden lapangan."
    up4 = api_client.put(
        f"/api/projects/{project_id}/chapters/4",
        headers=headers,
        json={"contentText": bab4_text, "contentHtml": f"<p>{bab4_text}</p>"},
    )
    assert up4.status_code == 200

    res = api_client.post(f"/api/projects/{project_id}/validate", headers=headers)
    assert res.status_code == 200
    data = res.json()

    assert data["credits_debited"] == 0
    markers_found = {g["marker"] for g in data["gap_markers"]}
    assert "[PERLU_DATA_LAPANGAN]" in markers_found
    assert "[PERLU_SITASI]" in markers_found
    assert "[BELUM_TERSEDIA]" in markers_found

    # Matched citation Santoso should NOT be unmatched; Wijaya MUST be flagged
    assert "(Wijaya, 2023)" in data["unmatched_citations"]
    assert "(Santoso, 2024)" not in data["unmatched_citations"]

    # Stage 2 & Stage 4 should reflect attention
    stage_map = {s["stageNumber"]: s for s in data["stages"]}
    assert stage_map[2]["status"] == "attention"
    assert stage_map[4]["status"] == "attention"

    # Balance untouched at 50
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 50


def test_copilot_emits_honest_gap_markers_and_validator_detects_them(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="copilot.gap@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=30,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_project(api_client, headers)

    cop = api_client.post(
        f"/api/projects/{project_id}/chapters/1/copilot",
        headers=headers,
        json={
            "action": "draft_subchapter",
            "subchapterTitle": "1.1 Latar Belakang Masalah",
            "guidancePoints": "Pertumbuhan pembayaran QRIS pada UMKM kuliner Bandung",
        },
    )
    assert cop.status_code == 200
    cop_data = cop.json()
    assert "[PERLU_DATA_LAPANGAN]" in cop_data["suggestedText"]
    assert "[PERLU_SITASI]" in cop_data["suggestedText"]

    # Save copilot suggestion into Bab I and run validator (0 credits)
    save_res = api_client.put(
        f"/api/projects/{project_id}/chapters/1",
        headers=headers,
        json={
            "contentText": cop_data["suggestedText"],
            "contentHtml": cop_data["suggestedHtml"],
        },
    )
    assert save_res.status_code == 200

    val_res = api_client.post(f"/api/projects/{project_id}/validate", headers=headers)
    assert val_res.status_code == 200
    val_data = val_res.json()
    found_markers = {g["marker"] for g in val_data["gap_markers"]}
    assert "[PERLU_DATA_LAPANGAN]" in found_markers
    assert "[PERLU_SITASI]" in found_markers


def test_validate_complete_ready_project_reaches_siap_cetak(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="siap.cetak@kampus.ac.id",
        plan_code="pro_quarterly",
        initial_credits=100,
        daily_cap=100,
    )
    headers = {"X-User-Id": user_id}
    project_id = _create_project(api_client, headers, campus="ugm")

    # 1. Generate outline (5 credits)
    out = api_client.post(f"/api/projects/{project_id}/generate-outline", headers=headers, json={})
    assert out.status_code == 200

    # 2. Save 3 real journal references
    refs = [
        ("10.1000/qris.2024.01", "Adopsi QRIS UMKM Kuliner", ["Santoso, B."], 2024, "(Santoso, 2024)"),
        ("10.1000/qris.2023.02", "Promosi Media Sosial dan Omzet", ["Putri, A."], 2023, "(Putri, 2023)"),
        ("10.1000/qris.2022.03", "Perilaku Konsumen Digital", ["Hartono, D."], 2022, "(Hartono, 2022)"),
    ]
    for doi, title, authors, year, in_text in refs:
        r = api_client.post(
            f"/api/projects/{project_id}/references",
            headers=headers,
            json={
                "doi": doi,
                "title": title,
                "authors": authors,
                "year": year,
                "journalName": "Jurnal Ekonomi Terapan",
                "citationApa7": f"{authors[0]} ({year}). {title}. Jurnal Ekonomi Terapan.",
                "inTextApa7": in_text,
            },
        )
        assert r.status_code == 200

    # 3. Analyze sample spreadsheet for Bab IV (8 credits)
    sheet_res = api_client.post(
        f"/api/projects/{project_id}/spreadsheet/analyze",
        headers=headers,
        data={"sample_name": "umkm_qris"},
    )
    assert sheet_res.status_code == 200

    # 4. Fill all 5 chapters cleanly (> 40 words each, matched citations, 0 gap markers)
    base_paragraph = (
        "Penelitian mengenai pemanfaatan pembayaran QRIS dan promosi media sosial pada UMKM kuliner di Kota Bandung "
        "menunjukkan peningkatan efisiensi transaksi serta transparansi pencatatan usaha yang konsisten. "
        "Temuan ini selaras dengan kajian empiris sebelumnya (Santoso, 2024) dan diperkuat oleh hasil observasi "
        "pemasaran digital (Putri, 2023) serta perilaku konsumen nontunai (Hartono, 2022) pada sektor makanan dan minuman."
    )
    for ch_num in range(1, 6):
        html_body = (
            f"<table><tr><th>Variabel</th><th>Rata-rata</th></tr><tr><td>QRIS</td><td>4.20</td></tr></table><p>{base_paragraph}</p>"
            if ch_num == 4
            else f"<p>{base_paragraph}</p>"
        )
        up = api_client.put(
            f"/api/projects/{project_id}/chapters/{ch_num}",
            headers=headers,
            json={"contentText": base_paragraph, "contentHtml": html_body, "status": "completed"},
        )
        assert up.status_code == 200

    # 5. Validate -> 100/100 Siap Cetak, 0 credits debited
    val = api_client.post(f"/api/projects/{project_id}/validate", headers=headers)
    assert val.status_code == 200
    data = val.json()
    assert data["credits_debited"] == 0
    assert data["readiness_score"] == 100
    assert data["readiness_label"] == "Siap Cetak"
    assert data["gap_markers"] == []
    assert data["unmatched_citations"] == []
    assert data["has_spreadsheet_data"] is True
    assert all(c["status"] == "pass" for c in data["checks"])

    stage_map = {s["stageNumber"]: s for s in data["stages"]}
    assert stage_map[1]["status"] == "complete"
    assert stage_map[2]["status"] == "complete"
    assert stage_map[3]["status"] == "complete"
    assert stage_map[4]["status"] == "complete"


def test_validate_missing_project_returns_404(api_client: TestClient) -> None:
    res = api_client.post("/api/projects/proyek-tidak-ada/validate")
    assert res.status_code == 404
