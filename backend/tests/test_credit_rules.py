"""Tests for /api/credits/rules, credit calculations, and anti-boncos CreditGuard."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.db import create_user_with_wallet, get_connection
from app.services.credit_service import (
    DailyFupExceededError,
    InsufficientCreditsError,
    UnknownFeatureError,
    calculate_feature_cost,
    consume_user_credits,
)


def test_credit_rules_endpoint_returns_all_eight_studio_and_core_features(api_client: TestClient) -> None:
    response = api_client.get("/api/credits/rules")
    assert response.status_code == 200

    payload = response.json()
    assert payload["brandName"] == "TuntasSkripsi"
    assert payload["guardrails"]["blockOnInsufficientCredits"] is True
    assert payload["guardrails"]["allowNegativeBalance"] is False

    rules_by_code = {rule["featureCode"]: rule for rule in payload["rules"]}
    expected_features = {
        "outline_generator",
        "chapter_copilot",
        "spreadsheet_analysis",
        "auto_format_docx",
        "journal_doi_search",
        "revision_lab",
        "auto_ppt_sidang",
        "defense_simulation",
    }
    assert set(rules_by_code.keys()) == expected_features
    assert rules_by_code["outline_generator"]["costCredits"] == 5
    assert rules_by_code["outline_generator"]["requiresAi"] is True
    assert rules_by_code["outline_generator"]["maxInputChars"] == 4000
    assert rules_by_code["chapter_copilot"]["costCredits"] == 6
    assert rules_by_code["chapter_copilot"]["requiresAi"] is True
    assert rules_by_code["chapter_copilot"]["maxInputChars"] == 12000
    assert rules_by_code["spreadsheet_analysis"]["costCredits"] == 8
    assert rules_by_code["spreadsheet_analysis"]["requiresAi"] is True
    assert rules_by_code["spreadsheet_analysis"]["maxInputChars"] == 50000
    assert rules_by_code["auto_format_docx"]["costCredits"] == 5
    assert rules_by_code["journal_doi_search"]["costCredits"] == 2
    assert rules_by_code["revision_lab"]["costCredits"] == 8
    assert rules_by_code["auto_ppt_sidang"]["costCredits"] == 10
    assert rules_by_code["defense_simulation"]["costCredits"] == 12


def test_credit_estimate_and_check_endpoints(api_client: TestClient) -> None:
    estimate_res = api_client.post(
        "/api/credits/estimate",
        json={"featureCode": "revision_lab", "quantity": 2},
    )
    assert estimate_res.status_code == 200
    est_data = estimate_res.json()
    assert est_data["totalCostCredits"] == 16
    assert est_data["requiresAi"] is True
    assert est_data["estimatedApiCostIdr"] == 16 * 120

    # Saldo cukup & FUP cukup -> diizinkan
    allowed_res = api_client.post(
        "/api/credits/check",
        json={
            "featureCode": "auto_format_docx",
            "quantity": 1,
            "currentBalance": 20,
            "dailyUsed": 0,
            "dailyCap": 10,
        },
    )
    assert allowed_res.status_code == 200
    allowed_data = allowed_res.json()
    assert allowed_data["allowed"] is True
    assert allowed_data["reasonCode"] == "OK"
    assert allowed_data["remainingBalanceIfAllowed"] == 15

    # Saldo kurang -> ditolak tegas
    denied_res = api_client.post(
        "/api/credits/check",
        json={
            "featureCode": "defense_simulation",
            "quantity": 1,
            "currentBalance": 5,
            "dailyUsed": 0,
            "dailyCap": 45,
        },
    )
    assert denied_res.status_code == 200
    denied_data = denied_res.json()
    assert denied_data["allowed"] is False
    assert denied_data["reasonCode"] == "INSUFFICIENT_CREDITS"
    assert denied_data["shortfallCredits"] == 7


def test_consume_credits_deducts_balance_and_writes_ledger(
    temp_db_path: Path, brand_config
) -> None:
    user_id, _wallet_id = create_user_with_wallet(
        db_path=temp_db_path,
        email="pro@kampus.ac.id",
        plan_code="kepepet_14d",
        initial_credits=30,
        daily_cap=25,
    )

    receipt = consume_user_credits(
        db_path=temp_db_path,
        brand_config=brand_config,
        user_id=user_id,
        feature_code="revision_lab",
        quantity=1,
        reference_id="rev-001",
    )
    assert receipt.credits_debited == 8
    assert receipt.balance_before == 30
    assert receipt.balance_after == 22
    assert receipt.daily_used_after == 8

    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used, total_spent FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 22
        assert wallet["daily_used"] == 8
        assert wallet["total_spent"] == 8

        debit_rows = conn.execute(
            "SELECT feature_code, amount, balance_after FROM credit_ledger WHERE user_id = ? AND entry_type = 'debit'",
            (user_id,),
        ).fetchall()
        assert len(debit_rows) == 1
        assert debit_rows[0]["feature_code"] == "revision_lab"
        assert debit_rows[0]["amount"] == 8
        assert debit_rows[0]["balance_after"] == 22


def test_consume_credits_rejects_when_balance_insufficient_without_mutating_wallet(
    temp_db_path: Path, brand_config
) -> None:
    user_id, _wallet_id = create_user_with_wallet(
        db_path=temp_db_path,
        email="hemat@kampus.ac.id",
        plan_code="free",
        initial_credits=6,
        daily_cap=10,
    )

    with pytest.raises(InsufficientCreditsError) as exc_info:
        consume_user_credits(
            db_path=temp_db_path,
            brand_config=brand_config,
            user_id=user_id,
            feature_code="auto_ppt_sidang",  # butuh 10 kredit
            quantity=1,
        )

    assert exc_info.value.required_credits == 10
    assert exc_info.value.current_balance == 6
    assert exc_info.value.shortfall_credits == 4

    # Pastikan saldo tidak berubah dan tidak ada baris debit palsu
    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used, total_spent FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 6
        assert wallet["daily_used"] == 0
        assert wallet["total_spent"] == 0

        debit_count = conn.execute(
            "SELECT COUNT(*) FROM credit_ledger WHERE user_id = ? AND entry_type = 'debit'",
            (user_id,),
        ).fetchone()[0]
        assert debit_count == 0


def test_consume_credits_rejects_when_daily_fup_cap_exceeded(
    temp_db_path: Path, brand_config
) -> None:
    user_id, _wallet_id = create_user_with_wallet(
        db_path=temp_db_path,
        email="fup@kampus.ac.id",
        plan_code="free",
        initial_credits=20,
        daily_cap=10,
    )

    # Pemakaian pertama 8 kredit (sisa FUP hari ini tinggal 2)
    consume_user_credits(
        db_path=temp_db_path,
        brand_config=brand_config,
        user_id=user_id,
        feature_code="revision_lab",
        quantity=1,
    )

    # Pemakaian kedua 5 kredit -> saldo cukup (12), tapi FUP harian terlampaui (8 + 5 > 10)
    with pytest.raises(DailyFupExceededError):
        consume_user_credits(
            db_path=temp_db_path,
            brand_config=brand_config,
            user_id=user_id,
            feature_code="auto_format_docx",
            quantity=1,
        )

    with get_connection(temp_db_path) as conn:
        wallet = conn.execute(
            "SELECT balance, daily_used FROM credit_wallets WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        assert wallet["balance"] == 12
        assert wallet["daily_used"] == 8


def test_unknown_feature_raises_clear_error(brand_config) -> None:
    with pytest.raises(UnknownFeatureError):
        calculate_feature_cost(brand_config, "joki_skripsi_instan", quantity=1)
