"use client";

import { FormEvent, useState } from "react";
import { getCreditRule } from "@/config/brand.config";
import {
  CopilotSuggestion,
  extractFriendlyError,
  JournalArticle,
  ProjectChapter,
  ProjectDetail,
  RevisionBlock,
} from "./types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8010";

type RightTab = "copilot" | "revise" | "journals";
type CopilotAction = "draft_subchapter" | "continue_paragraph" | "sharpen_argument";
type RevisionMode = "answer_advisor" | "academic_polish" | "concise_flow";

interface StudioAiPanelProps {
  project: ProjectDetail;
  chapter: ProjectChapter;
  getEditorPlainText: () => string;
  getEditorSelectedText: () => string;
  onInsertHtml: (html: string) => void;
  onReplaceText: (before: string, after: string) => void;
  onInsertCitation: (inTextCitation: string) => void;
  onReferenceSaved: () => Promise<void>;
  onBalanceChange: (nextBalance: number) => void;
  onToast: (kind: "success" | "error", text: string) => void;
}

const COPILOT_ACTIONS: { value: CopilotAction; label: string }[] = [
  { value: "draft_subchapter", label: "Susun Draf Awal Subbab" },
  { value: "continue_paragraph", label: "Lanjutkan Paragraf Saya" },
  { value: "sharpen_argument", label: "Pertajam Argumen & Alur" },
];

const ADVISOR_CHIPS = [
  "Bahasa masih kurang ilmiah",
  "Perjelas keterkaitan dengan rumusan masalah",
  "Terlalu panjang, tolong diringkas",
  "Alur antarparagraf belum nyambung",
];

const REVISION_MODES: { value: RevisionMode; label: string; desc: string }[] = [
  {
    value: "answer_advisor",
    label: "Jawab Catatan Dosen",
    desc: "Fokus menjawab langsung koreksi pembimbing.",
  },
  {
    value: "academic_polish",
    label: "Rapikan Bahasa Akademik",
    desc: "Haluskan diksi menjadi baku tanpa ubah data.",
  },
  {
    value: "concise_flow",
    label: "Ringkas & Pertajam Alur",
    desc: "Pangkas kalimat berulang & sambungkan gagasan.",
  },
];

