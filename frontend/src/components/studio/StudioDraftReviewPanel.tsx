"use client";

import { useMemo, useState } from "react";
import { ProjectReference, RevisionBlock } from "./types";

export interface DraftReviewEvidence {
  references: ProjectReference[];
  hasSpreadsheetData: boolean;
  chapterLabel: string;
}

interface StudioDraftReviewPanelProps {
  mode: "copilot" | "revision";
  title: string;
  rationale: string;
  ethicsReminder: string;
  draftText?: string;
  revisionBlocks?: RevisionBlock[];
  evidence: DraftReviewEvidence;
  isRevising?: boolean;
  revisionCostCredits?: number;
  onUseToManuscript: (finalText: string, editedBlocks?: RevisionBlock[]) => void;
  onRequestRevisionWithNote: (note: string, sourceText: string) => Promise<void>;
  onIgnore: () => void;
}

type ReviewMiniTab = "draft" | "evidence" | "gaps" | "readiness";

const GAP_REGEX =
  /\[(?:PERLU_DATA_LAPANGAN|PERLU_SITASI|BELUM_TERSEDIA|PERLU_NAMA_LOKASI|PERLU_DATA|PERLU\s+DATA\s+LAPANGAN|PERLU\s+SITASI|Lengkapi\s+dengan[^\]]+|Tambahkan\s+[^\]]+|Kaitkan\s+dengan[^\]]+)\]/gi;

function extractGapsFromText(text: string): string[] {
  const matches = text.match(GAP_REGEX) || [];
  const unique: string[] = [];
  for (const m of matches) {
    if (!unique.includes(m)) unique.push(m);
  }
  return unique;
}

