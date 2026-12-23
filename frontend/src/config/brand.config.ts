import rawBrandConfig from "../../../config/brand.config.json";

export interface BrandInfo {
  name: string;
  slug: string;
  tagline: string;
  shortDescription: string;
  ethicsBadge: string;
  supportEmail: string;
  currency: string;
  locale: string;
}

export interface PricingPlan {
  code: string;
  name: string;
  priceIdr: number;
  durationDays: number;
  billingLabel: string;
  creditsQuota: number;
  dailyFairUseCap: number;
  maxDocxExports: number;
  badge: string;
  recommended: boolean;
  highlights: string[];
}

export interface CreditRule {
  featureCode: string;
  label: string;
  costCredits: number;
  unit: string;
  requiresAi: boolean;
  maxInputChars: number;
  maxTurnsPerSession?: number;
  fupNote: string;
}

export interface CreditGuardrails {
  blockOnInsufficientCredits: boolean;
  allowNegativeBalance: boolean;
  enforceDailyFairUseCap: boolean;
  estimatedCostPerCreditIdr: number;
  maxConcurrentRequestsPerUser: number;
}

export interface BrandConfig {
  schemaVersion: string;
  brand: BrandInfo;
  pricingPlans: PricingPlan[];
  creditRules: CreditRule[];
  guardrails: CreditGuardrails;
}

export const brandConfig: BrandConfig = rawBrandConfig as BrandConfig;

export function formatIdr(amount: number): string {
  if (amount <= 0) {
    return "Rp 0";
  }
  return new Intl.NumberFormat(brandConfig.brand.locale, {
    style: "currency",
    currency: brandConfig.brand.currency,
    maximumFractionDigits: 0,
  }).format(amount);
}
