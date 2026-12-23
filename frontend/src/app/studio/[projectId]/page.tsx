"use client";

import { ChangeEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { brandConfig, getCreditRule } from "@/config/brand.config";
import { campusProfilesConfig } from "@/config/campus.config";
import WordRichEditor, { WordRichEditorHandle } from "@/components/studio/WordRichEditor";
import StudioAiPanel from "@/components/studio/StudioAiPanel";
import SpreadsheetPanel from "@/components/studio/SpreadsheetPanel";
import { extractFriendlyError, ProjectDetail } from "@/components/studio/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8010";

type CenterView = "chapter" | "references" | "spreadsheet" | "defense_preview";
type MobilePane = "map" | "editor" | "ai";

const CHAPTER_STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  not_started: { label: "Belum diisi", cls: "status-idle" },
  outlined: { label: "Kerangka siap", cls: "status-outline" },
  drafting: { label: "Sedang ditulis", cls: "status-progress" },
  revised: { label: "Sedang direvisi", cls: "status-progress" },
  completed: { label: "Siap bimbingan", cls: "status-done" },
};

export default function StudioWorkspacePage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params?.projectId ?? "";

  const formatCost = getCreditRule("auto_format_docx")?.costCredits ?? 5;
  const spreadsheetCost = getCreditRule("spreadsheet_analysis")?.costCredits ?? 8;
  const pptCost = getCreditRule("auto_ppt_sidang")?.costCredits ?? 10;
  const defenseCost = getCreditRule("defense_simulation")?.costCredits ?? 12;

  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [balance, setBalance] = useState<number>(20);
  const [loading, setLoading] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [activeChapterNum, setActiveChapterNum] = useState<number>(1);
  const [centerView, setCenterView] = useState<CenterView>("chapter");
  const [mobilePane, setMobilePane] = useState<MobilePane>("editor");
  const [showOutlineGuide, setShowOutlineGuide] = useState<boolean>(false);

  // Editable project title
  const [isEditingTitle, setIsEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");

  // Auto-save state
  const [saveState, setSaveState] = useState<"saved" | "saving" | "unsaved">("saved");
  const [liveWordCount, setLiveWordCount] = useState<number>(0);
  const [isImportingDocx, setIsImportingDocx] = useState(false);
  const [isExportingDocx, setIsExportingDocx] = useState(false);
  const [exportTipFile, setExportTipFile] = useState<string | null>(null);
  const [copiedRefs, setCopiedRefs] = useState(false);
  const [toast, setToast] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const editorRef = useRef<WordRichEditorHandle | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const autosaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pendingContentRef = useRef<{ html: string; text: string } | null>(null);

  const showToast = useCallback((kind: "success" | "error", text: string) => {
    setToast({ kind, text });
  }, []);

  const fetchWorkspace = useCallback(async () => {
    if (!projectId) return;
    try {
      const [projRes, walletRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/projects/${projectId}`),
        fetch(`${API_BASE_URL}/api/demo/wallet`),
      ]);
      if (walletRes.ok) {
        const w = await walletRes.json();
        if (typeof w.balance === "number") setBalance(w.balance);
      }
      if (!projRes.ok) {
        setLoadError("Proyek skripsi tidak ditemukan atau belum tersedia.");
        return;
      }
      const data: ProjectDetail = await projRes.json();
      setProject(data);
      setTitleDraft(data.title);
      setLoadError(null);
    } catch {
      setLoadError(
        "Belum dapat terhubung ke layanan lokal. Pastikan layanan pendamping sudah menyala lalu muat ulang."
      );
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    fetchWorkspace();
  }, [fetchWorkspace]);

  const activeChapter = useMemo(() => {
    if (!project) return null;
    return (
      project.chapters.find((c) => c.chapterNumber === activeChapterNum) ??
      project.chapters[0] ??
      null
    );
  }, [project, activeChapterNum]);

  useEffect(() => {
    if (activeChapter) {
      setLiveWordCount(activeChapter.wordCount);
      setSaveState("saved");
    }
  }, [activeChapter?.id, activeChapter?.chapterNumber]);

  const campusLabel = useMemo(() => {
    if (!project) return "";
    const found = campusProfilesConfig.campuses.find(
      (c) => c.code.toLowerCase() === project.campusCode.toLowerCase()
    );
    return found ? found.shortName : project.campusCode.toUpperCase();
  }, [project]);

  const saveChapterNow = useCallback(
    async (
      chapterNumber: number,
      html: string,
      text: string,
      explicitStatus?: string
    ) => {
      if (!projectId) return;
      setSaveState("saving");
      try {
        const res = await fetch(
          `${API_BASE_URL}/api/projects/${projectId}/chapters/${chapterNumber}`,
          {
            method: "PUT",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              contentHtml: html,
              contentText: text,
              ...(explicitStatus ? { status: explicitStatus } : {}),
            }),
          }
        );
        if (!res.ok) {
          setSaveState("unsaved");
          return;
        }
        const data = await res.json();
        setProject((prev) => {
          if (!prev) return prev;
          return {
            ...prev,
            wordCount: data.projectWordCount,
            progressPercent: data.progressPercent,
            chapters: prev.chapters.map((c) =>
              c.chapterNumber === chapterNumber ? data.chapter : c
            ),
          };
        });
        setLiveWordCount(data.chapter.wordCount);
        setSaveState("saved");
      } catch {
        setSaveState("unsaved");
      }
    },
    [projectId]
  );

  const handleEditorChange = useCallback(
    (nextHtml: string, nextText: string) => {
      const words = nextText.trim() ? nextText.trim().split(/\s+/).length : 0;
      setLiveWordCount(words);
      setSaveState("unsaved");
      pendingContentRef.current = { html: nextHtml, text: nextText };

      if (autosaveTimerRef.current) {
        clearTimeout(autosaveTimerRef.current);
      }
      const targetChapter = activeChapterNum;
      autosaveTimerRef.current = setTimeout(() => {
        if (pendingContentRef.current) {
          saveChapterNow(targetChapter, pendingContentRef.current.html, pendingContentRef.current.text);
        }
      }, 1500);
    },
    [activeChapterNum, saveChapterNow]
  );

  useEffect(() => {
    return () => {
      if (autosaveTimerRef.current) clearTimeout(autosaveTimerRef.current);
    };
  }, []);

  async function handleSaveTitle() {
    if (!project || !titleDraft.trim()) return;
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: titleDraft.trim() }),
      });
      if (res.ok) {
        const updated: ProjectDetail = await res.json();
        setProject(updated);
        setIsEditingTitle(false);
        showToast("success", "Judul proyek berhasil diperbarui.");
      }
    } catch {
      showToast("error", "Judul proyek belum berhasil disimpan.");
    }
  }

  async function handleImportDocx(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !project || !activeChapter) return;

    if (!file.name.toLowerCase().endsWith(".docx")) {
      showToast("error", "Pilih file Microsoft Word berakhiran .docx ya. Kredit Anda tidak terpotong.");
      return;
    }

    setIsImportingDocx(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch(
        `${API_BASE_URL}/api/projects/${project.id}/chapters/${activeChapter.chapterNumber}/import-docx`,
        {
          method: "POST",
          body: formData,
        }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast("error", extractFriendlyError(data, "File Word belum dapat diimpor."));
        return;
      }
      setProject((prev) => {
        if (!prev) return prev;
        return {
          ...prev,
          wordCount: data.projectWordCount,
          progressPercent: data.progressPercent,
          chapters: prev.chapters.map((c) =>
            c.chapterNumber === activeChapter.chapterNumber ? data.chapter : c
          ),
        };
      });
      setLiveWordCount(data.chapter.wordCount);
      setSaveState("saved");
      showToast(
        "success",
        `Berhasil mengimpor ${data.importedParagraphs} paragraf dari ${data.fileName} (0 kredit terpakai).`
      );
    } catch {
      showToast("error", "Gagal mengimpor file Word. Coba lagi beberapa saat.");
    } finally {
      setIsImportingDocx(false);
    }
  }

  async function handleDeleteReference(refId: string) {
    if (!project) return;
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}/references/${refId}`, {
        method: "DELETE",
      });
      if (res.ok) {
        await fetchWorkspace();
        showToast("success", "Referensi dihapus dari Daftar Pustaka proyek.");
      }
    } catch {
      showToast("error", "Gagal menghapus referensi.");
    }
  }

  function handleCopyAllReferences() {
    if (!project || project.references.length === 0) return;
    const styleLower = project.citationStyle.toLowerCase();
    const lines = project.references.map((r) => {
      if (styleLower === "ieee") return r.citationIeee || r.citationApa7 || r.title;
      if (styleLower === "harvard") return r.citationHarvard || r.citationApa7 || r.title;
      return r.citationApa7 || r.title;
    });
    navigator.clipboard?.writeText(lines.join("\n\n"));
    setCopiedRefs(true);
    setTimeout(() => setCopiedRefs(false), 2000);
    showToast("success", `${lines.length} Daftar Pustaka tersalin ke papan klip!`);
  }

  async function handleInsertSpreadsheetToBab4(
    tableHtml: string,
    narrativeHtml: string,
    plainFallback: string
  ) {
    if (!project) return;
    const bab4 = project.chapters.find((c) => c.chapterNumber === 4);
    const existingHtml = bab4?.contentHtml?.trim() || "";
    const existingText = bab4?.contentText?.trim() || "";
    const nextHtml = existingHtml ? `${existingHtml}${tableHtml}${narrativeHtml}` : `${tableHtml}${narrativeHtml}`;
    const nextText = existingText ? `${existingText}\n\n${plainFallback}` : plainFallback;

    await saveChapterNow(4, nextHtml, nextText);
    setActiveChapterNum(4);
    setCenterView("chapter");
    setMobilePane("editor");
    showToast(
      "success",
      "Tabel & draf narasi sudah masuk ke Bab IV dan tersimpan otomatis! Silakan tinjau dan sesuaikan di editor."
    );
  }

  async function handleExportFullDocx() {
    if (!project || isExportingDocx) return;
    // Pastikan perubahan terakhir pada bab aktif tersimpan dulu sebelum merakit Word utuh
    if (pendingContentRef.current && centerView === "chapter" && activeChapter) {
      await saveChapterNow(
        activeChapter.chapterNumber,
        pendingContentRef.current.html,
        pendingContentRef.current.text
      );
      pendingContentRef.current = null;
    }

    setIsExportingDocx(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}/export-docx`, {
        method: "POST",
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        showToast(
          "error",
          extractFriendlyError(
            errData,
            "Dokumen Word utuh belum berhasil dibuat. Tenang, seluruh naskah Anda tetap aman."
          )
        );
        return;
      }

      const blob = await res.blob();
      const disp = res.headers.get("Content-Disposition") || "";
      const match = disp.match(/filename="?([^"]+)"?/i);
      const filename = match?.[1] || `skripsi_utuh_${project.campusCode}.docx`;

      const remHeader = res.headers.get("X-Credits-Remaining");
      if (remHeader !== null && !Number.isNaN(Number(remHeader))) {
        setBalance(Number(remHeader));
      }

      const url = window.URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = filename;
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.URL.revokeObjectURL(url);

      setExportTipFile(filename);
      showToast(
        "success",
        `Word utuh Bab I–V + Daftar Pustaka (${filename}) berhasil diunduh sesuai format ${campusLabel}!`
      );
    } catch {
      showToast(
        "error",
        "Belum dapat mengunduh dokumen Word. Pastikan layanan pendamping aktif lalu coba lagi."
      );
    } finally {
      setIsExportingDocx(false);
    }
  }

  if (loading) {
    return (
      <div className="container" style={{ padding: "56px 20px" }}>
        <p style={{ color: "var(--muted)" }}>Membuka ruang kerja Skripsi Studio...</p>
      </div>
    );
  }

  if (loadError || !project || !activeChapter) {
    return (
      <div className="container" style={{ padding: "56px 20px" }}>
        <div className="card">
          <h1 style={{ fontSize: "1.3rem", marginBottom: 8 }}>Ruang Kerja Belum Dapat Dibuka</h1>
          <p style={{ color: "var(--muted)", marginBottom: 16 }}>
            {loadError || "Proyek yang Anda cari tidak ditemukan."}
          </p>
          <Link href="/studio" className="btn btn-primary">
            Kembali ke Daftar Proyek
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="workspace-page">
      {/* Header Atas Ruang Kerja */}
      <header className="workspace-topbar">
        <div className="workspace-topbar-left">
          <Link href="/studio" className="btn btn-secondary" style={{ padding: "6px 12px", fontSize: "0.84rem" }}>
            &larr; Daftar Proyek
          </Link>
          {isEditingTitle ? (
            <div className="action-row">
              <input
                type="text"
                value={titleDraft}
                onChange={(e) => setTitleDraft(e.target.value)}
                style={{ minWidth: 260, padding: "6px 10px" }}
              />
              <button type="button" className="btn btn-primary" style={{ padding: "6px 12px" }} onClick={handleSaveTitle}>
                Simpan
              </button>
              <button type="button" className="btn btn-secondary" style={{ padding: "6px 10px" }} onClick={() => setIsEditingTitle(false)}>
                Batal
              </button>
            </div>
          ) : (
            <div className="workspace-title-group">
              <h1 className="workspace-title" title={project.title}>
                {project.title}
              </h1>
              <button
                type="button"
                className="link-btn"
                onClick={() => {
                  setTitleDraft(project.title);
                  setIsEditingTitle(true);
                }}
              >
                Ubah Judul
              </button>
            </div>
          )}
        </div>

        <div className="workspace-topbar-right">
          <span className="badge-soft">
            {project.degreeLevel} &bull; {campusLabel} &bull; {project.citationStyle}
          </span>
          <span className="credit-pill">Sisa Kredit: {balance}</span>
          <Link href="/#harga" className="btn btn-secondary" style={{ padding: "6px 12px", fontSize: "0.82rem" }}>
            + Kredit
          </Link>
        </div>
      </header>

      {toast && (
        <div className="workspace-toast-wrap">
          <div className={toast.kind === "success" ? "alert alert-success" : "alert alert-danger"}>
            <span>{toast.text}</span>
            <button
              type="button"
              className="link-btn"
              style={{ marginLeft: 12 }}
              onClick={() => setToast(null)}
            >
              Tutup
            </button>
          </div>
        </div>
      )}

      {/* TATA LETAK 3 PANEL DESKTOP */}
      <div className="workspace-grid">
        {/* PANEL KIRI: PETA PROGRES SKRIPSI */}
        <aside className={`workspace-left ${mobilePane === "map" ? "mobile-pane-show" : "mobile-pane-hide"}`}>
          <div className="ws-card">
            <div className="progress-meta" style={{ marginBottom: 6 }}>
              <span>
                Progres Naskah ({project.outlinedChapters}/5 Bab)
              </span>
              <strong>{project.progressPercent}%</strong>
            </div>
            <div className="progress-track" style={{ height: 8, marginBottom: 14 }}>
              <div
                className="progress-fill"
                style={{ width: `${Math.max(4, project.progressPercent)}%` }}
              />
            </div>

            <div className="ws-section-label">Daftar Bab Skripsi</div>
            <nav className="ws-chapter-nav" aria-label="Peta Bab Skripsi">
              {project.chapters.map((ch) => {
                const badge = CHAPTER_STATUS_BADGE[ch.status] || CHAPTER_STATUS_BADGE.not_started;
                const isSelected = centerView === "chapter" && activeChapter.chapterNumber === ch.chapterNumber;
                return (
                  <button
                    key={ch.id}
                    type="button"
                    className={`ws-nav-item ${isSelected ? "ws-nav-item-active" : ""}`}
                    onClick={() => {
                      setActiveChapterNum(ch.chapterNumber);
                      setCenterView("chapter");
                      setMobilePane("editor");
                    }}
                  >
                    <div>
                      <strong>{ch.chapterCode}</strong>
                      <div className="ws-nav-sub">{ch.title}</div>
                    </div>
                    <span className={`status-pill ${badge.cls}`}>{badge.label}</span>
                  </button>
                );
              })}

              <button
                type="button"
                className={`ws-nav-item ${centerView === "references" ? "ws-nav-item-active" : ""}`}
                onClick={() => {
                  setCenterView("references");
                  setMobilePane("editor");
                }}
              >
                <div>
                  <strong>Daftar Pustaka</strong>
                  <div className="ws-nav-sub">{project.references.length} jurnal asli</div>
                </div>
                <span className="badge-soft">{project.references.length}</span>
              </button>
            </nav>

            <div className="ws-section-label" style={{ marginTop: 18 }}>
              Alat Pendukung Tahap Lanjut
            </div>
            <div className="ws-chapter-nav">
              <button
                type="button"
                className={`ws-nav-item ${centerView === "spreadsheet" ? "ws-nav-item-active" : ""}`}
                onClick={() => {
                  setCenterView("spreadsheet");
                  setMobilePane("editor");
                }}
              >
                <div>
                  <strong>Data Spreadsheet (Bab IV)</strong>
                  <div className="ws-nav-sub">Olah Excel/CSV &bull; {spreadsheetCost} Kredit</div>
                </div>
                <span className="status-pill status-done">Aktif</span>
              </button>

              <button
                type="button"
                className={`ws-nav-item ${centerView === "defense_preview" ? "ws-nav-item-active" : ""}`}
                onClick={() => {
                  setCenterView("defense_preview");
                  setMobilePane("editor");
                }}
              >
                <div>
                  <strong>Persiapan Sidang</strong>
                  <div className="ws-nav-sub">
                    PPT ({pptCost}) &bull; Penguji ({defenseCost})
                  </div>
                </div>
                <span className="status-pill status-idle">Tahap Sidang</span>
              </button>
            </div>
          </div>
        </aside>

        {/* PANEL TENGAH: EDITOR KAYA TEKS BERGAYA WORD */}
        <main className={`workspace-center ${mobilePane === "editor" ? "mobile-pane-show" : "mobile-pane-hide"}`}>
          {centerView === "chapter" && (
            <div className="ws-card">
              <div className="editor-topbar">
                <div>
                  <div className="editor-chapter-label">
                    Sedang mengerjakan:{" "}
                    <strong>
                      {activeChapter.chapterCode} &mdash; {activeChapter.title}
                    </strong>
                  </div>
                  <div className="editor-status-line">
                    <span className={`save-dot save-dot-${saveState}`} />
                    <span>
                      {saveState === "saving"
                        ? "Menyimpan perubahan..."
                        : saveState === "unsaved"
                        ? "Ada perubahan belum tersimpan"
                        : "Tersimpan otomatis"}
                    </span>
                    <span>&bull;</span>
                    <span>
                      {liveWordCount} kata di bab ini &bull; {project.wordCount} total kata
                    </span>
                  </div>
                </div>

                <div className="action-row">
                  <select
                    aria-label="Status bab aktif"
                    value={activeChapter.status}
                    onChange={(e) => {
                      const html = editorRef.current?.getHtml() ?? activeChapter.contentHtml;
                      const text = editorRef.current?.getPlainText() ?? activeChapter.contentText;
                      saveChapterNow(activeChapter.chapterNumber, html, text, e.target.value);
                    }}
                    style={{ padding: "7px 10px", borderRadius: 8, fontSize: "0.84rem" }}
                  >
                    <option value="not_started">Belum diisi</option>
                    <option value="outlined">Kerangka siap</option>
                    <option value="drafting">Sedang ditulis</option>
                    <option value="revised">Sedang direvisi</option>
                    <option value="completed">Siap bimbingan</option>
                  </select>

                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ padding: "7px 12px", fontSize: "0.84rem" }}
                    onClick={() => {
                      const html = editorRef.current?.getHtml() ?? activeChapter.contentHtml;
                      const text = editorRef.current?.getPlainText() ?? activeChapter.contentText;
                      saveChapterNow(activeChapter.chapterNumber, html, text);
                    }}
                  >
                    Simpan
                  </button>

                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".docx"
                    style={{ display: "none" }}
                    onChange={handleImportDocx}
                  />
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ padding: "7px 12px", fontSize: "0.84rem" }}
                    disabled={isImportingDocx}
                    onClick={() => fileInputRef.current?.click()}
                    title="Sudah punya draf di Microsoft Word? Unggah file .docx untuk memasukkan teksnya ke bab ini (0 kredit)."
                  >
                    {isImportingDocx ? "Mengimpor..." : "Impor Word (.docx)"}
                  </button>

                  <button
                    type="button"
                    className="btn btn-primary"
                    style={{ padding: "7px 14px", fontSize: "0.84rem" }}
                    disabled={isExportingDocx}
                    onClick={handleExportFullDocx}
                    title="Rakit seluruh Bab I–V dan Daftar Pustaka menjadi 1 file Word rapi sesuai pedoman kampus pilihan."
                  >
                    {isExportingDocx
                      ? "Menyiapkan Word..."
                      : `Unduh Word Rapi Kampus (.docx) (${formatCost} Kredit)`}
                  </button>
                </div>
              </div>

              {exportTipFile && (
                <div className="export-tip-banner">
                  <div>
                    <strong>Tips Perbarui Daftar Isi 1 Klik ({exportTipFile}):</strong>{" "}
                    Saat file dibuka di Microsoft Word, klik kanan pada area{" "}
                    <strong>Daftar Isi</strong> lalu pilih <strong>Update Field</strong> (atau tekan{" "}
                    <code>Ctrl+A</code> lalu <code>F9</code>) agar nomor halaman otomatis tampil rapi.
                  </div>
                  <button
                    type="button"
                    className="link-btn"
                    onClick={() => setExportTipFile(null)}
                  >
                    Tutup
                  </button>
                </div>
              )}

              {/* Pita Panduan Subbab (Opsional Bisa Buka/Tutup) */}
              {activeChapter.outline.subchapters.length > 0 && (
                <div className="outline-strip">
                  <button
                    type="button"
                    className="outline-strip-toggle"
                    onClick={() => setShowOutlineGuide((prev) => !prev)}
                  >
                    <span>
                      Panduan Kerangka {activeChapter.chapterCode} (
                      {activeChapter.outline.subchapters.length} subbab)
                    </span>
                    <strong>{showOutlineGuide ? "Sembunyikan" : "Lihat Panduan"}</strong>
                  </button>
                  {showOutlineGuide && (
                    <div className="outline-strip-body">
                      {activeChapter.outline.subchapters.map((sub) => (
                        <div key={sub.code} className="outline-strip-item">
                          <div>
                            <strong>
                              {sub.code} {sub.title}
                            </strong>
                            <p>{sub.guidance}</p>
                          </div>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            style={{ padding: "5px 10px", fontSize: "0.8rem" }}
                            onClick={() =>
                              editorRef.current?.insertHtmlBlock(`<h3>${sub.code} ${sub.title}</h3><p></p>`)
                            }
                          >
                            + Masukkan Judul Subbab
                          </button>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <WordRichEditor
                ref={editorRef}
                chapterKey={`${activeChapter.id}-${activeChapter.chapterNumber}-${activeChapter.updatedAt}`}
                contentHtml={
                  activeChapter.contentHtml ||
                  (activeChapter.contentText
                    ? activeChapter.contentText
                        .split(/\n\s*\n+/)
                        .map((p) => `<p>${p}</p>`)
                        .join("")
                    : "")
                }
                placeholderText={`Mulai ketik isi ${activeChapter.chapterCode} (${activeChapter.title}) Anda di sini... Bingung mulai dari kalimat pertama? Gunakan tab "Bantu Tulis" di panel kanan.`}
                onChange={handleEditorChange}
              />
            </div>
          )}

          {centerView === "references" && (
            <div className="ws-card">
              <div className="studio-panel-head" style={{ marginBottom: 14 }}>
                <div>
                  <h2 style={{ fontSize: "1.2rem" }}>
                    Daftar Pustaka Proyek ({project.references.length} Jurnal Asli)
                  </h2>
                  <p style={{ color: "var(--muted)", fontSize: "0.9rem" }}>
                    Gaya aktif proyek: <strong>{project.citationStyle}</strong>. Gunakan tab{" "}
                    <strong>Jurnal Asli</strong> di panel kanan untuk menambah referensi baru.
                  </p>
                </div>
                {project.references.length > 0 && (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={handleCopyAllReferences}
                  >
                    {copiedRefs ? "Tersalin!" : "Salin Semua Daftar Pustaka"}
                  </button>
                )}
              </div>

              {project.references.length === 0 ? (
                <div className="studio-empty-sidebar">
                  <strong>Belum ada referensi tersimpan.</strong>
                  <p style={{ color: "var(--muted)", fontSize: "0.9rem", marginTop: 4 }}>
                    Buka tab <strong>Jurnal Asli</strong> di panel kanan, cari topik Anda, lalu
                    klik <strong>Sisipkan Sitasi &amp; Masukkan ke Daftar Pustaka</strong>.
                  </p>
                </div>
              ) : (
                <div className="ref-list">
                  {project.references.map((ref) => {
                    const styleLower = project.citationStyle.toLowerCase();
                    const formatted =
                      styleLower === "ieee"
                        ? ref.citationIeee || ref.citationApa7
                        : styleLower === "harvard"
                        ? ref.citationHarvard || ref.citationApa7
                        : ref.citationApa7;
                    return (
                      <div key={ref.id} className="citation-box">
                        <div style={{ fontWeight: 700, marginBottom: 4 }}>{ref.title}</div>
                        <div style={{ fontSize: "0.88rem", color: "var(--text)" }}>
                          {formatted || `${ref.journalName} (${ref.year ?? "-"})`}
                        </div>
                        <div className="action-row" style={{ marginTop: 8 }}>
                          <a
                            href={ref.doiUrl}
                            target="_blank"
                            rel="noreferrer"
                            className="btn btn-secondary"
                            style={{ padding: "5px 10px", fontSize: "0.82rem" }}
                          >
                            Buka Jurnal Asli &rarr;
                          </a>
                          <button
                            type="button"
                            className="btn btn-secondary"
                            style={{ padding: "5px 10px", fontSize: "0.82rem", color: "#991b1b" }}
                            onClick={() => handleDeleteReference(ref.id)}
                          >
                            Hapus
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          )}

          {centerView === "spreadsheet" && (
            <SpreadsheetPanel
              projectId={project.id}
              balance={balance}
              onBalanceChange={(nextBal) => setBalance(nextBal)}
              onInsertToBab4={handleInsertSpreadsheetToBab4}
              onToast={showToast}
              onBackToEditor={() => setCenterView("chapter")}
            />
          )}

          {centerView === "defense_preview" && (
            <div className="ws-card">
              <span className="badge-soft">Tahap Persiapan Sidang</span>
              <h2 style={{ fontSize: "1.25rem", marginTop: 10 }}>
                Persiapan Sidang: Slide PPT ({pptCost} Kredit) &amp; Simulasi Penguji ({defenseCost}{" "}
                Kredit)
              </h2>
              <p style={{ color: "var(--muted)", marginTop: 8 }}>
                Setelah Bab I–V selesai disusun di ruang kerja ini, Anda dapat mengubah ringkasan
                skripsi menjadi slide presentasi sidang (`.pptx`) serta berlatih tanya-jawab
                menghadapi dosen penguji AI.
              </p>
              <button
                type="button"
                className="btn btn-primary"
                style={{ marginTop: 16 }}
                onClick={() => setCenterView("chapter")}
              >
                Kembali ke Editor Naskah
              </button>
            </div>
          )}
        </main>

        {/* PANEL KANAN: ASISTEN SKRIPSI AI (3 TAB) */}
        <aside className={`workspace-right ${mobilePane === "ai" ? "mobile-pane-show" : "mobile-pane-hide"}`}>
          <StudioAiPanel
            project={project}
            chapter={activeChapter}
            getEditorPlainText={() => editorRef.current?.getPlainText() ?? activeChapter.contentText}
            getEditorSelectedText={() => editorRef.current?.getSelectedText() ?? ""}
            onInsertHtml={(html) => {
              setCenterView("chapter");
              editorRef.current?.insertHtmlBlock(html);
            }}
            onReplaceText={(before, after) => {
              setCenterView("chapter");
              editorRef.current?.replaceTextSnippet(before, after);
            }}
            onInsertCitation={(inText) => {
              setCenterView("chapter");
              editorRef.current?.insertInlineText(inText);
            }}
            onReferenceSaved={fetchWorkspace}
            onBalanceChange={(nextBal) => setBalance(nextBal)}
            onToast={showToast}
          />
        </aside>
      </div>

      {/* NAVIGASI BAWAH LAYAR HP (3 TAB) */}
      <nav className="mobile-bottom-tabs" aria-label="Navigasi Ruang Kerja HP">
        <button
          type="button"
          className={mobilePane === "map" ? "mobile-tab-active" : ""}
          onClick={() => setMobilePane("map")}
        >
          Peta Bab
        </button>
        <button
          type="button"
          className={mobilePane === "editor" ? "mobile-tab-active" : ""}
          onClick={() => setMobilePane("editor")}
        >
          Tulis Naskah
        </button>
        <button
          type="button"
          className={mobilePane === "ai" ? "mobile-tab-active" : ""}
          onClick={() => setMobilePane("ai")}
        >
          Asisten AI
        </button>
      </nav>
    </div>
  );
}