export default function StudioDraftReviewPanel({
  mode,
  title,
  rationale,
  ethicsReminder,
  draftText = "",
  revisionBlocks = [],
  evidence,
  isRevising = false,
  revisionCostCredits = 8,
  onUseToManuscript,
  onRequestRevisionWithNote,
  onIgnore,
}: StudioDraftReviewPanelProps) {
  const [miniTab, setMiniTab] = useState<ReviewMiniTab>("draft");
  const [verifiedChecked, setVerifiedChecked] = useState<boolean>(false);
  const [showCheckWarning, setShowCheckWarning] = useState<boolean>(false);

  // Optional inline editing before applying
  const [isEditingDraft, setIsEditingDraft] = useState<boolean>(false);
  const [editedDraft, setEditedDraft] = useState<string>(draftText);
  const [editedBlocks, setEditedBlocks] = useState<RevisionBlock[]>(revisionBlocks);

  // "Minta Revisi dengan Catatan" inline drawer
  const [revisionBoxOpen, setRevisionBoxOpen] = useState<boolean>(false);
  const [revisionNote, setRevisionNote] = useState<string>("");

  const combinedText = useMemo(() => {
    if (mode === "revision") {
      return editedBlocks.map((b) => b.after).join("\n\n");
    }
    return isEditingDraft ? editedDraft : draftText;
  }, [mode, editedBlocks, isEditingDraft, editedDraft, draftText]);

  const detectedGaps = useMemo(() => extractGapsFromText(combinedText), [combinedText]);

  const wordCount = useMemo(() => {
    const trimmed = combinedText.trim();
    return trimmed ? trimmed.split(/\s+/).length : 0;
  }, [combinedText]);

  function handlePrimaryUse() {
    if (!verifiedChecked) {
      setShowCheckWarning(true);
      return;
    }
    setShowCheckWarning(false);
    if (mode === "revision") {
      onUseToManuscript(combinedText, editedBlocks);
    } else {
      onUseToManuscript(isEditingDraft ? editedDraft : draftText);
    }
  }

  async function handleSubmitRevisionNote() {
    if (!revisionNote.trim()) return;
    await onRequestRevisionWithNote(revisionNote.trim(), combinedText);
    setRevisionNote("");
    setRevisionBoxOpen(false);
  }

  return (
    <section className="npp-review-card" aria-label="Panel Tinjau Bahan Draf">
      {/* Header Panel Tinjau ala Konsep NPP */}
      <div className="npp-review-head">
        <div className="npp-review-head-left">
          <div className="npp-review-icon" aria-hidden="true">
            &#9998;
          </div>
          <div>
            <div className="npp-review-title">Tinjau Bahan Draf Usulan</div>
            <div className="npp-review-sub">
              {title} &bull; {evidence.chapterLabel}
            </div>
          </div>
        </div>
        <span className="npp-review-pill">Menunggu Keputusan Penulis</span>
      </div>

      {/* 4 Tab Mini Navigasi Cepat */}
      <div className="npp-review-tabs" role="tablist" aria-label="Bagian Tinjauan Bahan">
        <button
          type="button"
          role="tab"
          aria-selected={miniTab === "draft"}
          className={`npp-review-tab ${miniTab === "draft" ? "npp-review-tab-active" : ""}`}
          onClick={() => setMiniTab("draft")}
        >
          Bahan Draf
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={miniTab === "evidence"}
          className={`npp-review-tab ${miniTab === "evidence" ? "npp-review-tab-active" : ""}`}
          onClick={() => setMiniTab("evidence")}
        >
          Bukti &amp; Sumber ({evidence.references.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={miniTab === "gaps"}
          className={`npp-review-tab ${miniTab === "gaps" ? "npp-review-tab-active" : ""}`}
          onClick={() => setMiniTab("gaps")}
        >
          Celah ({detectedGaps.length})
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={miniTab === "readiness"}
          className={`npp-review-tab ${miniTab === "readiness" ? "npp-review-tab-active" : ""}`}
          onClick={() => setMiniTab("readiness")}
        >
          Ringkasan
        </button>
      </div>

      {/* Isi Tab Aktif */}
      <div className="npp-review-body">
        {miniTab === "draft" && (
          <div className="npp-review-stack">
            <div className="npp-rationale-box">
              <strong>Kenapa Disarankan?</strong>
              <p>{rationale}</p>
            </div>

            {mode === "copilot" ? (
              <div>
                <div className="npp-mini-row">
                  <span className="npp-mini-label">Usulan Teks ({wordCount} kata)</span>
                  <button
                    type="button"
                    className="link-btn"
                    onClick={() => {
                      if (!isEditingDraft) setEditedDraft(draftText);
                      setIsEditingDraft((prev) => !prev);
                    }}
                  >
                    {isEditingDraft ? "Selesai Sunting Cepat" : "Sunting Cepat Sebelum Pakai"}
                  </button>
                </div>

                {isEditingDraft ? (
                  <textarea
                    rows={7}
                    className="npp-textarea"
                    value={editedDraft}
                    onChange={(e) => setEditedDraft(e.target.value)}
                  />
                ) : (
                  <div className="npp-draft-preview">{draftText}</div>
                )}
              </div>
            ) : (
              <div className="npp-review-stack">
                {editedBlocks.map((block, idx) => (
                  <div key={block.id} className="revision-diff-card">
                    <div className="studio-panel-head" style={{ marginBottom: 8 }}>
                      <span className="badge-soft">Paragraf {idx + 1}</span>
                    </div>
                    <div className="diff-before">
                      <div className="diff-label">Sebelum (Teks Asli Anda)</div>
                      <p>{block.before}</p>
                    </div>
                    <div className="diff-after">
                      <div className="diff-label">Sesudah (Bahan Usulan Perbaikan)</div>
                      <textarea
                        rows={4}
                        className="npp-textarea"
                        value={block.after}
                        onChange={(e) => {
                          const nextVal = e.target.value;
                          setEditedBlocks((prev) =>
                            prev.map((item) =>
                              item.id === block.id ? { ...item, after: nextVal } : item
                            )
                          );
                        }}
                      />
                    </div>
                    <div className="diff-reason">
                      <strong>Alasan Perbaikan:</strong> {block.reason}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {miniTab === "evidence" && (
          <div className="npp-review-stack">
            <div className="alert alert-info" style={{ fontSize: "0.84rem" }}>
              <strong>Verifikasi Sumber Wajib:</strong> Pastikan setiap klaim ilmiah dan angka di
              bahan draf benar-benar didukung oleh jurnal asli di Bank Pustaka serta data lapangan
              Anda.
            </div>

            <div className="npp-evidence-box">
              <div className="npp-mini-label">
                Jurnal Ilmiah Asli di Bank Pustaka ({evidence.references.length})
              </div>
              {evidence.references.length === 0 ? (
                <p className="npp-muted-sm">
                  Belum ada jurnal asli tersimpan di Bank Pustaka. Buka Tahap 2 untuk menambahkan
                  referensi resmi agar sitasi Anda terverifikasi.
                </p>
              ) : (
                <ul className="npp-evidence-list">
                  {evidence.references.slice(0, 6).map((ref) => (
                    <li key={ref.id} className="npp-evidence-item">
                      <div>
                        <strong>{ref.title}</strong>
                        <div className="npp-muted-sm">
                          {ref.authors.slice(0, 2).join(", ") || "Penulis tercatat"} (
                          {ref.year ?? "-"}) &bull; {ref.journalName || "Jurnal Terverifikasi"}
                        </div>
                      </div>
                      <a
                        href={ref.doiUrl}
                        target="_blank"
                        rel="noreferrer"
                        className="link-btn"
                        style={{ whiteSpace: "nowrap" }}
                      >
                        Buka Jurnal Asli &rarr;
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="npp-evidence-box">
              <div className="npp-mini-label">Status Data Penelitian Bab IV</div>
              <p className="npp-muted-sm">
                {evidence.hasSpreadsheetData
                  ? "Data spreadsheet / tabel Bab IV sudah tersedia di proyek ini. Pastikan angka yang Anda kutip konsisten 100% dengan tabel hasil hitung."
                  : "Belum ada file data Excel/CSV diolah pada Tahap 3. Jangan memasukkan angka statistik tanpa sumber data lapangan nyata."}
              </p>
            </div>
          </div>
        )}

        {miniTab === "gaps" && (
          <div className="npp-review-stack">
            <div className="alert alert-warn" style={{ fontSize: "0.83rem" }}>
              <strong>Kenapa ada penanda celah?</strong> Sistem sengaja{" "}
              <strong>tidak mengarang</strong> angka lapangan atau kutipan palsu. Tanda kuning di
              bawah membantu Anda melengkapi data asli penelitian Anda sendiri.
            </div>

            {detectedGaps.length === 0 ? (
              <div className="alert alert-success" style={{ fontSize: "0.84rem" }}>
                Tidak ditemukan penanda celah otomatis di bahan draf ini. Tetap periksa kesesuaian
                fakta lapangan dan kutipan Anda.
              </div>
            ) : (
              <ul className="npp-gap-list">
                {detectedGaps.map((marker) => (
                  <li key={marker} className="npp-gap-item">
                    <span className="npp-gap-chip">{marker}</span>
                    <span>
                      {marker.toUpperCase().includes("SITASI")
                        ? "Ganti penanda ini dengan kutipan jurnal ilmiah asli dari Bank Pustaka."
                        : "Ganti penanda ini dengan fakta observasi, wawancara, atau angka hasil data Anda."}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}

        {miniTab === "readiness" && (
          <div className="npp-review-stack">
            <div className="npp-summary-metrics">
              <div className="npp-metric-tile">
                <span>Panjang Bahan</span>
                <strong>{wordCount} kata</strong>
              </div>
              <div className="npp-metric-tile">
                <span>Jurnal Tertaut</span>
                <strong>{evidence.references.length} jurnal</strong>
              </div>
              <div className="npp-metric-tile">
                <span>Celah Perlu Diisi</span>
                <strong>{detectedGaps.length} titik</strong>
              </div>
            </div>
            <p className="ai-ethics-note">{ethicsReminder}</p>
          </div>
        )}
      </div>

      {/* Kotak Centang Wajib Verifikasi Penulis */}
      <div className="npp-verify-wrap">
        <label className="npp-verify-check">
          <input
            type="checkbox"
            checked={verifiedChecked}
            onChange={(e) => {
              setVerifiedChecked(e.target.checked);
              if (e.target.checked) setShowCheckWarning(false);
            }}
          />
          <span>
            <strong>Saya sudah memeriksa sumber &amp; isi bahan ini</strong> dan siap
            menyesuaikannya dengan fakta asli penelitian saya.
          </span>
        </label>
        {showCheckWarning && (
          <div className="npp-verify-warn">
            Centang kotak pemeriksaan sumber di atas terlebih dahulu sebelum memasukkan bahan ke
            naskah utama Anda.
          </div>
        )}
      </div>

      {/* 3 Tombol Tegas Kendali Penulis */}
      <div className="npp-cta-bar">
        <button
          type="button"
          className="btn npp-btn-use"
          onClick={handlePrimaryUse}
          disabled={isRevising}
        >
          Gunakan ke Naskah
        </button>
        <button
          type="button"
          className="btn npp-btn-revise"
          disabled={isRevising}
          onClick={() => setRevisionBoxOpen((prev) => !prev)}
        >
          Minta Revisi dengan Catatan
        </button>
        <button
          type="button"
          className="btn npp-btn-ignore"
          disabled={isRevising}
          onClick={onIgnore}
        >
          Abaikan
        </button>
      </div>

      {/* Kotak Catatan Revisi Lanjutan */}
      {revisionBoxOpen && (
        <div className="npp-revision-drawer">
          <label htmlFor="npp-inline-revision-note" className="npp-mini-label">
            Tulis catatan perbaikan Anda (atau tempel masukan dosen pembimbing):
          </label>
          <textarea
            id="npp-inline-revision-note"
            rows={3}
            className="npp-textarea"
            value={revisionNote}
            onChange={(e) => setRevisionNote(e.target.value)}
            placeholder='Contoh: "Buat bahasanya lebih ringkas dan tekankan keterkaitan dengan rumusan masalah Bab I."'
          />
          <div className="action-row" style={{ marginTop: 8 }}>
            <button
              type="button"
              className="btn btn-primary"
              disabled={isRevising || !revisionNote.trim()}
              onClick={handleSubmitRevisionNote}
            >
              {isRevising
                ? "Memproses revisi..."
                : `Kirim Catatan Revisi (${revisionCostCredits} Kredit)`}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              onClick={() => setRevisionBoxOpen(false)}
            >
              Batal
            </button>
          </div>
        </div>
      )}
    </section>
  );
}
