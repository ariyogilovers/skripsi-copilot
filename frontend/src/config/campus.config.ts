import rawCampusConfig from "../../../config/campus_profiles.json";

export interface MarginConfig {
  top: number;
  left: number;
  bottom: number;
  right: number;
}

export interface PageNumberRule {
  format: string;
  position: string;
  firstPageChapterPosition?: string;
}

export interface CustomModeDefaults {
  paperSize: string;
  paperWidthCm: number;
  paperHeightCm: number;
  marginsCm: MarginConfig;
  fontName: string;
  fontSizePt: number;
  headingSizePt: number;
  lineSpacing: number;
  firstLineIndentCm: number;
  frontMatterPageNumber: PageNumberRule;
  bodyPageNumber: PageNumberRule;
}

export interface CustomConstraints {
  allowedFonts: string[];
  marginMinCm: number;
  marginMaxCm: number;
  fontSizeMinPt: number;
  fontSizeMaxPt: number;
  lineSpacingMin: number;
  lineSpacingMax: number;
}

export interface CampusProfile extends CustomModeDefaults {
  code: string;
  campusName: string;
  shortName: string;
  degreeLevel: string;
  guidelineNote: string;
}

export interface CampusProfilesConfig {
  schemaVersion: string;
  customModeDefaults: CustomModeDefaults;
  customConstraints: CustomConstraints;
  campuses: CampusProfile[];
}

export const campusProfilesConfig: CampusProfilesConfig =
  rawCampusConfig as CampusProfilesConfig;
