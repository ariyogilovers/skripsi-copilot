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


class MarginConfig(BaseModel):
    top: float = Field(ge=1.5, le=6.0)
    left: float = Field(ge=1.5, le=6.0)
    bottom: float = Field(ge=1.5, le=6.0)
    right: float = Field(ge=1.5, le=6.0)


class PageNumberRule(BaseModel):
    format: str
    position: str
    firstPageChapterPosition: Optional[str] = None


class CustomModeDefaults(BaseModel):
    paperSize: str = "A4"
    paperWidthCm: float = 21.0
    paperHeightCm: float = 29.7
    marginsCm: MarginConfig
    fontName: str
    fontSizePt: int = Field(ge=10, le=14)
    headingSizePt: int = Field(ge=11, le=18)
    lineSpacing: float = Field(ge=1.0, le=2.5)
    firstLineIndentCm: float = Field(ge=0.0, le=2.5)
    frontMatterPageNumber: PageNumberRule
    bodyPageNumber: PageNumberRule


class CustomConstraints(BaseModel):
    allowedFonts: List[str]
    marginMinCm: float
    marginMaxCm: float
    fontSizeMinPt: int
    fontSizeMaxPt: int
    lineSpacingMin: float
    lineSpacingMax: float


class CampusProfile(CustomModeDefaults):
    code: str
    campusName: str
    shortName: str
    degreeLevel: str = "S1"
    guidelineNote: str = ""


class CampusProfilesConfig(BaseModel):
    schemaVersion: str
    customModeDefaults: CustomModeDefaults
    customConstraints: CustomConstraints
    campuses: List[CampusProfile]


class CampusesResponse(BaseModel):
    total: int
    campuses: List[CampusProfile]
    customModeDefaults: CustomModeDefaults
    customConstraints: CustomConstraints


class DemoWalletResponse(BaseModel):
    userId: str
    planCode: str
    balance: int
    dailyUsed: int
    dailyCap: int
    autoFormatCost: int
    journalSearchCost: int = 2


class JournalCitations(BaseModel):
    apa7: str
    apa7InText: str
    ieee: str
    ieeeInText: str
    harvard: str
    harvardInText: str


class JournalArticle(BaseModel):
    title: str
    authors: List[str]
    year: Optional[int] = None
    journalName: str
    doi: str
    doiUrl: str
    openalexUrl: Optional[str] = None
    citedByCount: int = 0
    abstractSnippet: Optional[str] = None
    source: str
    citations: JournalCitations


class JournalSearchRequest(BaseModel):
    query: str
    limit: int = Field(default=5, ge=1, le=10)
    yearFrom: Optional[int] = Field(default=None, ge=1900, le=2100)
    style: str = Field(default="apa7")
    sortBy: str = Field(default="relevance")
    userId: Optional[str] = None


class JournalSearchResponse(BaseModel):
    query: str
    style: str
    yearFrom: Optional[int] = None
    totalFound: int
    creditsDebited: int
    creditsRemaining: Optional[int] = None
    ethicsReminder: str
    emptyStateMessage: Optional[str] = None
    results: List[JournalArticle]
