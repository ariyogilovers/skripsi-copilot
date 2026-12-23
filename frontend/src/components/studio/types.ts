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
