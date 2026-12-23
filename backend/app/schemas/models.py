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
    outlineGeneratorCost: int = 5
    chapterCopilotCost: int = 6
    revisionLabCost: int = 8
    spreadsheetAnalysisCost: int = 8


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


class ChapterSubchapterOutline(BaseModel):
    code: str
    title: str
    guidance: str


class ChapterOutlineData(BaseModel):
    summary: str = ""
    estimatedWords: int = 0
    subchapters: List[ChapterSubchapterOutline] = Field(default_factory=list)
    keyTips: List[str] = Field(default_factory=list)


class MethodologyRecommendation(BaseModel):
    approach: str = ""
    design: str = ""
    dataCollection: str = ""
    analysisTechnique: str = ""
    sampleGuidance: str = ""


class OutlineMeta(BaseModel):
    titleOptions: List[str] = Field(default_factory=list)
    problemStatements: List[str] = Field(default_factory=list)
    researchObjectives: List[str] = Field(default_factory=list)
    methodologyRecommendation: Optional[MethodologyRecommendation] = None
    providerUsed: str = ""
    ethicsReminder: str = ""
    generatedAt: Optional[str] = None


class ProjectCreateRequest(BaseModel):
    topic: str
    major: str
    degreeLevel: str = Field(default="S1")
    researchObject: str = Field(default="")
    campusCode: str = Field(default="ui")
    citationStyle: str = Field(default="APA7")
    title: Optional[str] = None
    userId: Optional[str] = None


class FrontMatterData(BaseModel):
    authorName: str = ""
    studentId: str = ""
    faculty: str = ""
    university: str = ""
    city: str = ""
    year: str = ""
    advisor1: str = ""
    advisor2: str = ""
    kataPengantarHtml: str = ""


class FrontMatterUpdate(BaseModel):
    authorName: Optional[str] = None
    studentId: Optional[str] = None
    faculty: Optional[str] = None
    university: Optional[str] = None
    city: Optional[str] = None
    year: Optional[str] = None
    advisor1: Optional[str] = None
    advisor2: Optional[str] = None
    kataPengantarHtml: Optional[str] = None


class ProjectUpdateRequest(BaseModel):
    title: Optional[str] = None
    topic: Optional[str] = None
    major: Optional[str] = None
    researchObject: Optional[str] = None
    degreeLevel: Optional[str] = None
    campusCode: Optional[str] = None
    citationStyle: Optional[str] = None
    status: Optional[str] = None
    frontMatter: Optional[FrontMatterUpdate] = None


class OutlineGenerateRequest(BaseModel):
    topic: Optional[str] = None
    major: Optional[str] = None
    researchObject: Optional[str] = None
    degreeLevel: Optional[str] = None
    userId: Optional[str] = None


class ChapterUpdateRequest(BaseModel):
    title: Optional[str] = None
    contentHtml: Optional[str] = None
    contentText: Optional[str] = None
    status: Optional[str] = None


class ProjectReferenceCreateRequest(BaseModel):
    doi: str
    doiUrl: Optional[str] = None
    title: str
    authors: List[str] = Field(default_factory=list)
    year: Optional[int] = Field(default=None, ge=1800, le=2100)
    journalName: str = Field(default="")
    citationApa7: str = Field(default="")
    citationIeee: str = Field(default="")
    citationHarvard: str = Field(default="")
    inTextApa7: str = Field(default="")


class ProjectChapterResponse(BaseModel):
    id: str
    projectId: str
    chapterNumber: int
    chapterCode: str
    title: str
    outline: ChapterOutlineData
    contentHtml: str
    contentText: str
    wordCount: int
    status: str
    aiNotes: List[dict] = Field(default_factory=list)
    updatedAt: str
    createdAt: str


class ProjectReferenceResponse(BaseModel):
    id: str
    projectId: str
    doi: str
    doiUrl: str
    title: str
    authors: List[str]
    year: Optional[int] = None
    journalName: str
    citationApa7: str
    citationIeee: str
    citationHarvard: str
    inTextApa7: str
    createdAt: str


class ProjectSummaryResponse(BaseModel):
    id: str
    userId: str
    title: str
    topic: str
    major: str
    researchObject: str
    degreeLevel: str
    campusCode: str
    citationStyle: str
    status: str
    wordCount: int
    progressPercent: int
    outlinedChapters: int
    completedChapters: int
    referenceCount: int
    hasOutline: bool
    createdAt: str
    updatedAt: str


class ProjectListResponse(BaseModel):
    total: int
    projects: List[ProjectSummaryResponse]