export default function StudioAiPanel({
  project,
  chapter,
  getEditorPlainText,
  getEditorSelectedText,
  onInsertHtml,
  onReplaceText,
  onInsertCitation,
  onReferenceSaved,
  onBalanceChange,
  onToast,
}: StudioAiPanelProps) {
  const copilotCost = getCreditRule("chapter_copilot")?.costCredits ?? 6;
  const reviseCost = getCreditRule("revision_lab")?.costCredits ?? 8;
  const journalCost = getCreditRule("journal_doi_search")?.costCredits ?? 2;

  const [activeTab, setActiveTab] = useState<RightTab>("copilot");

  // Tab 1: Bantu Tulis Subbab
  const [copilotAction, setCopilotAction] = useState<CopilotAction>("draft_subchapter");
  const [selectedSubchapter, setSelectedSubchapter] = useState<string>("");
  const [guidancePoints, setGuidancePoints] = useState<string>("");
  const [isCopilotLoading, setIsCopilotLoading] = useState(false);
  const [copilotResult, setCopilotResult] = useState<CopilotSuggestion | null>(null);
  const [isEditingSuggestion, setIsEditingSuggestion] = useState(false);
  const [editedSuggestionText, setEditedSuggestionText] = useState("");

  // Tab 2: Lab Revisi Dosen
  const [reviseMode, setReviseMode] = useState<RevisionMode>("answer_advisor");
  const [advisorNotes, setAdvisorNotes] = useState<string>("");
  const [customSourceText, setCustomSourceText] = useState<string>("");
  const [useEditorSource, setUseEditorSource] = useState<boolean>(true);
  const [isReviseLoading, setIsReviseLoading] = useState(false);
  const [revisionBlocks, setRevisionBlocks] = useState<RevisionBlock[]>([]);
  const [revisionEthics, setRevisionEthics] = useState<string>("");
  const [blockDecisions, setBlockDecisions] = useState<Record<string, "applied" | "kept">>({});
  const [editingBlockId, setEditingBlockId] = useState<string | null>(null);
  const [editingBlockDraft, setEditingBlockDraft] = useState<string>("");

  // Tab 3: Jurnal Asli (DOI)
  const [journalQuery, setJournalQuery] = useState<string>(project.topic || "");
  const [yearWindow, setYearWindow] = useState<"5" | "10" | "all">("5");
  const [isSearchingJournals, setIsSearchingJournals] = useState(false);
  const [journalResults, setJournalResults] = useState<JournalArticle[]>([]);
  const [journalEmptyMsg, setJournalEmptyMsg] = useState<string | null>(null);
  const [journalEthics, setJournalEthics] = useState<string>(
    "Baca & pahami abstrak jurnal aslinya sebelum mengutip."
  );
  const [savingDoi, setSavingDoi] = useState<string | null>(null);

  const citationStyleKey = project.citationStyle.toLowerCase() === "ieee"
    ? "ieee"
    : project.citationStyle.toLowerCase() === "harvard"
    ? "harvard"
    : "apa7";

  const activeSourceForRevision = useEditorSource
    ? getEditorSelectedText() || getEditorPlainText() || chapter.contentText
    : customSourceText;

  const revisionCharCount = activeSourceForRevision.length + advisorNotes.length;

  async function handleRunCopilot(event: FormEvent) {
    event.preventDefault();
    const chosenSub =
      selectedSubchapter ||
      (chapter.outline.subchapters[0]
        ? `${chapter.outline.subchapters[0].code} ${chapter.outline.subchapters[0].title}`
        : `${chapter.chapterCode} ${chapter.title}`);

    if (!guidancePoints.trim() && !getEditorPlainText().trim() && !selectedSubchapter) {
      onToast(
        "error",
        "Tulis 1-2 poin utama atau pilih subbab dulu ya. Kredit Anda tidak terpotong."
      );
      return;
    }

    setIsCopilotLoading(true);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/projects/${project.id}/chapters/${chapter.chapterNumber}/copilot`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            action: copilotAction,
            subchapterTitle: chosenSub,
            guidancePoints: guidancePoints.trim(),
            currentText: getEditorPlainText(),
          }),
        }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        onToast("error", extractFriendlyError(data, "Saran paragraf belum dapat dibuat saat ini."));
        return;
      }
      setCopilotResult(data);
      setEditedSuggestionText(data.suggestedText || "");
      setIsEditingSuggestion(false);
      if (typeof data.creditsRemaining === "number") {
        onBalanceChange(data.creditsRemaining);
      }
      onToast(
        "success",
        `Saran draf siap ditinjau (${data.creditsDebited} kredit terpakai).`
      );
    } catch {
      onToast("error", "Koneksi ke layanan lokal sedang tidak tersedia.");
    } finally {
      setIsCopilotLoading(false);
    }
  }

  function handleInsertCopilot() {
    if (!copilotResult) return;
    const textToInsert = isEditingSuggestion ? editedSuggestionText : copilotResult.suggestedText;
    const htmlToInsert = textToInsert
      .split(/\n\s*\n+/)
      .filter((p) => p.trim())
      .map(
        (p) =>
          `<p>${p.trim().replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")}</p>`
      )
      .join("");
    onInsertHtml(htmlToInsert || copilotResult.suggestedHtml);
    onToast("success", "Saran disisipkan ke editor! Silakan sesuaikan dengan data asli Anda.");
    setCopilotResult(null);
    setIsEditingSuggestion(false);
  }

  async function handleRunRevision(event: FormEvent) {
    event.preventDefault();
    const src = activeSourceForRevision.trim();
    if (!src) {
      onToast(
        "error",
        "Kotak naskah masih kosong. Tulis isi bab atau tempel paragraf dulu ya. Kredit Anda tidak terpotong."
      );
      return;
    }
    if (reviseMode === "answer_advisor" && !advisorNotes.trim()) {
      onToast(
        "error",
        'Anda memilih "Jawab Catatan Dosen", tetapi catatan pembimbing masih kosong. Kredit Anda tidak terpotong.'
      );
      return;
    }
    if (src.length + advisorNotes.trim().length > 12000) {
      onToast(
        "error",
        "Naskah melebihi batas 12.000 karakter per sesi. Pecah per subbab dulu ya. Kredit Anda tidak terpotong."
      );
      return;
    }

    setIsReviseLoading(true);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/projects/${project.id}/chapters/${chapter.chapterNumber}/revise`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            sourceText: src,
            advisorNotes: advisorNotes.trim(),
            mode: reviseMode,
          }),
        }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        onToast("error", extractFriendlyError(data, "Saran revisi belum dapat dibuat saat ini."));
        return;
      }
      setRevisionBlocks(Array.isArray(data.blocks) ? data.blocks : []);
      setRevisionEthics(data.ethicsReminder || "");
      setBlockDecisions({});
      setEditingBlockId(null);
      if (typeof data.creditsRemaining === "number") {
        onBalanceChange(data.creditsRemaining);
      }
      onToast(
        "success",
        `Saran perbaikan siap ditinjau (${data.creditsDebited} kredit terpakai).`
      );
    } catch {
      onToast("error", "Koneksi ke layanan lokal sedang tidak tersedia.");
    } finally {
      setIsReviseLoading(false);
    }
  }

  function handleApplyRevisionBlock(block: RevisionBlock, customAfter?: string) {
    const finalText = (customAfter ?? block.after).trim();
    onReplaceText(block.before, finalText);
    setBlockDecisions((prev) => ({ ...prev, [block.id]: "applied" }));
    setEditingBlockId(null);
    onToast("success", "Saran perbaikan berhasil diterapkan ke editor!");
  }

  async function handleSearchJournals(event: FormEvent) {
    event.preventDefault();
    if (!journalQuery.trim()) {
      onToast("error", "Ketik 2-5 kata kunci topik dulu ya. Kredit Anda tidak terpotong.");
      return;
    }

    const currentYear = new Date().getFullYear();
    const yearFrom =
      yearWindow === "5" ? currentYear - 5 : yearWindow === "10" ? currentYear - 10 : null;

    setIsSearchingJournals(true);
    setJournalEmptyMsg(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/journals/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: journalQuery.trim(),
          limit: 5,
          yearFrom,
          style: citationStyleKey,
          sortBy: "relevance",
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        onToast("error", extractFriendlyError(data, "Pencarian jurnal belum berhasil dijalankan."));
        return;
      }
      setJournalResults(Array.isArray(data.results) ? data.results : []);
      setJournalEmptyMsg(data.emptyStateMessage || null);
      if (data.ethicsReminder) setJournalEthics(data.ethicsReminder);
      if (typeof data.creditsRemaining === "number") {
        onBalanceChange(data.creditsRemaining);
      }
      if (data.totalFound > 0) {
        onToast(
          "success",
          `Ditemukan ${data.totalFound} jurnal asli (${data.creditsDebited} kredit terpakai).`
        );
      } else {
        onToast("success", "Belum ada jurnal yang cocok — kredit Anda tidak terpotong (0 kredit).");
      }
    } catch {
      onToast("error", "Pencarian jurnal belum terhubung ke layanan lokal.");
    } finally {
      setIsSearchingJournals(false);
    }
  }

  async function handleInsertAndSaveJournal(article: JournalArticle) {
    setSavingDoi(article.doi);
    try {
      const inText =
        citationStyleKey === "ieee"
          ? article.citations.ieeeInText
          : citationStyleKey === "harvard"
          ? article.citations.harvardInText
          : article.citations.apa7InText;

      onInsertCitation(inText);

      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}/references`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          doi: article.doi,
          doiUrl: article.doiUrl,
          title: article.title,
          authors: article.authors,
          year: article.year,
          journalName: article.journalName,
          citationApa7: article.citations.apa7,
          citationIeee: article.citations.ieee,
          citationHarvard: article.citations.harvard,
          inTextApa7: article.citations.apa7InText,
        }),
      });
      if (res.ok) {
        await onReferenceSaved();
        onToast("success", "Sitasi disisipkan ke editor & tersimpan di Daftar Pustaka!");
      } else {
        onToast("error", "Sitasi disisipkan ke editor, namun gagal menyimpan ke Daftar Pustaka.");
      }
    } catch {
      onToast("error", "Gagal menyimpan referensi ke Daftar Pustaka proyek.");
    } finally {
      setSavingDoi(null);
    }
  }

  return (
    <div className="ai-panel-card">
      <div className="ai-panel-tabs" role="tablist" aria-label="Asisten Skripsi AI">
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "copilot"}
          className={`ai-tab-btn ${activeTab === "copilot" ? "ai-tab-active" : ""}`}
          onClick={() => setActiveTab("copilot")}
        >
          Bantu Tulis
          <span>{copilotCost} kredit</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "revise"}
          className={`ai-tab-btn ${activeTab === "revise" ? "ai-tab-active" : ""}`}
          onClick={() => setActiveTab("revise")}
        >
          Lab Revisi
          <span>{reviseCost} kredit</span>
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={activeTab === "journals"}
          className={`ai-tab-btn ${activeTab === "journals" ? "ai-tab-active" : ""}`}
          onClick={() => setActiveTab("journals")}
        >
          Jurnal Asli
          <span>{journalCost} kredit</span>
        </button>
      </div>

      {/* TAB 1: BANTU TULIS SUBBAB */}
      {activeTab === "copilot" && (
        <div className="ai-tab-body">
          <div className="ai-tab-meta">
            <strong>Asisten Draf &amp; Alur Subbab</strong>
            <span>Biaya: {copilotCost} kredit per saran &bull; Maks. 12.000 karakter</span>
          </div>

          <form onSubmit={handleRunCopilot} className="studio-form" style={{ gap: 10 }}>
            <div className="chip-row" style={{ marginTop: 0 }}>
              {COPILOT_ACTIONS.map((item) => (
                <button
                  key={item.value}
                  type="button"
                  className={`chip ${copilotAction === item.value ? "chip-selected" : ""}`}
                  onClick={() => setCopilotAction(item.value)}
                >
                  {item.label}
                </button>
              ))}
            </div>

            {chapter.outline.subchapters.length > 0 && (
              <div className="field">
                <label htmlFor="copilot-subchapter">Pilih Subbab Target</label>
                <select
                  id="copilot-subchapter"
                  value={selectedSubchapter}
                  onChange={(e) => setSelectedSubchapter(e.target.value)}
                >
                  <option value="">
                    Otomatis ({chapter.chapterCode}: {chapter.title})
                  </option>
                  {chapter.outline.subchapters.map((sub) => (
                    <option key={sub.code} value={`${sub.code} ${sub.title}`}>
                      {sub.code} {sub.title}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="field">
              <label htmlFor="copilot-points">
                Poin Utama atau Data Anda (Agar Sesuai Penelitian Anda)
              </label>
              <textarea
                id="copilot-points"
                rows={4}
                value={guidancePoints}
                onChange={(e) => setGuidancePoints(e.target.value)}
                placeholder='Tulis 2-3 poin yang ingin dibahas, misal: "Fokus ke kendala adopsi QRIS pada 30 UMKM kuliner di Bandung berdasarkan observasi awal."'
              />
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              disabled={isCopilotLoading}
              style={{ width: "100%" }}
            >
              {isCopilotLoading
                ? "Sedang menyusun saran paragraf..."
                : `Buat Saran Paragraf (${copilotCost} Kredit)`}
            </button>
          </form>

          {copilotResult && (
            <div className="ai-result-card">
              <div className="badge-soft">Saran untuk {copilotResult.subchapterTitle}</div>
              <p className="ai-rationale">
                <strong>Catatan Asisten:</strong> {copilotResult.rationale}
              </p>

              {isEditingSuggestion ? (
                <textarea
                  rows={6}
                  value={editedSuggestionText}
                  onChange={(e) => setEditedSuggestionText(e.target.value)}
                  style={{ width: "100%" }}
                />
              ) : (
                <div className="ai-suggestion-preview">{copilotResult.suggestedText}</div>
              )}

              <div className="action-row">
                <button
                  type="button"
                  className="btn btn-primary"
                  style={{ flex: 1 }}
                  onClick={handleInsertCopilot}
                >
                  Sisipkan ke Editor
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setIsEditingSuggestion((prev) => !prev)}
                >
                  {isEditingSuggestion ? "Selesai Edit" : "Edit"}
                </button>
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => setCopilotResult(null)}
                >
                  Abaikan
                </button>
              </div>
            </div>
          )}

          <p className="ai-ethics-note">
            Bukan joki otomatis: tinjau kembali setiap kalimat dan pastikan fakta lapangan serta
            angkanya 100% sesuai penelitian Anda.
          </p>
        </div>
      )}

      {/* TAB 2: LAB REVISI DOSEN */}
      {activeTab === "revise" && (
        <div className="ai-tab-body">
          <div className="ai-tab-meta">
            <strong>Lab Revisi Catatan Dosen &amp; Parafrase</strong>
            <span>
              Biaya: {reviseCost} kredit per sesi &bull; {revisionCharCount.toLocaleString("id-ID")}{" "}
              / 12.000 karakter
            </span>
          </div>

          <form onSubmit={handleRunRevision} className="studio-form" style={{ gap: 10 }}>
            <div className="chip-row" style={{ marginTop: 0 }}>
              <button
                type="button"
                className={`chip ${useEditorSource ? "chip-selected" : ""}`}
                onClick={() => setUseEditorSource(true)}
              >
                Pakai Teks di Editor
              </button>
              <button
                type="button"
                className={`chip ${!useEditorSource ? "chip-selected" : ""}`}
                onClick={() => setUseEditorSource(false)}
              >
                Tempel Paragraf Sendiri
              </button>
            </div>

            {!useEditorSource && (
              <div className="field">
                <label htmlFor="revise-custom-source">Paragraf yang Ingin Direvisi</label>
                <textarea
                  id="revise-custom-source"
                  rows={4}
                  value={customSourceText}
                  onChange={(e) => setCustomSourceText(e.target.value)}
                  placeholder="Tempel bagian naskah yang ingin diperbaiki..."
                />
              </div>
            )}

            <div className="field">
              <label htmlFor="revise-notes">Catatan Revisi dari Dosen Pembimbing</label>
              <textarea
                id="revise-notes"
                rows={3}
                value={advisorNotes}
                onChange={(e) => setAdvisorNotes(e.target.value)}
                placeholder='Salin komentar dosen Anda, misal: "Bahasa masih terlalu santai dan belum mengaitkan temuan ke rumusan masalah."'
              />
              <div className="chip-row">
                {ADVISOR_CHIPS.map((chip) => (
                  <button
                    key={chip}
                    type="button"
                    className="chip"
                    onClick={() => setAdvisorNotes(chip)}
                  >
                    {chip}
                  </button>
                ))}
              </div>
            </div>

            <div className="field">
              <label>Pilih Fokus Bantuan</label>
              <div className="mode-stack">
                {REVISION_MODES.map((m) => (
                  <button
                    key={m.value}
                    type="button"
                    className={`mode-card ${reviseMode === m.value ? "mode-card-active" : ""}`}
                    onClick={() => setReviseMode(m.value)}
                  >
                    <strong>{m.label}</strong>
                    <span>{m.desc}</span>
                  </button>
                ))}
              </div>
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              disabled={isReviseLoading}
              style={{ width: "100%" }}
            >
              {isReviseLoading
                ? "Sedang membaca naskah & catatan dosen..."
                : `Buat Saran Perbaikan (${reviseCost} Kredit)`}
            </button>
          </form>

          {revisionBlocks.length > 0 && (
            <div className="revision-results">
              {revisionEthics && <p className="ai-ethics-note">{revisionEthics}</p>}
              {revisionBlocks.map((block, idx) => {
                const decision = blockDecisions[block.id];
                const isEditingThis = editingBlockId === block.id;
                return (
                  <div key={block.id} className="revision-diff-card">
                    <div className="studio-panel-head" style={{ marginBottom: 8 }}>
                      <span className="badge-soft">Paragraf {idx + 1}</span>
                      {decision === "applied" && (
                        <span className="status-pill status-done">Dipakai</span>
                      )}
                      {decision === "kept" && (
                        <span className="status-pill status-idle">Tetap Asli</span>
                      )}
                    </div>

                    <div className="diff-before">
                      <div className="diff-label">Sebelum (Teks Asli)</div>
                      <p>{block.before}</p>
                    </div>

                    <div className="diff-after">
                      <div className="diff-label">Sesudah (Saran Perbaikan)</div>
                      {isEditingThis ? (
                        <textarea
                          rows={4}
                          value={editingBlockDraft}
                          onChange={(e) => setEditingBlockDraft(e.target.value)}
                          style={{ width: "100%" }}
                        />
                      ) : (
                        <p>{block.after}</p>
                      )}
                    </div>

                    <div className="diff-reason">
                      <strong>Kenapa Diperbaiki?</strong> {block.reason}
                    </div>

                    <div className="action-row" style={{ marginTop: 8 }}>
                      {isEditingThis ? (
                        <>
                          <button
                            type="button"
                            className="btn btn-primary"
                            onClick={() => handleApplyRevisionBlock(block, editingBlockDraft)}
                          >
                            Simpan Suntingan ke Editor
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => setEditingBlockId(null)}
                          >
                            Batal
                          </button>
                        </>
                      ) : (
                        <>
                          <button
                            type="button"
                            className="btn btn-primary"
                            onClick={() => handleApplyRevisionBlock(block)}
                          >
                            Pakai Saran Ini
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() => {
                              setEditingBlockId(block.id);
                              setEditingBlockDraft(block.after);
                            }}
                          >
                            Edit Sendiri
                          </button>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            onClick={() =>
                              setBlockDecisions((prev) => ({ ...prev, [block.id]: "kept" }))
                            }
                          >
                            Biarkan Asli
                          </button>
                        </>
                      )}
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: JURNAL ASLI (DOI) */}
      {activeTab === "journals" && (
        <div className="ai-tab-body">
          <div className="ai-tab-meta">
            <strong>Cari Jurnal Ilmiah Asli &amp; Sisip Sitasi</strong>
            <span>
              Biaya: {journalCost} kredit &bull; 0 Hasil = 0 Kredit &bull; Gaya{" "}
              {project.citationStyle}
            </span>
          </div>

          <form onSubmit={handleSearchJournals} className="studio-form" style={{ gap: 10 }}>
            <div className="field">
              <label htmlFor="studio-journal-query">Kata Kunci Topik (Indonesia / Inggris)</label>
              <input
                id="studio-journal-query"
                type="text"
                value={journalQuery}
                onChange={(e) => setJournalQuery(e.target.value)}
                placeholder="Ketik 2-5 kata kunci topik skripsi Anda..."
              />
            </div>

            <div className="field">
              <label htmlFor="studio-journal-year">Rentang Tahun Terbit</label>
              <select
                id="studio-journal-year"
                value={yearWindow}
                onChange={(e) => setYearWindow(e.target.value as "5" | "10" | "all")}
              >
                <option value="5">5 tahun terakhir (Disarankan)</option>
                <option value="10">10 tahun terakhir</option>
                <option value="all">Semua tahun</option>
              </select>
            </div>

            <button
              type="submit"
              className="btn btn-primary"
              disabled={isSearchingJournals}
              style={{ width: "100%" }}
            >
              {isSearchingJournals
                ? "Mencari jurnal resmi..."
                : `Cari Jurnal Asli (${journalCost} Kredit)`}
            </button>
          </form>

          <div className="ethics-banner" style={{ fontSize: "0.84rem", padding: "10px 12px" }}>
            <strong>Pengingat Wajib:</strong> {journalEthics}
          </div>

          {journalEmptyMsg && (
            <div className="studio-empty-sidebar" style={{ marginTop: 0 }}>
              <strong>Belum ada jurnal yang cocok (0 kredit terpotong)</strong>
              <p style={{ fontSize: "0.84rem", color: "var(--muted)", marginTop: 4 }}>
                {journalEmptyMsg}
              </p>
            </div>
          )}

          {journalResults.length > 0 && (
            <div className="journal-mini-list">
              {journalResults.map((art) => (
                <div key={art.doi} className="journal-mini-card">
                  <div className="badge-soft">Tautan Resmi Terverifikasi</div>
                  <div className="journal-mini-title">{art.title}</div>
                  <div className="journal-mini-meta">
                    {art.authors.slice(0, 3).join(", ")} ({art.year ?? "-"}) &bull;{" "}
                    {art.journalName}
                  </div>
                  {art.abstractSnippet && (
                    <p className="journal-mini-abstract">{art.abstractSnippet}</p>
                  )}
                  <div className="action-row">
                    <button
                      type="button"
                      className="btn btn-primary"
                      style={{ flex: 1, fontSize: "0.82rem", padding: "8px 10px" }}
                      disabled={savingDoi === art.doi}
                      onClick={() => handleInsertAndSaveJournal(art)}
                    >
                      {savingDoi === art.doi
                        ? "Menyisipkan..."
                        : "Sisipkan Sitasi & Masukkan ke Daftar Pustaka"}
                    </button>
                    <a
                      href={art.doiUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="btn btn-secondary"
                      style={{ fontSize: "0.82rem", padding: "8px 10px" }}
                    >
                      Buka Jurnal Asli
                    </a>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
