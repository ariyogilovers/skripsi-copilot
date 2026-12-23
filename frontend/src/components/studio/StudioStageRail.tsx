"use client";

import { ProjectValidationResult, StageStatus, StageValidationItem } from "./types";

export interface StageDefinition {
  stageNumber: number;
  stageKey: string;
  shortLabel: string;
  title: string;
  description: string;
}

export const STUDIO_STAGES: StageDefinition[] = [
  {
    stageNumber: 1,
    stageKey: "ide_judul",
    shortLabel: "1. Judul",
    title: "Judul & Kerangka",
    description: "Topik, 3 opsi judul, rumusan masalah & peta Bab I–V",
  },
  {
    stageNumber: 2,
    stageKey: "bank_pustaka",
    shortLabel: "2. Pustaka",
    title: "Bank Pustaka (Jurnal Asli)",
    description: "Cari & kunci jurnal ilmiah resmi + impor draf Word",
  },
  {
    stageNumber: 3,
    stageKey: "data_bab4",
    shortLabel: "3. Data",
    title: "Data & Analisis Bab IV",
    description: "Olah Excel/CSV akurat & sisip tabel ke Bab IV",
  },
  {
    stageNumber: 4,
    stageKey: "draf_bab",
    shortLabel: "4. Naskah",
    title: "Susun & Tinjau Draf Utuh",
    description: "Cover, Kata Pengantar, Daftar Isi, Bab I–V (Penutup) & Daftar Pustaka",
  },
  {
    stageNumber: 5,
    stageKey: "review_cetak",
    shortLabel: "5. Cetak",
    title: "Cek Mutu & Cetak Final",
    description: "Cek kelengkapan 9 bagian naskah gratis & unduh Word rapi kampus",
  },
];

interface StudioStageRailProps {
  activeStage: number;
  onStageChange: (stageNumber: number) => void;
  validation: ProjectValidationResult | null;
  isValidating?: boolean;
  onRefreshValidation?: () => void;
}

const DEFAULT_STAGE_LABELS: Record<StageStatus, string> = {
  complete: "Selesai",
  in_progress: "Sedang Dikerjakan",
  attention: "Perlu Perhatian",
  pending: "Belum Mulai",
};

export default function StudioStageRail({
  activeStage,
  onStageChange,
  validation,
  isValidating = false,
  onRefreshValidation,
}: StudioStageRailProps) {
  const stageLookup = new Map<number, StageValidationItem>();
  if (validation?.stages) {
    for (const item of validation.stages) {
      stageLookup.set(item.stageNumber, item);
    }
  }

  const readinessScore = validation?.readiness_score ?? 0;
  const readinessLabel = validation?.readiness_label ?? "Belum Diperiksa";

  return (
    <aside className="npp-rail-shell" aria-label="Rel 5 Tahap Penyusunan Skripsi">
      {/* Ringkasan Kesiapan Mini di Atas Rel */}
      <div className="npp-rail-summary">
        <div className="npp-rail-kicker">
          <span className="npp-rail-spark" aria-hidden="true">
            &#9733;
          </span>
          <span>Alur 5 Tahap Konsep Skripsi</span>
        </div>

        <div className="npp-readiness-row">
          <div>
            <div className="npp-readiness-label">Kesiapan Naskah</div>
            <div className="npp-readiness-value">
              <strong>{readinessScore}</strong>
              <span>/100</span>
              <span className={`npp-readiness-pill npp-score-${readinessScore >= 85 ? "high" : readinessScore >= 65 ? "mid" : "low"}`}>
                {readinessLabel}
              </span>
            </div>
          </div>
          {onRefreshValidation && (
            <button
              type="button"
              className="npp-refresh-btn"
              disabled={isValidating}
              onClick={onRefreshValidation}
              title="Periksa ulang kelengkapan naskah secara gratis (0 kredit)"
            >
              {isValidating ? "Mengecek..." : "Cek Mutu"}
            </button>
          )}
        </div>

        <div className="npp-readiness-track" aria-hidden="true">
          <div
            className="npp-readiness-fill"
            style={{ width: `${Math.max(4, readinessScore)}%` }}
          />
        </div>
      </div>

      {/* Daftar 5 Tahap (Desktop Vertikal / Mobile Horizontal Stepper) */}
      <div className="npp-rail-list" role="tablist" aria-label="Daftar 5 Tahap Skripsi">
        {STUDIO_STAGES.map((stage) => {
          const live = stageLookup.get(stage.stageNumber);
          const status: StageStatus = live?.status ?? "pending";
          const isActive = activeStage === stage.stageNumber;

          let rowClass = "npp-stage-row";
          if (isActive) {
            rowClass += " npp-stage-active";
          } else if (status === "complete") {
            rowClass += " npp-stage-complete";
          } else if (status === "attention") {
            rowClass += " npp-stage-attention";
          } else if (status === "in_progress") {
            rowClass += " npp-stage-progress";
          } else {
            rowClass += " npp-stage-pending";
          }

          let glyph = String(stage.stageNumber);
          if (!isActive && status === "complete") glyph = "✓";
          else if (!isActive && status === "attention") glyph = "!";

          const statusText = live?.statusLabel ?? DEFAULT_STAGE_LABELS[status];
          const metricText = live?.metric || stage.description;

          return (
            <button
              key={stage.stageKey}
              type="button"
              role="tab"
              aria-selected={isActive}
              className={rowClass}
              onClick={() => onStageChange(stage.stageNumber)}
            >
              <span className="npp-stage-icon" aria-hidden="true">
                {glyph}
              </span>
              <span className="npp-stage-body">
                <span className="npp-stage-top">
                  <span className="npp-stage-title">
                    {stage.stageNumber}. {stage.title}
                  </span>
                </span>
                <span className="npp-stage-desc">{stage.description}</span>
                <span className="npp-stage-meta-row">
                  <span className={`npp-stage-badge npp-badge-${isActive ? "active" : status}`}>
                    {statusText}
                  </span>
                  {live?.metric && <span className="npp-stage-metric">{metricText}</span>}
                </span>
              </span>
            </button>
          );
        })}
      </div>

      <div className="npp-rail-footnote">
        Semua tahap dapat diklik maju-mundur kapan saja. Seluruh perubahan naskah Anda tersimpan
        otomatis.
      </div>
    </aside>
  );
}
