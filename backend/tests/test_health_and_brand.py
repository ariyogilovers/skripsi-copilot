"""Tests for /api/health and /api/config/brand endpoints."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.db import EXPECTED_TABLES


def test_health_endpoint_reports_ok_and_ten_tables(api_client: TestClient) -> None:
    response = api_client.get("/api/health")
    assert response.status_code == 200

    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["storage_mode"] == "sqlite_local"
    assert payload["version"] == "0.1.0"
    assert payload["tables_ready"] == 10
    assert payload["expected_tables"] == 10
    assert set(payload["tables"]) == set(EXPECTED_TABLES)


def test_brand_config_endpoint_matches_single_source_of_truth(api_client: TestClient) -> None:
    response = api_client.get("/api/config/brand")
    assert response.status_code == 200

    payload = response.json()
    assert payload["brand"]["name"] == "TuntasSkripsi"
    assert "Bukan Joki" in payload["brand"]["tagline"]
    assert payload["brand"]["currency"] == "IDR"

    plans_by_code = {plan["code"]: plan for plan in payload["pricingPlans"]}
    assert set(plans_by_code.keys()) == {"free", "kepepet_14d", "pro_monthly", "pro_quarterly"}
    assert plans_by_code["free"]["priceIdr"] == 0
    assert plans_by_code["kepepet_14d"]["priceIdr"] == 29000
    assert plans_by_code["kepepet_14d"]["durationDays"] == 14
    assert plans_by_code["pro_monthly"]["priceIdr"] == 79000
    assert plans_by_code["pro_monthly"]["durationDays"] == 30
    assert plans_by_code["pro_quarterly"]["priceIdr"] == 179000
    assert plans_by_code["pro_quarterly"]["durationDays"] == 90
    assert plans_by_code["pro_quarterly"]["creditsQuota"] == 900

    for plan in payload["pricingPlans"]:
        assert plan["creditsQuota"] > 0
        assert plan["dailyFairUseCap"] > 0
