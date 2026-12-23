export interface SubchapterItem {
  code: string;
  title: string;
  guidance: string;
}

export interface ChapterOutline {
  summary: string;
  estimatedWords: number;
  subchapters: SubchapterItem[];
  keyTips: string[];
}

export interface ProjectChapter {
  id: string;
  projectId: string;
  chapterNumber: number;
  chapterCode: string;
  title: string;
  outline: ChapterOutline;
  contentHtml: string;
  contentText: string;
  wordCount: number;
  status: string;
  updatedAt: string;
  createdAt: string;
}

export interface ProjectReference {
  id: string;
  projectId: string;
  doi: string;
  doiUrl: string;
  title: string;
  authors: string[];
  year: number | null;
  journalName: string;
  citationApa7: string;
  citationIeee: string;
  citationHarvard: string;
  inTextApa7: string;
  createdAt: string;
}

export interface MethodologyRec {
  approach: string;
  design: string;
  dataCollection: string;
  analysisTechnique: string;
  sampleGuidance: string;
}

export interface OutlineMeta {
  titleOptions: string[];
  problemStatements: string[];
  researchObjectives: string[];
  methodologyRecommendation: MethodologyRec | null;
  providerUsed: string;
  ethicsReminder: string;
  generatedAt: string | null;
}

export interface FrontMatterData {
  authorName: string;
  studentId: string;
  faculty: string;
  university: string;
  city: string;
  year: string;
  advisor1: string;
  advisor2: string;
  kataPengantarHtml: string;
}

export interface ProjectDetail {
  id: string;
  userId: string;
  title: string;
  topic: string;
  major: string;
  researchObject: string;
  degreeLevel: string;
  campusCode: string;
  citationStyle: string;
  status: string;
  wordCount: number;
  progressPercent: number;
  outlinedChapters: number;
  completedChapters: number;
  referenceCount: number;
  hasOutline: boolean;
  createdAt: string;
  updatedAt: string;
  outlineMeta: OutlineMeta;
  frontMatter?: FrontMatterData;
  chapters: ProjectChapter[];
  references: ProjectReference[];
}

export interface CopilotSuggestion {
  chapterNumber: number;
  action: string;
  subchapterTitle: string;
  suggestedHtml: string;
  suggestedText: string;
  rationale: string;
  creditsDebited: number;
  creditsRemaining: number;
  ethicsReminder: string;
}

export interface RevisionBlock {
  id: string;
  before: string;
  after: string;
  reason: string;
}

export interface JournalCitations {
  apa7: string;
  apa7InText: string;
  ieee: string;
  ieeeInText: string;
  harvard: string;
  harvardInText: string;
}

export interface JournalArticle {
  title: string;
  authors: string[];
  year: number | null;
  journalName: string;
  doi: string;
  doiUrl: string;
  openalexUrl: string | null;
  citedByCount: number;
  abstractSnippet: string | null;
  source: string;
  citations: JournalCitations;
}

export interface FrequencyItem {
  value: string;
  numeric_value: number;
  count: number;
  percent: number;
}

export interface NumericColumnSummary {
  column: string;
  label: string;
  n: number;
  mean: number;
  std_dev: number;
  min: number;
  max: number;
  median: number;
  is_discrete: boolean;
  frequency_distribution: FrequencyItem[];
}

export interface CorrelationItem {
  var_x: string;
  var_y: string;
  var_x_label: string;
  var_y_label: string;
  n: number;
  r: number;
  direction: string;
  strength: string;
  interpretation: string;
}

export interface SpreadsheetAnalysisResult {
  document_id: string;
  file_name: string;
  is_sample: boolean;
  sample_label: string;
  total_rows: number;
  columns: string[];
  numeric_columns: string[];
  preview_rows: Record<string, string>[];
  numeric_summary: NumericColumnSummary[];
  correlations: CorrelationItem[];
  table_html: string;
  narrative_html: string;
  narrative_text: string;
  ethical_notice: string;
  provider_used: string;
  credits_debited: number;
  credits_remaining: number;
}

export type StageStatus = "complete" | "in_progress" | "attention" | "pending";

export interface StageValidationItem {
  stageNumber: number;
  stageKey: string;
  title: string;
  status: StageStatus;
  statusLabel: string;
  metric: string;
}

export interface ValidationCheckItem {
  code: string;
  title: string;
  status: "pass" | "warn" | "missing";
  statusLabel: string;
  message: string;
  actionHint: string;
  targetStage: number;
}

export interface GapMarkerItem {
  chapterNumber: number;
  chapterCode: string;
  marker: string;
  excerpt: string;
  suggestion: string;
}

export interface ChapterWordStat {
  chapterNumber: number;
  chapterCode: string;
  title: string;
  wordCount: number;
  status: string;
  assessment: "empty" | "short" | "adequate";
}

export interface ProjectValidationResult {
  project_id: string;
  readiness_score: number;
  readiness_label: string;
  credits_debited: number;
  stages: StageValidationItem[];
  checks: ValidationCheckItem[];
  front_matter_check?: ValidationCheckItem | null;
  front_matter_ready?: boolean;
  front_matter_missing_fields?: string[];
  gap_markers: GapMarkerItem[];
  chapter_stats: ChapterWordStat[];
  unmatched_citations: string[];
  has_spreadsheet_data: boolean;
  has_exported_docx: boolean;
  summary: string;
}

export function extractFriendlyError(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object") return fallback;
  const detail = (data as { detail?: unknown }).detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (detail && typeof detail === "object") {
    const msg = (detail as { message?: unknown }).message;
    if (typeof msg === "string" && msg.trim()) return msg;
  }
  return fallback;
}
