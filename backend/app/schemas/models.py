"""Pydantic models for API payloads and brand/credit configuration."""

from __future__ import annotations

from typing import List, Optional

from pydantic import BaseModel, Field


class BrandInfo(BaseModel):
    name: str
    slug: str
    tagline: str
    shortDescription: str
    ethicsBadge: str
    supportEmail: str
    currency: str = "IDR"
    locale: str = "id-ID"


class PricingPlan(BaseModel):
    code: str
    name: str
    priceIdr: int = Field(ge=0)
    durationDays: int = Field(ge=1)
    billingLabel: str
    creditsQuota: int = Field(ge=0)
    dailyFairUseCap: int = Field(ge=0)
    maxDocxExports: int = Field(ge=0)
    badge: str = ""
    recommended: bool = False
    highlights: List[str] = Field(default_factory=list)


class CreditRule(BaseModel):
    featureCode: str
    label: str
    costCredits: int = Field(gt=0)
    unit: str
    requiresAi: bool
    maxInputChars: int = Field(gt=0)
    maxTurnsPerSession: Optional[int] = Field(default=None, gt=0)
    fupNote: str = ""


class CreditGuardrails(BaseModel):
    blockOnInsufficientCredits: bool = True
    allowNegativeBalance: bool = False
    enforceDailyFairUseCap: bool = True
    estimatedCostPerCreditIdr: int = Field(ge=0)
    maxConcurrentRequestsPerUser: int = Field(ge=1)


class BrandConfig(BaseModel):
    schemaVersion: str
    brand: BrandInfo
    pricingPlans: List[PricingPlan]
    creditRules: List[CreditRule]
    guardrails: CreditGuardrails


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str
    storage_mode: str
    tables_ready: int
    expected_tables: int
    tables: List[str]


class PlanQuotaSummary(BaseModel):
    planCode: str
    planName: str
    priceIdr: int
    durationDays: int
    creditsQuota: int
    dailyFairUseCap: int
    maxDocxExports: int


class CreditRulesResponse(BaseModel):
    brandName: str
    currency: str
    rules: List[CreditRule]
    planQuotas: List[PlanQuotaSummary]
    guardrails: CreditGuardrails


class CreditEstimateRequest(BaseModel):
    featureCode: str
    quantity: int = Field(default=1, ge=1, le=100)


class CreditEstimateResponse(BaseModel):
    featureCode: str
    label: str
    quantity: int
    unitCostCredits: int
    totalCostCredits: int
    requiresAi: bool
    estimatedApiCostIdr: int


class CreditCheckRequest(BaseModel):
    featureCode: str
    quantity: int = Field(default=1, ge=1, le=100)
    currentBalance: int = Field(ge=0)
    dailyUsed: int = Field(default=0, ge=0)
    dailyCap: int = Field(default=100, ge=0)


class CreditCheckResponse(BaseModel):
    allowed: bool
    reasonCode: str
    message: str
    featureCode: str
    requiredCredits: int
    currentBalance: int
    shortfallCredits: int
    remainingBalanceIfAllowed: int
    dailyUsed: int
    dailyCap: int
    dailyRemainingIfAllowed: int
