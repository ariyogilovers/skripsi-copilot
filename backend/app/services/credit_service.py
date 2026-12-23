"""Anti-boncos credit & FUP rules service and transactional credit guard."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from pathlib import Path

from app.db import get_connection, utc_now_iso
from app.schemas.models import (
    BrandConfig,
    CreditCheckResponse,
    CreditEstimateResponse,
    CreditRule,
    CreditRulesResponse,
    PlanQuotaSummary,
)


class CreditError(Exception):
    """Base error for credit operations."""


class UnknownFeatureError(CreditError):
    """Raised when a feature code is not configured in brand.config.json."""


class InvalidQuantityError(CreditError):
    """Raised when requested action quantity is less than 1."""


class WalletNotFoundError(CreditError):
    """Raised when a user does not have a credit wallet."""


class InsufficientCreditsError(CreditError):
    """Raised when user balance is below required feature credit cost."""

    def __init__(
        self,
        feature_code: str,
        required_credits: int,
        current_balance: int,
    ) -> None:
        self.feature_code = feature_code
        self.required_credits = required_credits
        self.current_balance = current_balance
        self.shortfall_credits = max(0, required_credits - current_balance)
        super().__init__(
            f"Saldo kredit tidak cukup untuk fitur '{feature_code}': "
            f"butuh {required_credits} kredit, saldo saat ini {current_balance} kredit "
            f"(kurang {self.shortfall_credits} kredit)."
        )


class DailyFupExceededError(CreditError):
    """Raised when action exceeds user's daily Fair Usage Policy (FUP) cap."""

    def __init__(
        self,
        feature_code: str,
        required_credits: int,
        daily_used: int,
        daily_cap: int,
    ) -> None:
        self.feature_code = feature_code
        self.required_credits = required_credits
        self.daily_used = daily_used
        self.daily_cap = daily_cap
        super().__init__(
            f"Batas pemakaian wajar harian (FUP) tercapai untuk '{feature_code}': "
            f"terpakai {daily_used}/{daily_cap} kredit hari ini, butuh {required_credits} kredit."
        )


@dataclass(frozen=True)
class DebitReceipt:
    ledger_id: str
    user_id: str
    wallet_id: str
    feature_code: str
    credits_debited: int
    balance_before: int
    balance_after: int
    daily_used_after: int
    estimated_api_cost_idr: int


def get_feature_rule(brand_config: BrandConfig, feature_code: str) -> CreditRule:
    for rule in brand_config.creditRules:
        if rule.featureCode == feature_code:
            return rule
    raise UnknownFeatureError(f"Fitur '{feature_code}' tidak terdaftar di aturan kredit.")


def build_credit_rules_response(brand_config: BrandConfig) -> CreditRulesResponse:
    plan_quotas = [
        PlanQuotaSummary(
            planCode=plan.code,
            planName=plan.name,
            priceIdr=plan.priceIdr,
            durationDays=plan.durationDays,
            creditsQuota=plan.creditsQuota,
            dailyFairUseCap=plan.dailyFairUseCap,
            maxDocxExports=plan.maxDocxExports,
        )
        for plan in brand_config.pricingPlans
    ]
    return CreditRulesResponse(
        brandName=brand_config.brand.name,
        currency=brand_config.brand.currency,
        rules=brand_config.creditRules,
        planQuotas=plan_quotas,
        guardrails=brand_config.guardrails,
    )


def calculate_feature_cost(
    brand_config: BrandConfig,
    feature_code: str,
    quantity: int = 1,
) -> CreditEstimateResponse:
    if quantity < 1:
        raise InvalidQuantityError("Jumlah aksi (quantity) minimal 1.")

    rule = get_feature_rule(brand_config, feature_code)
    total_cost = rule.costCredits * quantity
    estimated_api_cost = (
        total_cost * brand_config.guardrails.estimatedCostPerCreditIdr
        if rule.requiresAi
        else 0
    )
    return CreditEstimateResponse(
        featureCode=rule.featureCode,
        label=rule.label,
        quantity=quantity,
        unitCostCredits=rule.costCredits,
        totalCostCredits=total_cost,
        requiresAi=rule.requiresAi,
        estimatedApiCostIdr=estimated_api_cost,
    )


