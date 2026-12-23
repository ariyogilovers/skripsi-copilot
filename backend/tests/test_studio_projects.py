"""Tests for Skripsi Studio endpoints (/api/projects CRUD, outline generator, chapters, references)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.db import create_user_with_wallet, get_connection


def test_create_list_get_and_patch_studio_project(api_client: TestClient) -> None:
    create_res = api_client.post(
        "/api/projects",
        json={
            "topic": "Pemanfaatan Pembayaran QRIS dan Promosi Media Sosial terhadap Omzet",
            "major": "Manajemen Pemasaran",
            "degreeLevel": "S1",
            "researchObject": "UMKM Kuliner di Kota Bandung",
            "campusCode": "ugm",
            "citationStyle": "APA7",
        },
    )
    assert create_res.status_code == 201
    created = create_res.json()
    project_id = created["id"]

    assert created["degreeLevel"] == "S1"
    assert created["campusCode"] == "ugm"
    assert created["citationStyle"] == "APA7"
    assert created["progressPercent"] == 0
    assert created["referenceCount"] == 0
    assert len(created["chapters"]) == 5
    assert [c["chapterCode"] for c in created["chapters"]] == [
        "BAB I",
        "BAB II",
        "BAB III",
        "BAB IV",
        "BAB V",
    ]

    # List projects
    list_res = api_client.get("/api/projects")
    assert list_res.status_code == 200
    list_data = list_res.json()
    assert list_data["total"] == 1
    assert list_data["projects"][0]["id"] == project_id

    # Patch title, campus, citation style, status
    patch_res = api_client.patch(
        f"/api/projects/{project_id}",
        json={
            "title": "Pengaruh QRIS dan Media Sosial terhadap Omzet UMKM Kuliner Bandung",
            "campusCode": "ui",
            "citationStyle": "HARVARD",
            "status": "revising",
        },
    )
    assert patch_res.status_code == 200
    patched = patch_res.json()
    assert patched["title"] == "Pengaruh QRIS dan Media Sosial terhadap Omzet UMKM Kuliner Bandung"
    assert patched["campusCode"] == "ui"
    assert patched["citationStyle"] == "HARVARD"
    assert patched["status"] == "revising"

    # Detail fetch
    get_res = api_client.get(f"/api/projects/{project_id}")
    assert get_res.status_code == 200
    assert get_res.json()["id"] == project_id

    # Nonexistent project -> 404
    missing_res = api_client.get("/api/projects/tidak-ada-id")
    assert missing_res.status_code == 404


def test_generate_outline_deducts_five_credits_and_populates_chapters(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="studio.s2@kampus.ac.id",
        plan_code="pro_monthly",
        initial_credits=30,
        daily_cap=80,
    )
    headers = {"X-User-Id": user_id}

    create_res = api_client.post(
        "/api/projects",
        headers=headers,
        json={
            "topic": "Kepatuhan Diet dan Kontrol Gula Darah Pasien Diabetes Melitus Tipe 2",
            "major": "Ilmu Keperawatan",
            "degreeLevel": "KTI",
            "researchObject": "Puskesmas Kota Semarang",
            "campusCode": "undip",
            "citationStyle": "APA7",
        },
    )
    assert create_res.status_code == 201
    project_id = create_res.json()["id"]

    out_res = api_client.post(
        f"/api/projects/{project_id}/generate-outline",
        headers=headers,
        json={},
    )
    assert out_res.status_code == 200
    out_data = out_res.json()

    assert out_data["creditsDebited"] == 5
    assert out_data["creditsRemaining"] == 25
    assert out_data["providerUsed"] == "local_structured"
    assert "100% Karya Sendiri" in out_data["ethicsReminder"]

    project = out_data["project"]
    assert project["hasOutline"] is True
    assert project["outlinedChapters"] == 5
    assert project["progressPercent"] == 25
    assert len(project["outlineMeta"]["titleOptions"]) == 3
    assert len(project["outlineMeta"]["problemStatements"]) == 3
    assert len(project["outlineMeta"]["researchObjectives"]) == 3
    assert project["outlineMeta"]["methodologyRecommendation"]["approach"]

    for chapter in project["chapters"]:
        assert chapter["status"] == "outlined"
        assert len(chapter["outline"]["subchapters"]) >= 2
        assert chapter["outline"]["estimatedWords"] > 0

    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 25
        assert wallet["daily_used"] == 5


def test_generate_outline_returns_402_when_credits_insufficient(
    api_client: TestClient,
    temp_db_path: Path,
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="kredit.tipis@kampus.ac.id",
        plan_code="free",
        initial_credits=3,
        daily_cap=10,
    )
    headers = {"X-User-Id": user_id}

    create_res = api_client.post(
        "/api/projects",
        headers=headers,
        json={
            "topic": "Implementasi Sistem Deteksi Dini Banjir Berbasis IoT",
            "major": "Teknik Informatika",
            "degreeLevel": "S1",
            "researchObject": "DAS Ciliwung",
            "campusCode": "itb",
            "citationStyle": "IEEE",
        },
    )
    assert create_res.status_code == 201
    project_id = create_res.json()["id"]

    out_res = api_client.post(
        f"/api/projects/{project_id}/generate-outline",
        headers=headers,
        json={},
    )
    assert out_res.status_code == 402
    detail = out_res.json()["detail"]
    assert detail["code"] == "INSUFFICIENT_CREDITS"
    assert detail["requiredCredits"] == 5
    assert detail["currentBalance"] == 3
    assert detail["shortfallCredits"] == 2

    # Pastikan saldo tidak berubah
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 3


def test_update_chapter_computes_word_count_and_progress(api_client: TestClient) -> None:
    create_res = api_client.post(
        "/api/projects",
        json={
            "topic": "Efektivitas Pembelajaran Berbasis Proyek",
            "major": "Pendidikan Guru Sekolah Dasar",
            "degreeLevel": "S1",
            "researchObject": "SDN Sleman",
        },
    )
    project_id = create_res.json()["id"]

    sample_text = (
        "Pembelajaran berbasis proyek mendorong siswa memecahkan masalah nyata secara kolaboratif "
        "di kelas lima sekolah dasar."
    )
    put_res = api_client.put(
        f"/api/projects/{project_id}/chapters/1",
        json={
            "contentHtml": f"<p>{sample_text}</p>",
            "contentText": sample_text,
            "status": "drafting",
        },
    )
    assert put_res.status_code == 200
    data = put_res.json()
    assert data["chapter"]["chapterNumber"] == 1
    assert data["chapter"]["wordCount"] == 15
    assert data["chapter"]["status"] == "drafting"
    assert data["projectWordCount"] == 15
    assert data["progressPercent"] == 11  # round(55 / 5)

    # Invalid chapter number -> 400
    bad_res = api_client.put(
        f"/api/projects/{project_id}/chapters/6",
        json={"contentText": "tidak valid"},
    )
    assert bad_res.status_code == 400


def test_save_project_reference_is_idempotent_by_doi(api_client: TestClient) -> None:
    create_res = api_client.post(
        "/api/projects",
        json={
            "topic": "Analisis Pembayaran Digital UMKM",
            "major": "Manajemen",
            "degreeLevel": "S1",
            "researchObject": "UMKM Surabaya",
        },
    )
    project_id = create_res.json()["id"]

    ref_payload = {
        "doi": "https://doi.org/10.33086/amj.v6i2.3028",
        "title": "Digital Payment Adoption Among Culinary SMEs",
        "authors": ["Santoso, B.", "Wijaya, R."],
        "year": 2024,
        "journalName": "Accounting and Management Journal",
        "citationApa7": "Santoso, B., & Wijaya, R. (2024). Digital Payment Adoption Among Culinary SMEs. https://doi.org/10.33086/amj.v6i2.3028",
        "citationIeee": "[1] B. Santoso and R. Wijaya, 2024.",
        "citationHarvard": "Santoso, B. and Wijaya, R. (2024).",
        "inTextApa7": "(Santoso & Wijaya, 2024)",
    }

    first_res = api_client.post(f"/api/projects/{project_id}/references", json=ref_payload)
    assert first_res.status_code == 200
    first_data = first_res.json()
    assert first_data["alreadySaved"] is False
    assert first_data["totalReferences"] == 1
    assert first_data["reference"]["doi"] == "10.33086/amj.v6i2.3028"

    # Simpan DOI yang sama lagi -> idempoten, tidak duplikat
    second_res = api_client.post(f"/api/projects/{project_id}/references", json=ref_payload)
    assert second_res.status_code == 200
    second_data = second_res.json()
    assert second_data["alreadySaved"] is True
    assert second_data["totalReferences"] == 1

    # Cek di GET project detail
    detail_res = api_client.get(f"/api/projects/{project_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["referenceCount"] == 1
    assert len(detail_res.json()["references"]) == 1

    # DOI tidak valid -> 400
    bad_doi_res = api_client.post(
        f"/api/projects/{project_id}/references",
        json={"doi": "bukan-doi", "title": "Artikel Palsu"},
    )
    assert bad_doi_res.status_code == 400
