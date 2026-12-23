-- ============================================================================
-- TuntasSkripsi / Skripsi Copilot — Seed 10 Top Indonesian Campus Profiles
-- Migration: 002_seed_campus_profiles.sql
-- ============================================================================

INSERT INTO public.campus_profiles (slug, campus_name, degree_level, config_json, is_verified)
VALUES
(
  'ui',
  'Universitas Indonesia (UI)',
  'S1',
  '{"code":"ui","shortName":"UI","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":3.0,"left":4.0,"bottom":3.0,"right":3.0},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":1.5,"firstLineIndentCm":1.25,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"top_right","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Tugas Akhir UI: A4, margin 4-3-3-3 cm, Times New Roman 12 pt, spasi 1,5."}'::jsonb,
  TRUE
),
(
  'ugm',
  'Universitas Gadjah Mada (UGM)',
  'S1',
  '{"code":"ugm","shortName":"UGM","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":4.0,"left":4.0,"bottom":3.0,"right":3.0},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":2.0,"firstLineIndentCm":1.25,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"top_right","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Skripsi UGM: A4, margin 4-4-3-3 cm, Times New Roman 12 pt, spasi 2,0."}'::jsonb,
  TRUE
),
(
  'itb',
  'Institut Teknologi Bandung (ITB)',
  'S1',
  '{"code":"itb","shortName":"ITB","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":3.0,"left":4.0,"bottom":3.0,"right":3.0},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":1.5,"firstLineIndentCm":1.0,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"top_right","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Tugas Akhir ITB (mode A4 umum): margin 4-3-3-3 cm, Times New Roman 12 pt, spasi 1,5."}'::jsonb,
  TRUE
),
(
  'ipb',
  'IPB University (IPB)',
  'S1',
  '{"code":"ipb","shortName":"IPB","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":3.0,"left":3.0,"bottom":3.0,"right":3.0},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":1.5,"firstLineIndentCm":1.0,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"bottom_center","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Karya Ilmiah IPB (PPKI): A4, margin seragam 3 cm, Times New Roman 12 pt, spasi 1,5."}'::jsonb,
  TRUE
),
(
  'unair',
  'Universitas Airlangga (UNAIR)',
  'S1',
  '{"code":"unair","shortName":"UNAIR","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":4.0,"left":4.0,"bottom":3.0,"right":3.0},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":2.0,"firstLineIndentCm":1.25,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"top_right","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Skripsi UNAIR: A4, margin 4-4-3-3 cm, Times New Roman 12 pt, spasi 2,0."}'::jsonb,
  TRUE
),
(
  'undip',
  'Universitas Diponegoro (UNDIP)',
  'S1',
  '{"code":"undip","shortName":"UNDIP","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":4.0,"left":4.0,"bottom":3.0,"right":3.0},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":1.5,"firstLineIndentCm":1.25,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"top_right","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Tugas Akhir UNDIP: A4, margin 4-4-3-3 cm, Times New Roman 12 pt, spasi 1,5."}'::jsonb,
  TRUE
),
(
  'ub',
  'Universitas Brawijaya (UB)',
  'S1',
  '{"code":"ub","shortName":"UB","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":3.0,"left":4.0,"bottom":3.0,"right":3.0},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":1.5,"firstLineIndentCm":1.25,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"top_right","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Skripsi UB: A4, margin 4-3-3-3 cm, Times New Roman 12 pt, spasi 1,5."}'::jsonb,
  TRUE
),
(
  'unpad',
  'Universitas Padjadjaran (UNPAD)',
  'S1',
  '{"code":"unpad","shortName":"UNPAD","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":4.0,"left":4.0,"bottom":3.0,"right":3.0},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":2.0,"firstLineIndentCm":1.25,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"top_right","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Skripsi UNPAD: A4, margin 4-4-3-3 cm, Times New Roman 12 pt, spasi 2,0."}'::jsonb,
  TRUE
),
(
  'its',
  'Institut Teknologi Sepuluh Nopember (ITS)',
  'S1',
  '{"code":"its","shortName":"ITS","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":3.0,"left":3.5,"bottom":3.0,"right":2.5},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":1.5,"firstLineIndentCm":1.0,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"bottom_center","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Tugas Akhir ITS: A4, margin kiri 3,5 cm, kanan 2,5 cm, atas-bawah 3 cm, Times New Roman 12 pt, spasi 1,5."}'::jsonb,
  TRUE
),
(
  'ut',
  'Universitas Terbuka (UT)',
  'S1',
  '{"code":"ut","shortName":"UT","paperSize":"A4","paperWidthCm":21.0,"paperHeightCm":29.7,"marginsCm":{"top":3.0,"left":4.0,"bottom":3.0,"right":3.0},"fontName":"Times New Roman","fontSizePt":12,"headingSizePt":14,"lineSpacing":1.5,"firstLineIndentCm":1.25,"frontMatterPageNumber":{"format":"lowerRoman","position":"bottom_center"},"bodyPageNumber":{"format":"decimal","position":"top_right","firstPageChapterPosition":"bottom_center"},"guidelineNote":"Pedoman Karya Ilmiah (Karil) & TAP UT: A4, margin 4-3-3-3 cm, Times New Roman 12 pt, spasi 1,5."}'::jsonb,
  TRUE
)
ON CONFLICT (slug) DO UPDATE SET
  campus_name = EXCLUDED.campus_name,
  degree_level = EXCLUDED.degree_level,
  config_json = EXCLUDED.config_json,
  is_verified = EXCLUDED.is_verified,
  updated_at = NOW();