def evaluate_credit_guard(
    brand_config: BrandConfig,
    current_balance: int,
    daily_used: int,
    daily_cap: int,
    feature_code: str,
    quantity: int = 1,
) -> CreditCheckResponse:
    estimate = calculate_feature_cost(brand_config, feature_code, quantity=quantity)
    required = estimate.totalCostCredits

    if brand_config.guardrails.blockOnInsufficientCredits and current_balance < required:
        shortfall = required - current_balance
        return CreditCheckResponse(
            allowed=False,
            reasonCode="INSUFFICIENT_CREDITS",
            message=(
                f"Saldo kredit tidak mencukupi untuk {estimate.label}. "
                f"Butuh {required} kredit, saldo kamu {current_balance} kredit (kurang {shortfall} kredit)."
            ),
            featureCode=estimate.featureCode,
            requiredCredits=required,
            currentBalance=current_balance,
            shortfallCredits=shortfall,
            remainingBalanceIfAllowed=current_balance,
            dailyUsed=daily_used,
            dailyCap=daily_cap,
            dailyRemainingIfAllowed=max(0, daily_cap - daily_used),
        )

    if brand_config.guardrails.enforceDailyFairUseCap and (daily_used + required) > daily_cap:
        return CreditCheckResponse(
            allowed=False,
            reasonCode="DAILY_FUP_EXCEEDED",
            message=(
                f"Batas pemakaian wajar harian (FUP) tercapai untuk {estimate.label}. "
                f"Pemakaian hari ini {daily_used}/{daily_cap} kredit; aksi ini butuh {required} kredit."
            ),
            featureCode=estimate.featureCode,
            requiredCredits=required,
            currentBalance=current_balance,
            shortfallCredits=0,
            remainingBalanceIfAllowed=current_balance,
            dailyUsed=daily_used,
            dailyCap=daily_cap,
            dailyRemainingIfAllowed=max(0, daily_cap - daily_used),
        )

    remaining_balance = current_balance - required
    daily_remaining = max(0, daily_cap - (daily_used + required))
    return CreditCheckResponse(
        allowed=True,
        reasonCode="OK",
        message=f"Aksi {estimate.label} diizinkan ({required} kredit akan digunakan).",
        featureCode=estimate.featureCode,
        requiredCredits=required,
        currentBalance=current_balance,
        shortfallCredits=0,
        remainingBalanceIfAllowed=remaining_balance,
        dailyUsed=daily_used,
        dailyCap=daily_cap,
        dailyRemainingIfAllowed=daily_remaining,
    )


def consume_user_credits(
    db_path: Path,
    brand_config: BrandConfig,
    user_id: str,
    feature_code: str,
    quantity: int = 1,
    reference_id: str | None = None,
    description: str = "",
) -> DebitReceipt:
    """Atomically verify balance & daily FUP, then debit credits and write ledger."""
    estimate = calculate_feature_cost(brand_config, feature_code, quantity=quantity)
    required = estimate.totalCostCredits

    with get_connection(db_path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        wallet = conn.execute(
            """
            SELECT id, user_id, balance, daily_used, daily_cap, total_spent
            FROM credit_wallets
            WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()

        if wallet is None:
            conn.rollback()
            raise WalletNotFoundError(f"Dompet kredit tidak ditemukan untuk user_id '{user_id}'.")

        balance_before = int(wallet["balance"])
        daily_used_before = int(wallet["daily_used"])
        daily_cap = int(wallet["daily_cap"])
        total_spent_before = int(wallet["total_spent"])

        if brand_config.guardrails.blockOnInsufficientCredits and balance_before < required:
            conn.rollback()
            raise InsufficientCreditsError(
                feature_code=feature_code,
                required_credits=required,
                current_balance=balance_before,
            )

        if brand_config.guardrails.enforceDailyFairUseCap and (daily_used_before + required) > daily_cap:
            conn.rollback()
            raise DailyFupExceededError(
                feature_code=feature_code,
                required_credits=required,
                daily_used=daily_used_before,
                daily_cap=daily_cap,
            )

        balance_after = balance_before - required
        daily_used_after = daily_used_before + required
        total_spent_after = total_spent_before + required
        now = utc_now_iso()
        ledger_id = str(uuid.uuid4())

        conn.execute(
            """
            UPDATE credit_wallets
            SET balance = ?, daily_used = ?, total_spent = ?, updated_at = ?
            WHERE id = ?
            """,
            (balance_after, daily_used_after, total_spent_after, now, wallet["id"]),
        )
        conn.execute(
            """
            INSERT INTO credit_ledger (
                id, wallet_id, user_id, entry_type, feature_code, amount,
                balance_after, estimated_api_cost_idr, reference_id, description, created_at
            )
            VALUES (?, ?, ?, 'debit', ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                ledger_id,
                wallet["id"],
                user_id,
                estimate.featureCode,
                required,
                balance_after,
                estimate.estimatedApiCostIdr,
                reference_id,
                description or f"Pemakaian fitur {estimate.label} x{quantity}",
                now,
            ),
        )
        conn.commit()

    return DebitReceipt(
        ledger_id=ledger_id,
        user_id=user_id,
        wallet_id=str(wallet["id"]),
        feature_code=estimate.featureCode,
        credits_debited=required,
        balance_before=balance_before,
        balance_after=balance_after,
        daily_used_after=daily_used_after,
        estimated_api_cost_idr=estimate.estimatedApiCostIdr,
    )