class ProjectDetailResponse(ProjectSummaryResponse):
    outlineMeta: OutlineMeta
    frontMatter: FrontMatterData = Field(default_factory=FrontMatterData)
    chapters: List[ProjectChapterResponse]
    references: List[ProjectReferenceResponse]


class OutlineGenerateResponse(BaseModel):
    project: ProjectDetailResponse
    creditsDebited: int
    creditsRemaining: int
    providerUsed: str
    ethicsReminder: str


class ChapterUpdateResponse(BaseModel):
    chapter: ProjectChapterResponse
    projectWordCount: int
    progressPercent: int


class ReferenceSaveResponse(BaseModel):
    reference: ProjectReferenceResponse
    alreadySaved: bool
    totalReferences: int


class ChapterCopilotRequest(BaseModel):
    action: str = Field(default="draft_subchapter")
    subchapterTitle: Optional[str] = None
    guidancePoints: str = Field(default="")
    currentText: Optional[str] = None
    userId: Optional[str] = None


class ChapterCopilotResponse(BaseModel):
    chapterNumber: int
    action: str
    subchapterTitle: str
    suggestedHtml: str
    suggestedText: str
    rationale: str
    creditsDebited: int
    creditsRemaining: int
    providerUsed: str
    ethicsReminder: str


class ChapterReviseRequest(BaseModel):
    sourceText: Optional[str] = None
    advisorNotes: str = Field(default="")
    mode: str = Field(default="answer_advisor")
    userId: Optional[str] = None


class RevisionBlock(BaseModel):
    id: str
    before: str
    after: str
    reason: str


class ChapterReviseResponse(BaseModel):
    chapterNumber: int
    mode: str
    blocks: List[RevisionBlock]
    creditsDebited: int
    creditsRemaining: int
    providerUsed: str
    ethicsReminder: str


class ChapterImportDocxResponse(BaseModel):
    chapter: ProjectChapterResponse
    projectWordCount: int
    progressPercent: int
    importedParagraphs: int
    fileName: str
    creditsDebited: int = 0


class ReferenceDeleteResponse(BaseModel):
    deletedId: str
    totalReferences: int


class FrequencyItem(BaseModel):
    value: str
    numeric_value: float
    count: int
    percent: float


class NumericColumnSummary(BaseModel):
    column: str
    label: str
    n: int
    mean: float
    std_dev: float
    min: float
    max: float
    median: float
    is_discrete: bool = False
    frequency_distribution: List[FrequencyItem] = Field(default_factory=list)


class CorrelationItem(BaseModel):
    var_x: str
    var_y: str
    var_x_label: str
    var_y_label: str
    n: int
    r: float
    direction: str
    strength: str
    interpretation: str


class SpreadsheetAnalyzeResponse(BaseModel):
    document_id: str
    file_name: str
    is_sample: bool = False
    sample_label: str = ""
    total_rows: int
    columns: List[str]
    numeric_columns: List[str]
    preview_rows: List[dict]
    numeric_summary: List[NumericColumnSummary]
    correlations: List[CorrelationItem]
    table_html: str
    narrative_html: str
    narrative_text: str
    ethical_notice: str
    provider_used: str
    credits_debited: int
    credits_remaining: int


class StageValidationItem(BaseModel):
    stageNumber: int
    stageKey: str
    title: str
    status: str  # complete | in_progress | attention | pending
    statusLabel: str
    metric: str


class ValidationCheckItem(BaseModel):
    code: str
    title: str
    status: str  # pass | warn | missing
    statusLabel: str
    message: str
    actionHint: str
    targetStage: int


class GapMarkerItem(BaseModel):
    chapterNumber: int
    chapterCode: str
    marker: str
    excerpt: str
    suggestion: str


class ChapterWordStat(BaseModel):
    chapterNumber: int
    chapterCode: str
    title: str
    wordCount: int
    status: str
    assessment: str  # empty | short | adequate


class ProjectValidationResponse(BaseModel):
    project_id: str
    readiness_score: int = Field(ge=0, le=100)
    readiness_label: str
    credits_debited: int = 0
    stages: List[StageValidationItem]
    checks: List[ValidationCheckItem]
    front_matter_check: Optional[ValidationCheckItem] = None
    front_matter_ready: bool = False
    front_matter_missing_fields: List[str] = Field(default_factory=list)
    gap_markers: List[GapMarkerItem]
    chapter_stats: List[ChapterWordStat]
    unmatched_citations: List[str] = Field(default_factory=list)
    has_spreadsheet_data: bool = False
    has_exported_docx: bool = False
    summary: str
