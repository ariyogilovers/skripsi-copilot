"""Credit & anti-boncos FUP rules router."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from app.config import get_settings, load_brand_config
from app.schemas.models import (
    CreditCheckRequest,
    CreditCheckResponse,
    CreditEstimateRequest,
    CreditEstimateResponse,
    CreditRulesResponse,
)
from app.services.credit_service import (
    InvalidQuantityError,
    UnknownFeatureError,
    build_credit_rules_response,
    calculate_feature_cost,
    evaluate_credit_guard,
)

router = APIRouter(prefix="/api/credits", tags=["credits"])


@router.get("/rules", response_model=CreditRulesResponse)
def get_credit_rules() -> CreditRulesResponse:
    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)
    return build_credit_rules_response(brand_config)


@router.post("/estimate", response_model=CreditEstimateResponse)
def estimate_feature_credits(payload: CreditEstimateRequest) -> CreditEstimateResponse:
    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)
    try:
        return calculate_feature_cost(
            brand_config=brand_config,
            feature_code=payload.featureCode,
            quantity=payload.quantity,
        )
    except (UnknownFeatureError, InvalidQuantityError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/check", response_model=CreditCheckResponse)
def check_credit_guard(payload: CreditCheckRequest) -> CreditCheckResponse:
    settings = get_settings()
    brand_config = load_brand_config(settings.brand_config_path)
    try:
        return evaluate_credit_guard(
            brand_config=brand_config,
            current_balance=payload.currentBalance,
            daily_used=payload.dailyUsed,
            daily_cap=payload.dailyCap,
            feature_code=payload.featureCode,
            quantity=payload.quantity,
        )
    except (UnknownFeatureError, InvalidQuantityError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
