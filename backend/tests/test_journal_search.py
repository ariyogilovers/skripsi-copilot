"""Unit tests for LIVE journal search API, citation formats, and 0-result = 0-credit rule."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import create_user_with_wallet, get_connection
from app.routers import journals as journals_router
from app.schemas.models import JournalArticle
from app.services.journal_service import (
    ETHICS_REMINDER,
    build_citations,
    normalize_doi,
    reconstruct_openalex_abstract,
)


def _sample_verified_article(index: int = 1) -> JournalArticle:
    doi = f"10.1234/example.{index}"
    return JournalArticle(
        title="Pengaruh Pemasaran Digital dan QRIS terhadap Penjualan UMKM",
        authors=["Budi Santoso", "Ani Wijaya"],
        year=2024,
        journalName="Jurnal Manajemen Indonesia",
        doi=doi,
        doiUrl=f"https://doi.org/{doi}",
        openalexUrl=f"https://openalex.org/W10000{index}",
        citedByCount=14,
        abstractSnippet="Studi ini menganalisis peran pembayaran digital pada UMKM kuliner.",
        source="openalex",
        citations=build_citations(
            title="Pengaruh Pemasaran Digital dan QRIS terhadap Penjualan UMKM",
            authors=["Budi Santoso", "Ani Wijaya"],
            year=2024,
            journal_name="Jurnal Manajemen Indonesia",
            doi=doi,
            ieee_index=index,
        ),
    )


def test_normalize_doi_and_citation_generators() -> None:
    assert normalize_doi("https://doi.org/10.1016/j.jbusres.2023.114001") == "10.1016/j.jbusres.2023.114001"
    assert normalize_doi("doi:10.3390/su15010123.") == "10.3390/su15010123"
    assert normalize_doi("bukan-doi-palsu") is None
    assert normalize_doi("") is None

    cits = build_citations(
        title="Digital Payment Adoption in SMEs",
        authors=["Budi Santoso", "Ani Wijaya", "Citra Lestari"],
        year=2024,
        journal_name="Journal of Small Business",
        doi="10.1000/jsb.2024.01",
        ieee_index=2,
    )
    assert "Santoso, B., Wijaya, A., & Lestari, C. (2024)." in cits.apa7
    assert "https://doi.org/10.1000/jsb.2024.01" in cits.apa7
    assert cits.apa7InText == "(Santoso et al., 2024)"

    assert cits.ieee.startswith('[2] B. Santoso, A. Wijaya, and C. Lestari, "Digital Payment Adoption in SMEs,"')
    assert "doi: 10.1000/jsb.2024.01." in cits.ieee
    assert cits.ieeeInText == "[2]"

    assert "Santoso, B., Wijaya, A. and Lestari, C. (2024) 'Digital Payment Adoption in SMEs'" in cits.harvard
    assert "Available at: https://doi.org/10.1000/jsb.2024.01." in cits.harvard
    assert cits.harvardInText == "(Santoso et al., 2024)"

    abstract = reconstruct_openalex_abstract({"Digital": [0], "payment": [1], "helps": [2], "SMEs": [3]})
    assert abstract == "Digital payment helps SMEs"


def test_journal_search_deducts_2_credits_when_results_found(
    api_client: TestClient, temp_db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="riset@kampus.ac.id",
        plan_code="free",
        initial_credits=20,
        daily_cap=10,
    )
    monkeypatch.setattr(
        journals_router,
        "search_live_journals",
        lambda **_kwargs: [_sample_verified_article(1), _sample_verified_article(2)],
    )

    response = api_client.post(
        "/api/journals/search",
        json={"query": "digital payment SMEs", "limit": 5, "yearFrom": 2021, "style": "apa7", "userId": user_id},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["totalFound"] == 2
    assert payload["creditsDebited"] == 2
    assert payload["creditsRemaining"] == 18
    assert payload["ethicsReminder"] == ETHICS_REMINDER
    assert payload["emptyStateMessage"] is None
    assert len(payload["results"]) == 2
    assert payload["results"][0]["doiUrl"].startswith("https://doi.org/10.")

    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?", (user_id,)
        ).fetchone()
        assert wallet["balance"] == 18
        assert wallet["daily_used"] == 2


def test_journal_search_charges_zero_credits_when_no_results_found(
    api_client: TestClient, temp_db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="kosong@kampus.ac.id",
        plan_code="free",
        initial_credits=12,
        daily_cap=10,
    )
    monkeypatch.setattr(journals_router, "search_live_journals", lambda **_kwargs: [])

    response = api_client.post(
        "/api/journals/search",
        json={"query": "topik super langka xyz12345", "limit": 5, "style": "ieee", "userId": user_id},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["totalFound"] == 0
    assert payload["creditsDebited"] == 0
    assert payload["creditsRemaining"] == 12
    assert payload["emptyStateMessage"] is not None
    assert "0 kredit" in payload["emptyStateMessage"]
    assert payload["ethicsReminder"] == ETHICS_REMINDER

    # Pastikan saldo tidak terpotong & tidak ada transaksi debit di ledger
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?", (user_id,)
        ).fetchone()
        assert wallet["balance"] == 12
        assert wallet["daily_used"] == 0

        debit_count = conn.execute(
            "SELECT COUNT(*) FROM credit_ledger WHERE user_id = ? AND entry_type = 'debit'",
            (user_id,),
        ).fetchone()[0]
        assert debit_count == 0


def test_journal_search_rejects_when_credits_insufficient_without_calling_upstream(
    api_client: TestClient, temp_db_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    user_id, _ = create_user_with_wallet(
        db_path=temp_db_path,
        email="kredit1@kampus.ac.id",
        initial_credits=1,  # butuh 2 kredit
        daily_cap=10,
    )
    called = {"count": 0}

    def _fail_if_called(**_kwargs):
        called["count"] += 1
        return [_sample_verified_article(1)]

    monkeypatch.setattr(journals_router, "search_live_journals", _fail_if_called)

    response = api_client.post(
        "/api/journals/search",
        json={"query": "diabetes adherence", "userId": user_id},
    )
    assert response.status_code == 402
    assert response.json()["detail"]["code"] == "INSUFFICIENT_CREDITS"
    assert called["count"] == 0


def test_journal_search_rejects_empty_query(api_client: TestClient) -> None:
    response = api_client.post("/api/journals/search", json={"query": "   "})
    assert response.status_code == 400
    assert "kata kunci" in response.json()["detail"].lower()
