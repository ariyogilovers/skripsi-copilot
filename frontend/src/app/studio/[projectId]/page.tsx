"use client";

import { ChangeEvent, FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { getCreditRule } from "@/config/brand.config";
import {
  campusProfilesConfig,
  CampusProfile,
  formatCampusDropdownLabel,
} from "@/config/campus.config";
import WordRichEditor, { WordRichEditorHandle } from "@/components/studio/WordRichEditor";
import StudioAiPanel from "@/components/studio/StudioAiPanel";
import SpreadsheetPanel from "@/components/studio/SpreadsheetPanel";
import StudioStageRail, { STUDIO_STAGES } from "@/components/studio/StudioStageRail";
import {
  CoverSectionPanel,
  DaftarIsiSectionPanel,
  DaftarPustakaSectionPanel,
  KataPengantarSectionPanel,
  Stage4SectionKey,
} from "@/components/studio/StudioDocumentParts";
import {
  extractFriendlyError,
  FrontMatterData,
  JournalArticle,
  ProjectDetail,
  ProjectValidationResult,
} from "@/components/studio/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8010";

const CHAPTER_STATUS_BADGE: Record<string, { label: string; cls: string }> = {
  not_started: { label: "Belum diisi", cls: "status-idle" },
  outlined: { label: "Kerangka siap", cls: "status-outline" },
  drafting: { label: "Sedang ditulis", cls: "status-progress" },
  revised: { label: "Sedang direvisi", cls: "status-progress" },
  completed: { label: "Siap bimbingan", cls: "status-done" },
};

const STAGE_GUIDANCE_TEXT: Record<number, { title: string; subtitle: string; microTip: string }> = {
  1: {
    title: "Tahap 1: Judul, Rumusan Masalah & Peta Naskah Utuh",
    subtitle:
      "Pastikan topik, pilihan judul akademik, pedoman kampus, dan kerangka Bab I sampai Bab V (Penutup) sudah selaras sebelum melengkapi 9 bagian naskah.",
    microTip:
      "Belum punya judul sempurna? Pilih salah satu dari 3 saran judul atau sunting langsung untuk didiskusikan ke dosen pembimbing.",
  },
  2: {
    title: "Tahap 2: Bank Pustaka (Jurnal Ilmiah Asli) & Impor Draf Word",
    subtitle:
      "Cari artikel ilmiah nyata dan kunci ke Bank Pustaka proyek. Anda juga bisa mengimpor file Word lama (.docx) secara gratis (0 kredit).",
    microTip:
      "Kumpulkan minimal 3 jurnal ilmiah asli terlebih dahulu agar kutipan di naskah Anda terverifikasi dan otomatis tersusun di lembar Daftar Pustaka.",
  },
  3: {
    title: "Tahap 3: Data & Analisis Statistik Bab IV",
    subtitle:
      "Unggah file Excel (.xlsx) atau CSV hasil kuesioner/observasi Anda, atau coba Data Simulasi. Seluruh angka dihitung akurat tanpa rekayasa.",
    microTip:
      "Belum punya data lapangan atau penelitian kualitatif? Anda bebas melompat ke Tahap 4 dulu dan kembali lagi kapan saja.",
  },
  4: {
    title: "Tahap 4: Susun & Tinjau Naskah Utuh (9 Bagian)",
    subtitle:
      "Lengkapi seluruh bagian skripsi di satu tempat: Cover (Sampul), Kata Pengantar, Daftar Isi, Bab I–IV, Bab V Penutup (Kesimpulan & Saran), hingga Daftar Pustaka.",
    microTip:
      "Mulai dari melengkapi Cover & Kata Pengantar (gratis), lalu tulis tiap bab dengan dukungan Panel Tinjau Bahan di sebelah kanan.",
  },
  5: {
    title: "Tahap 5: Cek Mutu Gratis & Cetak Word Utuh Rapi Kampus",
    subtitle:
      "Periksa skor kesiapan 9 bagian naskah (Cover, Kata Pengantar, Daftar Isi, Bab I–V Penutup, & Daftar Pustaka) secara gratis (0 kredit) sebelum merakit file Word final.",
    microTip:
      "Pastikan Nama Penulis, NIM pada Cover, Kata Pengantar, serta seluruh penanda celah [PERLU_DATA_LAPANGAN] dan [PERLU_SITASI] sudah lengkap sebelum cetak final.",
  },
};

const CHAPTER_SHORT_NAV_TITLE: Record<number, string> = {
  1: "Pendahuluan",
  2: "Tinjauan Pustaka",
  3: "Metode",
  4: "Hasil & Pembahasan",
  5: "Penutup",
};

export default function StudioWorkspacePage() {
  const params = useParams<{ projectId: string }>();
  const projectId = params?.projectId ?? "";

  const outlineCost = getCreditRule("outline_generator")?.costCredits ?? 5;
  const journalCost = getCreditRule("journal_doi_search")?.costCredits ?? 2;
  const formatCost = getCreditRule("auto_format_docx")?.costCredits ?? 5;
  const pptCost = getCreditRule("auto_ppt_sidang")?.costCredits ?? 10;
  const defenseCost = getCreditRule("defense_simulation")?.costCredits ?? 12;

  const [campuses, setCampuses] = useState<CampusProfile[]>(campusProfilesConfig.campuses);
  const [project, setProject] = useState<ProjectDetail | null>(null);
  const [validation, setValidation] = useState<ProjectValidationResult | null>(null);
  const [balance, setBalance] = useState<number>(20);
  const [loading, setLoading] = useState<boolean>(true);
  const [loadError, setLoadError] = useState<string | null>(null);

  // 5-Stage NPP Active Stage (1..5), 9-Part Stage 4 Section & Active Chapter (1..5)
  const [activeStage, setActiveStage] = useState<number>(1);
  const [activeSection, setActiveSection] = useState<Stage4SectionKey>("bab_1");
  const [activeChapterNum, setActiveChapterNum] = useState<number>(1);
  const [showOutlineGuide, setShowOutlineGuide] = useState<boolean>(false);
  const [isSavingFrontMatter, setIsSavingFrontMatter] = useState<boolean>(false);

  // Inline title editing
  const [isEditingTitle, setIsEditingTitle] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");

  // Stage 1: Identity update & Outline generation
  const [editTopic, setEditTopic] = useState("");
  const [editMajor, setEditMajor] = useState("");
  const [editObject, setEditObject] = useState("");
  const [editCampus, setEditCampus] = useState("ui");
  const [editCitation, setEditCitation] = useState("APA7");
  const [isSavingMeta, setIsSavingMeta] = useState(false);
  const [isGeneratingOutline, setIsGeneratingOutline] = useState(false);
  const [applyingTitle, setApplyingTitle] = useState<string | null>(null);

  // Stage 2: Bank Pustaka journal search & Word import
  const [s2Query, setS2Query] = useState("");
  const [s2YearWindow, setS2YearWindow] = useState<"5" | "10" | "all">("5");
  const [isSearchingS2, setIsSearchingS2] = useState(false);
  const [s2Results, setS2Results] = useState<JournalArticle[]>([]);
  const [s2EmptyMsg, setS2EmptyMsg] = useState<string | null>(null);
  const [savingRefDoi, setSavingRefDoi] = useState<string | null>(null);
  const [importTargetChapter, setImportTargetChapter] = useState<number>(1);
  const [copiedRefs, setCopiedRefs] = useState(false);

  // Stage 4: Editor Auto-save & Word Import
  const [saveState, setSaveState] = useState<"saved" | "saving" | "unsaved">("saved");
  const [liveWordCount, setLiveWordCount] = useState<number>(0);
  const [isImportingDocx, setIsImportingDocx] = useState(false);

  // Stage 5: Validation & Export
  const [isValidating, setIsValidating] = useState(false);
  const [isExportingDocx, setIsExportingDocx] = useState(false);
  const [exportTipFile, setExportTipFile] = useState<string | null>(null);

  const [toast, setToast] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const editorRef = useRef<WordRichEditorHandle | null>(null);
  const stage2FileRef = useRef<HTMLInputElement | null>(null);
  const stage4FileRef = useRef<HTMLInputElement | null>(null);
  const autosaveTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const pendingContentRef = useRef<{ html: string; text: string } | null>(null);

  const showToast = useCallback((kind: "success" | "error", text: string) => {
    setToast({ kind, text });
  }, []);

  const runValidation = useCallback(
    async (silent = true) => {
      if (!projectId) return;
      setIsValidating(true);
      try {
        const res = await fetch(`${API_BASE_URL}/api/projects/${projectId}/validate`, {
          method: "POST",
        });
        if (res.ok) {
          const valData: ProjectValidationResult = await res.json();
          setValidation(valData);
          if (!silent) {
            showToast(
              "success",
              `Pemeriksaan mutu selesai (0 kredit): Skor kesiapan ${valData.readiness_score}/100 (${valData.readiness_label}).`
            );
          }
        }
      } catch {
        if (!silent) {
          showToast("error", "Pemeriksaan mutu belum dapat dijalankan saat ini.");
        }
      } finally {
        setIsValidating(false);
      }
    },
    [projectId, showToast]
  );

  const fetchWorkspace = useCallback(
    async (setInitialStage = false) => {
      if (!projectId) return;
      try {
        const [projRes, walletRes, campRes] = await Promise.all([
          fetch(`${API_BASE_URL}/api/projects/${projectId}`),
          fetch(`${API_BASE_URL}/api/demo/wallet`),
          fetch(`${API_BASE_URL}/api/campuses`),
        ]);
        if (walletRes.ok) {
          const w = await walletRes.json();
          if (typeof w.balance === "number") setBalance(w.balance);
        }
        if (campRes.ok) {
          const cData = await campRes.json();
          if (Array.isArray(cData.campuses) && cData.campuses.length > 0) {
            setCampuses(cData.campuses);
          }
        }
        if (!projRes.ok) {
          setLoadError("Proyek skripsi tidak ditemukan atau belum tersedia.");
          return;
        }
        const data: ProjectDetail = await projRes.json();
        setProject(data);
        setTitleDraft(data.title);
        setEditTopic(data.topic);
        setEditMajor(data.major);
        setEditObject(data.researchObject);
        setEditCampus(data.campusCode);
        setEditCitation(data.citationStyle);
        setS2Query((prev) => prev || data.topic || "");
        setLoadError(null);

        if (setInitialStage) {
          if (!data.hasOutline) {
            setActiveStage(1);
          } else if (data.wordCount > 0) {
            setActiveStage(4);
          } else {
            setActiveStage(1);
          }
        }
        await runValidation(true);
      } catch {
        setLoadError(
          "Belum dapat terhubung ke layanan lokal. Pastikan layanan pendamping sudah menyala lalu muat ulang."
        );
      } finally {
        setLoading(false);
      }
    },
    [projectId, runValidation]
  );

  useEffect(() => {
    fetchWorkspace(true);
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
    const found = campuses.find(
      (c) => c.code.toLowerCase() === project.campusCode.toLowerCase()
    );
    return found ? found.shortName : project.campusCode.toUpperCase();
  }, [project, campuses]);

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
        await runValidation(true);
      } catch {
        setSaveState("unsaved");
      }
    },
    [projectId, runValidation]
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
          const snapshot = pendingContentRef.current;
          pendingContentRef.current = null;
          saveChapterNow(targetChapter, snapshot.html, snapshot.text);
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

  async function flushPendingEdits() {
    if (
      pendingContentRef.current &&
      activeStage === 4 &&
      activeSection.startsWith("bab_") &&
      activeChapter
    ) {
      const snapshot = pendingContentRef.current;
      pendingContentRef.current = null;
      await saveChapterNow(activeChapter.chapterNumber, snapshot.html, snapshot.text);
    }
  }

  async function selectStage4Section(section: Stage4SectionKey) {
    await flushPendingEdits();
    setActiveSection(section);
    if (section.startsWith("bab_")) {
      const num = Number(section.replace("bab_", ""));
      if (num >= 1 && num <= 5) {
        setActiveChapterNum(num);
      }
    }
  }

  async function handleSaveCover(payload: {
    major: string;
    frontMatter: Omit<FrontMatterData, "kataPengantarHtml">;
  }) {
    if (!project) return;
    setIsSavingFrontMatter(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          major: payload.major || project.major,
          frontMatter: payload.frontMatter,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast("error", extractFriendlyError(data, "Data Halaman Sampul (Cover) belum berhasil disimpan."));
        return;
      }
      setProject(data);
      setEditMajor(data.major || "");
      await runValidation(true);
      showToast("success", "Data Cover (Halaman Sampul) berhasil disimpan (0 kredit) dan siap dicetak ke Word!");
    } catch {
      showToast("error", "Gagal menyimpan data Halaman Sampul (Cover).");
    } finally {
      setIsSavingFrontMatter(false);
    }
  }

  async function handleSaveKataPengantar(nextHtml: string) {
    if (!project) return;
    setIsSavingFrontMatter(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          frontMatter: { kataPengantarHtml: nextHtml },
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast("error", extractFriendlyError(data, "Kata Pengantar belum berhasil disimpan."));
        return;
      }
      setProject(data);
      await runValidation(true);
      showToast("success", "Kata Pengantar berhasil disimpan (0 kredit) dan akan otomatis masuk ke file Word!");
    } catch {
      showToast("error", "Gagal menyimpan Kata Pengantar.");
    } finally {
      setIsSavingFrontMatter(false);
    }
  }

  async function handleStageChange(nextStage: number) {
    await flushPendingEdits();
    setActiveStage(nextStage);
    if (nextStage === 5) {
      await runValidation(true);
    }
  }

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
        await runValidation(true);
        showToast("success", "Judul proyek berhasil diperbarui.");
      }
    } catch {
      showToast("error", "Judul proyek belum berhasil disimpan.");
    }
  }

  async function handleSaveProjectMeta(event: FormEvent) {
    event.preventDefault();
    if (!project) return;
    setIsSavingMeta(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic: editTopic.trim(),
          major: editMajor.trim(),
          researchObject: editObject.trim(),
          campusCode: editCampus,
          citationStyle: editCitation,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast("error", extractFriendlyError(data, "Identitas proyek belum berhasil disimpan."));
        return;
      }
      setProject(data);
      await runValidation(true);
      showToast("success", "Identitas penelitian & pedoman kampus berhasil disimpan.");
    } catch {
      showToast("error", "Gagal menyimpan perubahan identitas proyek.");
    } finally {
      setIsSavingMeta(false);
    }
  }

  async function handleGenerateOutline() {
    if (!project) return;
    setIsGeneratingOutline(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}/generate-outline`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic: editTopic.trim() || project.topic,
          major: editMajor.trim() || project.major,
          researchObject: editObject.trim(),
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast("error", extractFriendlyError(data, "Kerangka Bab I–V belum dapat disusun."));
        return;
      }
      setProject(data.project);
      if (typeof data.creditsRemaining === "number") setBalance(data.creditsRemaining);
      await runValidation(true);
      showToast(
        "success",
        `Berhasil! 3 opsi judul, rumusan masalah, metode, dan kerangka Bab I–V siap ditinjau (${data.creditsDebited} kredit terpakai).`
      );
    } catch {
      showToast("error", "Tidak dapat terhubung ke layanan lokal untuk menyusun kerangka.");
    } finally {
      setIsGeneratingOutline(false);
    }
  }

  async function handleApplyTitleOption(chosenTitle: string) {
    if (!project) return;
    setApplyingTitle(chosenTitle);
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: chosenTitle }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast("error", extractFriendlyError(data, "Judul proyek belum berhasil diterapkan."));
        return;
      }
      setProject(data);
      setTitleDraft(data.title);
      await runValidation(true);
      showToast("success", "Pilihan judul berhasil ditetapkan ke proyek skripsi Anda!");
    } catch {
      showToast("error", "Gagal menerapkan pilihan judul.");
    } finally {
      setApplyingTitle(null);
    }
  }

  async function handleSearchJournalsStage2(event: FormEvent) {
    event.preventDefault();
    if (!project) return;
    if (!s2Query.trim()) {
      showToast("error", "Ketik 2-5 kata kunci topik dulu ya. Kredit Anda tidak terpotong.");
      return;
    }

    const currentYear = new Date().getFullYear();
    const yearFrom =
      s2YearWindow === "5" ? currentYear - 5 : s2YearWindow === "10" ? currentYear - 10 : null;
    const styleKey =
      project.citationStyle.toLowerCase() === "ieee"
        ? "ieee"
        : project.citationStyle.toLowerCase() === "harvard"
        ? "harvard"
        : "apa7";

    setIsSearchingS2(true);
    setS2EmptyMsg(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/journals/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: s2Query.trim(),
          limit: 6,
          yearFrom,
          style: styleKey,
          sortBy: "relevance",
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        showToast("error", extractFriendlyError(data, "Pencarian jurnal belum berhasil dijalankan."));
        return;
      }
      setS2Results(Array.isArray(data.results) ? data.results : []);
      setS2EmptyMsg(data.emptyStateMessage || null);
      if (typeof data.creditsRemaining === "number") setBalance(data.creditsRemaining);
      if (data.totalFound > 0) {
        showToast(
          "success",
          `Ditemukan ${data.totalFound} jurnal ilmiah asli (${data.creditsDebited} kredit terpakai).`
        );
      } else {
        showToast("success", "Belum ada jurnal yang cocok — kredit Anda tidak terpotong (0 kredit).");
      }
    } catch {
      showToast("error", "Pencarian jurnal belum terhubung ke layanan lokal.");
    } finally {
      setIsSearchingS2(false);
    }
  }

  async function handleSaveJournalToBank(article: JournalArticle) {
    if (!project) return;
    setSavingRefDoi(article.doi);
    try {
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
      const data = await res.json().catch(() => ({}));
      if (res.ok) {
        await fetchWorkspace(false);
        showToast(
          "success",
          data.alreadySaved
            ? "Jurnal ini sudah tersimpan sebelumnya di Bank Pustaka Anda."
            : "Jurnal asli berhasil dikunci ke Bank Pustaka proyek!"
        );
      } else {
        showToast("error", extractFriendlyError(data, "Gagal menyimpan jurnal ke Bank Pustaka."));
      }
    } catch {
      showToast("error", "Gagal menyimpan referensi ke Bank Pustaka.");
    } finally {
      setSavingRefDoi(null);
    }
  }

  async function handleDeleteReference(refId: string) {
    if (!project) return;
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${project.id}/references/${refId}`, {
        method: "DELETE",
      });
      if (res.ok) {
        await fetchWorkspace(false);
        showToast("success", "Referensi dihapus dari Bank Pustaka proyek.");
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

  async function handleImportDocxForChapter(
    event: ChangeEvent<HTMLInputElement>,
    targetChapterNum: number,
    jumpToEditor = false
  ) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file || !project) return;

    if (!file.name.toLowerCase().endsWith(".docx")) {
      showToast("error", "Pilih file Microsoft Word berakhiran .docx ya. Kredit Anda tidak terpotong.");
      return;
    }

    setIsImportingDocx(true);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const res = await fetch(
        `${API_BASE_URL}/api/projects/${project.id}/chapters/${targetChapterNum}/import-docx`,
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
            c.chapterNumber === targetChapterNum ? data.chapter : c
          ),
        };
      });
      setLiveWordCount(data.chapter.wordCount);
      setSaveState("saved");
      await runValidation(true);
      if (jumpToEditor) {
        setActiveChapterNum(targetChapterNum);
        setActiveSection(`bab_${targetChapterNum}` as Stage4SectionKey);
        setActiveStage(4);
      }
      showToast(
        "success",
        `Berhasil mengimpor ${data.importedParagraphs} paragraf dari ${data.fileName} ke Bab ${targetChapterNum} (0 kredit terpakai).`
      );
    } catch {
      showToast("error", "Gagal mengimpor file Word. Coba lagi beberapa saat.");
    } finally {
      setIsImportingDocx(false);
    }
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
    const nextHtml = existingHtml
      ? `${existingHtml}${tableHtml}${narrativeHtml}`
      : `${tableHtml}${narrativeHtml}`;
    const nextText = existingText ? `${existingText}\n\n${plainFallback}` : plainFallback;

    await saveChapterNow(4, nextHtml, nextText);
    setActiveChapterNum(4);
    setActiveSection("bab_4");
    setActiveStage(4);
    showToast(
      "success",
      "Tabel & draf narasi sudah masuk ke Bab IV dan tersimpan otomatis! Anda bisa langsung menyuntingnya di Tahap 4."
    );
  }

  async function handleExportFullDocx() {
    if (!project || isExportingDocx) return;
    await flushPendingEdits();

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
      await runValidation(true);
      showToast(
        "success",
        `Word utuh 9 bagian (Cover, Kata Pengantar, Daftar Isi, Bab I–V Penutup, & Daftar Pustaka) — ${filename} — berhasil diunduh sesuai format ${campusLabel}!`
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
      <div className="npp-surface-page">
        <div className="container" style={{ padding: "56px 20px" }}>
          <div className="npp-panel-card">
            <p style={{ color: "var(--muted)" }}>Membuka Ruang Kerja 5 Tahap Skripsi Studio...</p>
          </div>
        </div>
      </div>
    );
  }

  if (loadError || !project || !activeChapter) {
    return (
      <div className="npp-surface-page">
        <div className="container" style={{ padding: "56px 20px" }}>
          <div className="npp-panel-card">
            <h1 style={{ fontSize: "1.3rem", marginBottom: 8 }}>Ruang Kerja Belum Dapat Dibuka</h1>
            <p style={{ color: "var(--muted)", marginBottom: 16 }}>
              {loadError || "Proyek yang Anda cari tidak ditemukan."}
            </p>
            <Link href="/studio" className="btn npp-btn-navy">
              &larr; Kembali ke Daftar Proyek
            </Link>
          </div>
        </div>
      </div>
    );
  }

  const stageMeta = STAGE_GUIDANCE_TEXT[activeStage] ?? STAGE_GUIDANCE_TEXT[1];
  const activeStageStatus = validation?.stages.find((s) => s.stageNumber === activeStage);

  return (
    <div className="workspace-page npp-surface-page">
      {/* Header Atas Ruang Kerja */}
      <header className="workspace-topbar">
        <div className="workspace-topbar-left">
          <Link href="/studio" className="btn btn-secondary btn-sm">
            &larr; Daftar Proyek
          </Link>
          {isEditingTitle ? (
            <div className="action-row">
              <input
                type="text"
                className="input"
                value={titleDraft}
                onChange={(e) => setTitleDraft(e.target.value)}
                style={{ minWidth: 260, padding: "6px 10px" }}
              />
              <button type="button" className="btn npp-btn-navy btn-sm" onClick={handleSaveTitle}>
                Simpan
              </button>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setIsEditingTitle(false)}
              >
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
          {validation && (
            <button
              type="button"
              className="npp-topbar-score"
              onClick={() => handleStageChange(5)}
              title="Buka Tahap 5 untuk melihat rincian pemeriksaan mutu gratis"
            >
              Kesiapan: <strong>{validation.readiness_score}%</strong>
            </button>
          )}
          <span className="credit-pill">Sisa Kredit: {balance}</span>
          <Link href="/#harga" className="btn btn-secondary btn-sm">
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

      {/* TATA LETAK 2 KOLOM ALA KONSEP NPP SIAP TANDING AI */}
      <div className="npp-workspace-shell">
        {/* PANEL KIRI: REL 5 TAHAP KLIKABLE */}
        <StudioStageRail
          activeStage={activeStage}
          onStageChange={handleStageChange}
          validation={validation}
          isValidating={isValidating}
          onRefreshValidation={() => runValidation(false)}
        />

        {/* PANEL KANAN: FOKUS 1 TAHAP AKTIF */}
        <main className="npp-stage-workspace">
          {/* Header Tahap Aktif */}
          <div className="npp-stage-header-card">
            <div className="npp-stage-header-top">
              <div>
                <div className="npp-stage-kicker">
                  Tahap {activeStage} dari {STUDIO_STAGES.length}
                </div>
                <h2 className="npp-stage-heading">{stageMeta.title}</h2>
                <p className="npp-stage-sub">{stageMeta.subtitle}</p>
              </div>
              {activeStageStatus && (
                <span className={`npp-header-status npp-hstatus-${activeStageStatus.status}`}>
                  {activeStageStatus.statusLabel}
                </span>
              )}
            </div>
            <div className="npp-micro-tip">
              <strong>Panduan Singkat:</strong> {stageMeta.microTip}
            </div>
          </div>

          {/* ========================================================= */}
          {/* TAHAP 1: JUDUL & KERANGKA                                 */}
          {/* ========================================================= */}
          {activeStage === 1 && (
            <div className="npp-stage-stack">
              {/* Identitas & Pengaturan Pedoman */}
              <div className="npp-panel-card">
                <div className="studio-panel-head" style={{ marginBottom: 14 }}>
                  <div>
                    <h3 className="studio-card-heading">Identitas Penelitian &amp; Pedoman Kampus</h3>
                    <p className="studio-card-sub">
                      Ubah topik, objek penelitian, atau pedoman kampus kapan saja.
                    </p>
                  </div>
                  <button
                    type="button"
                    className="btn npp-btn-navy"
                    disabled={isGeneratingOutline}
                    onClick={handleGenerateOutline}
                  >
                    {isGeneratingOutline
                      ? "Menyusun Opsi Judul & Kerangka..."
                      : project.hasOutline
                      ? `Susun Ulang Judul & Kerangka (${outlineCost} Kredit)`
                      : `Susun 3 Opsi Judul & Kerangka Bab I–V (${outlineCost} Kredit)`}
                  </button>
                </div>

                <form onSubmit={handleSaveProjectMeta} className="studio-form">
                  <div className="field">
                    <label htmlFor="s1-topic">Topik Penelitian</label>
                    <textarea
                      id="s1-topic"
                      rows={2}
                      value={editTopic}
                      onChange={(e) => setEditTopic(e.target.value)}
                    />
                  </div>
                  <div className="studio-form-grid-2">
                    <div className="field">
                      <label htmlFor="s1-major">Jurusan / Program Studi</label>
                      <input
                        id="s1-major"
                        type="text"
                        value={editMajor}
                        onChange={(e) => setEditMajor(e.target.value)}
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="s1-object">Objek / Lokasi Penelitian</label>
                      <input
                        id="s1-object"
                        type="text"
                        value={editObject}
                        onChange={(e) => setEditObject(e.target.value)}
                      />
                    </div>
                  </div>
                  <div className="studio-form-grid-2">
                    <div className="field">
                      <label htmlFor="s1-campus">Pedoman Format Kampus</label>
                      <select
                        id="s1-campus"
                        value={editCampus}
                        onChange={(e) => setEditCampus(e.target.value)}
                      >
                        {campuses.map((c) => (
                          <option key={c.code} value={c.code}>
                            {formatCampusDropdownLabel(c)}
                          </option>
                        ))}
                      </select>
                    </div>
                    <div className="field">
                      <label htmlFor="s1-citation">Gaya Daftar Pustaka</label>
                      <select
                        id="s1-citation"
                        value={editCitation}
                        onChange={(e) => setEditCitation(e.target.value)}
                      >
                        <option value="APA7">APA 7</option>
                        <option value="IEEE">IEEE</option>
                        <option value="HARVARD">Harvard</option>
                      </select>
                    </div>
                  </div>
                  <div className="action-row">
                    <button type="submit" className="btn btn-secondary" disabled={isSavingMeta}>
                      {isSavingMeta ? "Menyimpan..." : "Simpan Perubahan Identitas"}
                    </button>
                  </div>
                </form>
              </div>

              {/* 3 Opsi Judul Akademik */}
              {project.outlineMeta.titleOptions.length > 0 ? (
                <>
                  <div className="npp-panel-card">
                    <h3 className="studio-card-heading" style={{ marginBottom: 10 }}>
                      3 Pilihan Judul Akademik Usulan
                    </h3>
                    <div className="title-option-list">
                      {project.outlineMeta.titleOptions.map((opt, idx) => {
                        const isActiveTitle = project.title.trim() === opt.trim();
                        return (
                          <div
                            key={idx}
                            className={`title-option-card ${isActiveTitle ? "title-option-active" : ""}`}
                          >
                            <div style={{ flex: 1 }}>
                              <span className="badge-soft" style={{ marginBottom: 6 }}>
                                Opsi {idx + 1}
                              </span>
                              <div style={{ fontWeight: 700, fontSize: "0.96rem", marginTop: 4 }}>
                                {opt}
                              </div>
                            </div>
                            <button
                              type="button"
                              className={isActiveTitle ? "btn btn-secondary btn-sm" : "btn npp-btn-navy btn-sm"}
                              disabled={isActiveTitle || applyingTitle === opt}
                              onClick={() => handleApplyTitleOption(opt)}
                            >
                              {isActiveTitle
                                ? "Sedang Dipakai ✓"
                                : applyingTitle === opt
                                ? "Menerapkan..."
                                : "Pakai Judul Ini"}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  </div>

                  {/* Rumusan Masalah, Tujuan & Rekomendasi Metode */}
                  <div className="studio-two-col">
                    <div className="npp-panel-card">
                      <div className="mini-heading">Rumusan Masalah</div>
                      <ol className="studio-ordered">
                        {project.outlineMeta.problemStatements.map((ps, idx) => (
                          <li key={idx}>{ps}</li>
                        ))}
                      </ol>

                      <div className="mini-heading" style={{ marginTop: 16 }}>
                        Tujuan Penelitian
                      </div>
                      <ol className="studio-ordered">
                        {project.outlineMeta.researchObjectives.map((obj, idx) => (
                          <li key={idx}>{obj}</li>
                        ))}
                      </ol>
                    </div>

                    {project.outlineMeta.methodologyRecommendation && (
                      <div className="npp-panel-card">
                        <div className="mini-heading">Rekomendasi Metode Penelitian</div>
                        <dl className="method-list">
                          <div>
                            <dt>Pendekatan</dt>
                            <dd>{project.outlineMeta.methodologyRecommendation.approach}</dd>
                          </div>
                          <div>
                            <dt>Desain Penelitian</dt>
                            <dd>{project.outlineMeta.methodologyRecommendation.design}</dd>
                          </div>
                          <div>
                            <dt>Teknik Pengumpulan Data</dt>
                            <dd>{project.outlineMeta.methodologyRecommendation.dataCollection}</dd>
                          </div>
                          <div>
                            <dt>Teknik Analisis Data</dt>
                            <dd>{project.outlineMeta.methodologyRecommendation.analysisTechnique}</dd>
                          </div>
                          <div>
                            <dt>Panduan Sampel / Informan</dt>
                            <dd>{project.outlineMeta.methodologyRecommendation.sampleGuidance}</dd>
                          </div>
                        </dl>
                      </div>
                    )}
                  </div>

                  {/* Peta Kerangka Bab I-V */}
                  <div className="npp-panel-card">
                    <h3 className="studio-card-heading" style={{ marginBottom: 12 }}>
                      Peta Kerangka Bab I sampai Bab V
                    </h3>
                    <div className="npp-outline-grid">
                      {project.chapters.map((ch) => (
                        <div key={ch.id} className="npp-outline-chapter-card">
                          <div className="studio-panel-head" style={{ marginBottom: 8 }}>
                            <strong>
                              {ch.chapterCode}: {ch.title}
                            </strong>
                            <button
                              type="button"
                              className="link-btn"
                              onClick={() => {
                                setActiveChapterNum(ch.chapterNumber);
                                setActiveSection(`bab_${ch.chapterNumber}` as Stage4SectionKey);
                                handleStageChange(4);
                              }}
                            >
                              Tulis di Tahap 4 &rarr;
                            </button>
                          </div>
                          {ch.outline.summary && (
                            <p className="npp-muted-sm" style={{ marginBottom: 8 }}>
                              {ch.outline.summary}
                            </p>
                          )}
                          <ul className="npp-subchapter-bullets">
                            {ch.outline.subchapters.map((sub) => (
                              <li key={sub.code}>
                                <strong>{sub.code} {sub.title}:</strong> {sub.guidance}
                              </li>
                            ))}
                          </ul>
                        </div>
                      ))}
                    </div>
                  </div>
                </>
              ) : (
                <div className="npp-panel-card">
                  <div className="studio-empty-box">
                    <strong>Kerangka Bab I–V belum disusun</strong>
                    <p>
                      Klik tombol <strong>Susun 3 Opsi Judul &amp; Kerangka Bab I–V ({outlineCost} Kredit)</strong>{" "}
                      di atas untuk mendapatkan saran judul, rumusan masalah, metode, dan peta subbab.
                    </p>
                  </div>
                </div>
              )}
            </div>
          )}

          {/* ========================================================= */}
          {/* TAHAP 2: BANK PUSTAKA (JURNAL ASLI) & IMPOR WORD LAMA     */}
          {/* ========================================================= */}
          {activeStage === 2 && (
            <div className="npp-stage-stack">
              <div className="npp-panel-card">
                <div className="studio-panel-head" style={{ marginBottom: 12 }}>
                  <div>
                    <h3 className="studio-card-heading">Cari &amp; Kunci Jurnal Ilmiah Resmi</h3>
                    <p className="studio-card-sub">
                      Biaya: <strong>{journalCost} kredit</strong> per pencarian berhasil &bull;{" "}
                      <strong>0 hasil = 0 kredit</strong> &bull; Gaya aktif:{" "}
                      <strong>{project.citationStyle}</strong>
                    </p>
                  </div>
                </div>

                <form onSubmit={handleSearchJournalsStage2} className="studio-form">
                  <div className="studio-form-grid-2">
                    <div className="field">
                      <label htmlFor="s2-journal-q">Kata Kunci Topik (Indonesia / Inggris)</label>
                      <input
                        id="s2-journal-q"
                        type="text"
                        value={s2Query}
                        onChange={(e) => setS2Query(e.target.value)}
                        placeholder="Contoh: QRIS UMKM kuliner, kepatuhan diet diabetes"
                      />
                    </div>
                    <div className="field">
                      <label htmlFor="s2-journal-year">Rentang Tahun Terbit</label>
                      <select
                        id="s2-journal-year"
                        value={s2YearWindow}
                        onChange={(e) => setS2YearWindow(e.target.value as "5" | "10" | "all")}
                      >
                        <option value="5">5 tahun terakhir (Disarankan)</option>
                        <option value="10">10 tahun terakhir</option>
                        <option value="all">Semua tahun</option>
                      </select>
                    </div>
                  </div>
                  <div className="action-row">
                    <button type="submit" className="btn npp-btn-navy" disabled={isSearchingS2}>
                      {isSearchingS2
                        ? "Mencari di katalog karya ilmiah..."
                        : `Cari Jurnal Ilmiah Asli (${journalCost} Kredit)`}
                    </button>
                  </div>
                </form>

                <div className="ethics-banner" style={{ marginTop: 14 }}>
                  <strong>Sumber Jurnal Resmi Terverifikasi:</strong> Seluruh hasil diambil langsung
                  dari katalog karya ilmiah asli, bukan karangan AI. Baca dan pahami abstrak aslinya
                  melalui tombol <strong>Buka Jurnal Asli</strong> sebelum mengutip.
                </div>

                {s2EmptyMsg && (
                  <div className="alert alert-warn" style={{ marginTop: 14 }}>
                    <strong>Belum ada jurnal yang cocok (0 kredit terpotong):</strong> {s2EmptyMsg}
                  </div>
                )}

                {s2Results.length > 0 && (
                  <div className="npp-journal-results-grid" style={{ marginTop: 16 }}>
                    {s2Results.map((art) => {
                      const alreadyInBank = project.references.some(
                        (r) => r.doi.toLowerCase() === art.doi.toLowerCase()
                      );
                      return (
                        <article key={art.doi} className="npp-journal-result-card">
                          <div className="badge-soft">Jurnal Asli Terverifikasi</div>
                          <h4 className="npp-journal-title">{art.title}</h4>
                          <p className="npp-muted-sm">
                            {art.authors.slice(0, 3).join(", ")} ({art.year ?? "-"}) &bull;{" "}
                            {art.journalName}
                          </p>
                          {art.abstractSnippet && (
                            <p className="journal-mini-abstract">{art.abstractSnippet}</p>
                          )}
                          <div className="action-row" style={{ marginTop: "auto" }}>
                            <button
                              type="button"
                              className={alreadyInBank ? "btn btn-secondary btn-sm" : "btn npp-btn-navy btn-sm"}
                              disabled={alreadyInBank || savingRefDoi === art.doi}
                              onClick={() => handleSaveJournalToBank(art)}
                            >
                              {alreadyInBank
                                ? "Tersimpan di Bank Pustaka ✓"
                                : savingRefDoi === art.doi
                                ? "Menyimpan..."
                                : "+ Kunci ke Bank Pustaka"}
                            </button>
                            <a
                              href={art.doiUrl}
                              target="_blank"
                              rel="noreferrer"
                              className="btn btn-secondary btn-sm"
                            >
                              Buka Jurnal Asli &rarr;
                            </a>
                          </div>
                        </article>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Daftar Pustaka Tersimpan */}
              <div className="npp-panel-card">
                <div className="studio-panel-head" style={{ marginBottom: 14 }}>
                  <div>
                    <h3 className="studio-card-heading">
                      Bank Pustaka Proyek ({project.references.length} Jurnal Asli)
                    </h3>
                    <p className="studio-card-sub">
                      Seluruh jurnal di sini otomatis dicetak rapi sebagai Daftar Pustaka saat ekspor
                      Word di Tahap 5.
                    </p>
                  </div>
                  {project.references.length > 0 && (
                    <button
                      type="button"
                      className="btn btn-secondary btn-sm"
                      onClick={handleCopyAllReferences}
                    >
                      {copiedRefs ? "Tersalin ✓" : "Salin Semua Daftar Pustaka"}
                    </button>
                  )}
                </div>

                {project.references.length === 0 ? (
                  <div className="studio-empty-box">
                    <strong>Bank Pustaka masih kosong</strong>
                    <p>
                      Gunakan kotak pencarian di atas untuk mengunci minimal 3 jurnal ilmiah asli
                      sebagai landasan Bab I–IV Anda.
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
                              className="btn btn-secondary btn-sm"
                            >
                              Buka Jurnal Asli &rarr;
                            </a>
                            <button
                              type="button"
                              className="btn btn-secondary btn-sm"
                              style={{ color: "#991b1b" }}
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

              {/* Impor Draf Word Lama (0 Kredit) */}
              <div className="npp-panel-card">
                <div className="studio-panel-head">
                  <div>
                    <span className="badge-soft">Gratis (0 Kredit)</span>
                    <h3 className="studio-card-heading" style={{ marginTop: 6 }}>
                      Sudah Punya Draf Lama di Microsoft Word (.docx)?
                    </h3>
                    <p className="studio-card-sub">
                      Masukkan isi file <code>.docx</code> Anda langsung ke bab pilihan untuk
                      disunting dan dirapikan di Tahap 4.
                    </p>
                  </div>
                </div>
                <div className="action-row" style={{ marginTop: 12 }}>
                  <select
                    aria-label="Pilih bab tujuan impor Word"
                    className="select"
                    style={{ maxWidth: 260 }}
                    value={importTargetChapter}
                    onChange={(e) => setImportTargetChapter(Number(e.target.value))}
                  >
                    {project.chapters.map((ch) => (
                      <option key={ch.id} value={ch.chapterNumber}>
                        Masukkan ke {ch.chapterCode} — {ch.title}
                      </option>
                    ))}
                  </select>
                  <input
                    ref={stage2FileRef}
                    type="file"
                    accept=".docx"
                    style={{ display: "none" }}
                    onChange={(e) => handleImportDocxForChapter(e, importTargetChapter, true)}
                  />
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={isImportingDocx}
                    onClick={() => stage2FileRef.current?.click()}
                  >
                    {isImportingDocx ? "Mengimpor file Word..." : "Pilih File Word (.docx) — Gratis"}
                  </button>
                </div>
              </div>
            </div>
          )}

          {/* ========================================================= */}
          {/* TAHAP 3: DATA & ANALISIS BAB IV                           */}
          {/* ========================================================= */}
          {activeStage === 3 && (
            <SpreadsheetPanel
              projectId={project.id}
              balance={balance}
              onBalanceChange={setBalance}
              onInsertToBab4={handleInsertSpreadsheetToBab4}
              onToast={showToast}
              onBackToEditor={() => handleStageChange(4)}
            />
          )}

          {/* ========================================================= */}
          {/* TAHAP 4: SUSUN & TINJAU NASKAH UTUH (9 BAGIAN)            */}
          {/* ========================================================= */}
          {activeStage === 4 && (
            <div className="npp-stage-stack">
              {/* Navigasi Struktur Naskah Utuh (9 Bagian: Bagian Awal, Bagian Isi Bab I-V Penutup, Bagian Akhir) */}
              <div className="npp-doc-nav-shell" role="tablist" aria-label="Navigasi 9 Bagian Naskah Skripsi Utuh">
                {/* Kelompok 1: Bagian Awal */}
                <div className="npp-doc-nav-group">
                  <div className="npp-doc-nav-group-label">Bagian Awal</div>
                  <div className="npp-doc-nav-row">
                    <button
                      type="button"
                      role="tab"
                      aria-selected={activeSection === "cover"}
                      className={`npp-doc-pill ${activeSection === "cover" ? "npp-doc-pill-active" : ""}`}
                      onClick={() => selectStage4Section("cover")}
                    >
                      <strong>Cover (Sampul)</strong>
                      <span
                        className={`status-pill ${
                          project.frontMatter?.authorName?.trim() && project.frontMatter?.studentId?.trim()
                            ? "status-done"
                            : "status-idle"
                        }`}
                      >
                        {project.frontMatter?.authorName?.trim() && project.frontMatter?.studentId?.trim()
                          ? "Lengkap"
                          : "Isi data"}
                      </span>
                    </button>

                    <button
                      type="button"
                      role="tab"
                      aria-selected={activeSection === "kata_pengantar"}
                      className={`npp-doc-pill ${activeSection === "kata_pengantar" ? "npp-doc-pill-active" : ""}`}
                      onClick={() => selectStage4Section("kata_pengantar")}
                    >
                      <strong>Kata Pengantar</strong>
                      <span className="status-pill status-outline">Hal. i</span>
                    </button>

                    <button
                      type="button"
                      role="tab"
                      aria-selected={activeSection === "daftar_isi"}
                      className={`npp-doc-pill ${activeSection === "daftar_isi" ? "npp-doc-pill-active" : ""}`}
                      onClick={() => selectStage4Section("daftar_isi")}
                    >
                      <strong>Daftar Isi</strong>
                      <span className="status-pill status-outline">Otomatis</span>
                    </button>
                  </div>
                </div>

                {/* Kelompok 2: Bagian Isi (BAB I - BAB V Penutup) */}
                <div className="npp-doc-nav-group npp-doc-nav-group-body">
                  <div className="npp-doc-nav-group-label">Bagian Isi (Bab I–V)</div>
                  <div className="npp-doc-nav-row npp-doc-nav-chapters">
                    {project.chapters.map((ch) => {
                      const secKey = `bab_${ch.chapterNumber}` as Stage4SectionKey;
                      const isSelected = activeSection === secKey;
                      const badge = CHAPTER_STATUS_BADGE[ch.status] || CHAPTER_STATUS_BADGE.not_started;
                      const shortTitle = CHAPTER_SHORT_NAV_TITLE[ch.chapterNumber] || ch.title;
                      return (
                        <button
                          key={ch.id}
                          type="button"
                          role="tab"
                          aria-selected={isSelected}
                          className={`npp-doc-pill ${isSelected ? "npp-doc-pill-active" : ""}`}
                          onClick={() => selectStage4Section(secKey)}
                        >
                          <strong>
                            {ch.chapterCode} &middot; {shortTitle}
                          </strong>
                          <span className="npp-chap-words">
                            {ch.wordCount} kata &bull;{" "}
                            <span className={`status-pill ${badge.cls}`}>{badge.label}</span>
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>

                {/* Kelompok 3: Bagian Akhir */}
                <div className="npp-doc-nav-group">
                  <div className="npp-doc-nav-group-label">Bagian Akhir</div>
                  <div className="npp-doc-nav-row">
                    <button
                      type="button"
                      role="tab"
                      aria-selected={activeSection === "daftar_pustaka"}
                      className={`npp-doc-pill ${activeSection === "daftar_pustaka" ? "npp-doc-pill-active" : ""}`}
                      onClick={() => selectStage4Section("daftar_pustaka")}
                    >
                      <strong>Daftar Pustaka</strong>
                      <span
                        className={`status-pill ${
                          project.references.length >= 3
                            ? "status-done"
                            : project.references.length > 0
                            ? "status-progress"
                            : "status-idle"
                        }`}
                      >
                        {project.references.length} jurnal
                      </span>
                    </button>
                  </div>
                </div>
              </div>

              {/* Tampilan Khusus 1: Cover (Halaman Sampul) + Live Preview A4 */}
              {activeSection === "cover" && (
                <CoverSectionPanel
                  project={project}
                  campusShortLabel={campusLabel}
                  isSaving={isSavingFrontMatter}
                  onSaveCover={handleSaveCover}
                  onJumpToSection={selectStage4Section}
                />
              )}

              {/* Tampilan Khusus 2: Kata Pengantar (Editor Langsung + Templat Gratis) */}
              {activeSection === "kata_pengantar" && (
                <KataPengantarSectionPanel
                  project={project}
                  isSaving={isSavingFrontMatter}
                  onSaveKataPengantar={handleSaveKataPengantar}
                  onJumpToSection={selectStage4Section}
                />
              )}

              {/* Tampilan Khusus 3: Daftar Isi (Live Preview Otomatis) */}
              {activeSection === "daftar_isi" && (
                <DaftarIsiSectionPanel
                  project={project}
                  onJumpToSection={selectStage4Section}
                  onJumpToExport={() => handleStageChange(5)}
                />
              )}

              {/* Tampilan Khusus 4: Daftar Pustaka (Pratinjau Kertas Akademik) */}
              {activeSection === "daftar_pustaka" && (
                <DaftarPustakaSectionPanel
                  project={project}
                  copiedRefs={copiedRefs}
                  onCopyAllReferences={handleCopyAllReferences}
                  onJumpToStage2={() => handleStageChange(2)}
                />
              )}

              {/* Split Kerja Bab I - Bab V Penutup: Kiri Editor Word + Kanan Panel Tinjau & Asisten */}
              {activeSection.startsWith("bab_") && (
              <div className="npp-stage4-split">
                <div className="npp-panel-card">
                  <div className="editor-topbar">
                    <div>
                      <div className="editor-chapter-label">
                        <strong>
                          {activeChapter.chapterNumber === 5
                            ? "BAB V — PENUTUP (Kesimpulan & Saran)"
                            : `${activeChapter.chapterCode} — ${activeChapter.title}`}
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
                        className="select"
                        style={{ width: "auto", padding: "6px 10px", fontSize: "0.83rem" }}
                        value={activeChapter.status}
                        onChange={(e) => {
                          const html = editorRef.current?.getHtml() ?? activeChapter.contentHtml;
                          const text = editorRef.current?.getPlainText() ?? activeChapter.contentText;
                          saveChapterNow(activeChapter.chapterNumber, html, text, e.target.value);
                        }}
                      >
                        <option value="not_started">Belum diisi</option>
                        <option value="outlined">Kerangka siap</option>
                        <option value="drafting">Sedang ditulis</option>
                        <option value="revised">Sedang direvisi</option>
                        <option value="completed">Siap bimbingan</option>
                      </select>

                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        onClick={() => {
                          const html = editorRef.current?.getHtml() ?? activeChapter.contentHtml;
                          const text = editorRef.current?.getPlainText() ?? activeChapter.contentText;
                          saveChapterNow(activeChapter.chapterNumber, html, text);
                        }}
                      >
                        Simpan
                      </button>

                      <input
                        ref={stage4FileRef}
                        type="file"
                        accept=".docx"
                        style={{ display: "none" }}
                        onChange={(e) =>
                          handleImportDocxForChapter(e, activeChapter.chapterNumber, false)
                        }
                      />
                      <button
                        type="button"
                        className="btn btn-secondary btn-sm"
                        disabled={isImportingDocx}
                        onClick={() => stage4FileRef.current?.click()}
                        title="Impor file Word (.docx) ke bab ini secara gratis (0 kredit)"
                      >
                        {isImportingDocx ? "Mengimpor..." : "Impor Word (0 Kredit)"}
                      </button>
                    </div>
                  </div>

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
                                className="btn btn-secondary btn-sm"
                                onClick={() =>
                                  editorRef.current?.insertHtmlBlock(
                                    `<h3>${sub.code} ${sub.title}</h3><p></p>`
                                  )
                                }
                              >
                                + Judul Subbab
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
                    placeholderText={`Mulai ketik isi ${activeChapter.chapterCode} (${activeChapter.title}) Anda di sini... Atau gunakan panel kanan untuk menyiapkan bahan draf yang bisa Anda tinjau sebelum dipakai.`}
                    onChange={handleEditorChange}
                  />
                </div>

                {/* Panel Kanan Tahap 4: Bantu Tulis + Lab Revisi (dengan StudioDraftReviewPanel) + Jurnal Cepat */}
                <div className="npp-stage4-side">
                  <StudioAiPanel
                    project={project}
                    chapter={activeChapter}
                    hasSpreadsheetData={Boolean(validation?.has_spreadsheet_data)}
                    getEditorPlainText={() =>
                      editorRef.current?.getPlainText() ?? activeChapter.contentText
                    }
                    getEditorSelectedText={() => editorRef.current?.getSelectedText() ?? ""}
                    onInsertHtml={(html) => editorRef.current?.insertHtmlBlock(html)}
                    onReplaceText={(before, after) =>
                      editorRef.current?.replaceTextSnippet(before, after)
                    }
                    onInsertCitation={(cite) => editorRef.current?.insertInlineText(cite)}
                    onReferenceSaved={async () => {
                      await fetchWorkspace(false);
                    }}
                    onBalanceChange={setBalance}
                    onToast={showToast}
                  />
                </div>
              </div>
              )}
            </div>
          )}

          {/* ========================================================= */}
          {/* TAHAP 5: CEK MUTU (0 KREDIT) & CETAK WORD FINAL           */}
          {/* ========================================================= */}
          {activeStage === 5 && (
            <div className="npp-stage-stack">
              {/* Kartu Skor Kesiapan & Tombol Cetak Utama */}
              <div className="npp-panel-card npp-readiness-hero">
                <div className="npp-readiness-hero-left">
                  <div
                    className={`npp-score-circle npp-score-ring-${
                      (validation?.readiness_score ?? 0) >= 85
                        ? "high"
                        : (validation?.readiness_score ?? 0) >= 65
                        ? "mid"
                        : "low"
                    }`}
                  >
                    <strong>{validation?.readiness_score ?? 0}</strong>
                    <span>dari 100</span>
                  </div>
                  <div>
                    <div className="project-card-badges" style={{ marginBottom: 6 }}>
                      <span className="npp-chip-navy">
                        {validation?.readiness_label ?? "Belum Diperiksa"}
                      </span>
                      <span className="badge-soft">Pemeriksaan Mutu Gratis (0 Kredit)</span>
                    </div>
                    <h3 className="studio-card-heading">Ringkasan Kesiapan Naskah Skripsi</h3>
                    <p className="studio-card-sub" style={{ marginTop: 4 }}>
                      {validation?.summary ||
                        "Klik tombol Periksa Ulang Mutu untuk menilai kelengkapan Bab I–V dan daftar pustaka."}
                    </p>
                  </div>
                </div>

                <div className="npp-readiness-hero-actions">
                  <button
                    type="button"
                    className="btn npp-btn-emerald btn-lg"
                    disabled={isExportingDocx}
                    onClick={handleExportFullDocx}
                  >
                    {isExportingDocx
                      ? "Merakit Word Rapi Kampus..."
                      : `Unduh Word Rapi Kampus (.docx) (${formatCost} Kredit)`}
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={isValidating}
                    onClick={() => runValidation(false)}
                  >
                    {isValidating
                      ? "Memeriksa ulang..."
                      : "Periksa Ulang Mutu Naskah (Gratis / 0 Kredit)"}
                  </button>
                </div>
              </div>

              {/* Kartu Panduan 3 Langkah Daftar Isi Pasca-Unduh */}
              {exportTipFile && (
                <div className="post-guide-card">
                  <div className="studio-panel-head">
                    <div>
                      <span className="status-pill status-done">File Word Berhasil Diunduh</span>
                      <h3 style={{ fontSize: "1.02rem", marginTop: 6 }}>
                        Panduan 3 Langkah: Perbarui Daftar Isi 1 Klik ({exportTipFile})
                      </h3>
                    </div>
                    <button
                      type="button"
                      className="link-btn"
                      onClick={() => setExportTipFile(null)}
                    >
                      Tutup
                    </button>
                  </div>
                  <ol className="guide-steps">
                    <li>
                      Buka file <strong>{exportTipFile}</strong> di Microsoft Word.
                    </li>
                    <li>
                      Klik kanan pada halaman <strong>Daftar Isi</strong> lalu pilih{" "}
                      <strong>Update Field</strong> (atau tekan <code>Ctrl+A</code> lalu{" "}
                      <code>F9</code>).
                    </li>
                    <li>
                      Pilih <strong>Update entire table</strong> — seluruh nomor halaman Romawi &amp;
                      Arab langsung muncul rapi sesuai pedoman <strong>{campusLabel}</strong>.
                    </li>
                  </ol>
                </div>
              )}

              {/* Poin Pemeriksaan Mutu Otomatis (Termasuk Cover & Kata Pengantar) */}
              {validation && (
                <div className="npp-panel-card">
                  <h3 className="studio-card-heading" style={{ marginBottom: 12 }}>
                    Daftar Periksa Kelengkapan Naskah Utuh (9 Bagian)
                  </h3>
                  <div className="npp-check-list">
                    {[
                      ...(validation.front_matter_check ? [validation.front_matter_check] : []),
                      ...validation.checks,
                    ].map((chk) => (
                      <div key={chk.code} className={`npp-check-row npp-check-${chk.status}`}>
                        <div className="npp-check-icon" aria-hidden="true">
                          {chk.status === "pass" ? "✓" : chk.status === "warn" ? "!" : "○"}
                        </div>
                        <div style={{ flex: 1 }}>
                          <div className="npp-check-top">
                            <strong>{chk.title}</strong>
                            <span className={`npp-check-pill npp-cpill-${chk.status}`}>
                              {chk.statusLabel}
                            </span>
                          </div>
                          <p className="npp-check-msg">{chk.message}</p>
                          <p className="npp-check-hint">{chk.actionHint}</p>
                        </div>
                        {chk.status !== "pass" && (
                          <button
                            type="button"
                            className="btn btn-secondary btn-sm"
                            onClick={() => {
                              if (chk.code === "front_matter") {
                                setActiveSection("cover");
                              }
                              handleStageChange(chk.targetStage);
                            }}
                          >
                            {chk.code === "front_matter"
                              ? "Lengkapi Cover & Kata Pengantar →"
                              : `Buka Tahap ${chk.targetStage} →`}
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {/* Daftar Celah Jujur & Sitasi Belum Cocok */}
              {validation &&
                (validation.gap_markers.length > 0 ||
                  validation.unmatched_citations.length > 0) && (
                  <div className="studio-two-col">
                    {validation.gap_markers.length > 0 && (
                      <div className="npp-panel-card npp-warn-card">
                        <h3 className="studio-card-heading" style={{ marginBottom: 6 }}>
                          Penanda Celah Jujur yang Perlu Dilengkapi ({validation.gap_markers.length})
                        </h3>
                        <p className="studio-card-sub" style={{ marginBottom: 12 }}>
                          Ganti tanda kuning berikut dengan data lapangan atau kutipan jurnal asli
                          Anda sebelum dikumpulkan ke dosen.
                        </p>
                        <div className="npp-gap-cards">
                          {validation.gap_markers.map((g, idx) => (
                            <div key={`${g.chapterNumber}-${idx}`} className="npp-gap-detail-card">
                              <div className="studio-panel-head" style={{ marginBottom: 6 }}>
                                <span className="npp-gap-chip">{g.marker}</span>
                                <button
                                  type="button"
                                  className="link-btn"
                                  onClick={() => {
                                    setActiveChapterNum(g.chapterNumber);
                                    setActiveSection(`bab_${g.chapterNumber}` as Stage4SectionKey);
                                    handleStageChange(4);
                                  }}
                                >
                                  Lengkapi di {g.chapterCode} &rarr;
                                </button>
                              </div>
                              <p className="npp-muted-sm" style={{ marginBottom: 4 }}>
                                &ldquo;{g.excerpt}&rdquo;
                              </p>
                              <p style={{ fontSize: "0.8rem", color: "var(--warn-text)" }}>
                                {g.suggestion}
                              </p>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}

                    {validation.unmatched_citations.length > 0 && (
                      <div className="npp-panel-card npp-warn-card">
                        <h3 className="studio-card-heading" style={{ marginBottom: 6 }}>
                          Kutipan Belum Masuk Daftar Pustaka (
                          {validation.unmatched_citations.length})
                        </h3>
                        <p className="studio-card-sub" style={{ marginBottom: 12 }}>
                          Kutipan berikut terdeteksi di naskah Anda, tetapi belum punya pasangan di
                          Bank Pustaka proyek:
                        </p>
                        <div className="chip-row" style={{ marginBottom: 12 }}>
                          {validation.unmatched_citations.map((cite) => (
                            <span key={cite} className="npp-gap-chip">
                              {cite}
                            </span>
                          ))}
                        </div>
                        <button
                          type="button"
                          className="btn btn-secondary btn-sm"
                          onClick={() => handleStageChange(2)}
                        >
                          Tambahkan Jurnal di Tahap 2 &rarr;
                        </button>
                      </div>
                    )}
                  </div>
                )}

              {/* Ringkasan Jumlah Kata per Bab I-V */}
              {validation && (
                <div className="npp-panel-card">
                  <h3 className="studio-card-heading" style={{ marginBottom: 12 }}>
                    Ringkasan Isi per Bab (Total {project.wordCount.toLocaleString("id-ID")} Kata)
                  </h3>
                  <div className="npp-chap-stat-grid">
                    {validation.chapter_stats.map((cs) => (
                      <button
                        key={cs.chapterNumber}
                        type="button"
                        className="npp-chap-stat-card"
                        onClick={() => {
                          setActiveChapterNum(cs.chapterNumber);
                          setActiveSection(`bab_${cs.chapterNumber}` as Stage4SectionKey);
                          handleStageChange(4);
                        }}
                      >
                        <div className="studio-panel-head">
                          <strong>{cs.chapterCode}</strong>
                          <span
                            className={`npp-check-pill npp-cpill-${
                              cs.assessment === "adequate"
                                ? "pass"
                                : cs.assessment === "short"
                                ? "warn"
                                : "missing"
                            }`}
                          >
                            {cs.assessment === "adequate"
                              ? "Terisi"
                              : cs.assessment === "short"
                              ? "Singkat"
                              : "Kosong"}
                          </span>
                        </div>
                        <div className="npp-muted-sm" style={{ marginTop: 4 }}>
                          {cs.title}
                        </div>
                        <div className="npp-stat-words">{cs.wordCount} kata</div>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {/* Preview Tahap Lanjut Menuju Lulus Sidang */}
              <div className="npp-panel-card">
                <div className="studio-panel-head" style={{ marginBottom: 12 }}>
                  <div>
                    <span className="npp-section-tag">Tahap Lanjut Menuju Lulus Sidang</span>
                    <h3 className="studio-card-heading">Persiapan Presentasi &amp; Sidang Akhir</h3>
                  </div>
                </div>
                <div className="studio-two-col">
                  <div className="npp-next-card">
                    <span className="badge-soft">Auto-Slide Sidang &bull; {pptCost} Kredit</span>
                    <h4 style={{ marginTop: 8 }}>Buat Slide Presentasi Sidang (.pptx)</h4>
                    <p className="npp-muted-sm" style={{ marginTop: 4 }}>
                      Rangkum otomatis Bab I sampai Bab V Anda menjadi 12 slide presentasi rapi
                      dalam 3 pilihan tema akademik siap tampil di depan penguji.
                    </p>
                    <span className="status-pill status-outline" style={{ marginTop: 10 }}>
                      Segera Hadir pada Rilis Berikutnya
                    </span>
                  </div>
                  <div className="npp-next-card">
                    <span className="badge-soft">Latihan Sidang &bull; {defenseCost} Kredit</span>
                    <h4 style={{ marginTop: 8 }}>Simulasi Tanya-Jawab Dosen Penguji</h4>
                    <p className="npp-muted-sm" style={{ marginTop: 4 }}>
                      Latih mental dan ketajaman jawaban Anda dengan 3 karakter dosen penguji
                      (Ramah, Kritis Metodologi, dan Teliti Data) langsung dari isi naskah Anda.
                    </p>
                    <span className="status-pill status-outline" style={{ marginTop: 10 }}>
                      Segera Hadir pada Rilis Berikutnya
                    </span>
                  </div>
                </div>
              </div>
            </div>
          )}

          {/* Footer Navigasi Maju-Mundur Antar-Tahap */}
          <div className="npp-stage-footer">
            <button
              type="button"
              className="btn btn-secondary"
              disabled={activeStage <= 1}
              onClick={() => handleStageChange(Math.max(1, activeStage - 1))}
            >
              &larr; Tahap Sebelumnya
            </button>
            <span className="npp-footer-indicator">
              Tahap {activeStage} / {STUDIO_STAGES.length} &bull;{" "}
              {STUDIO_STAGES[activeStage - 1]?.title}
            </span>
            <button
              type="button"
              className="btn npp-btn-navy"
              disabled={activeStage >= 5}
              onClick={() => handleStageChange(Math.min(5, activeStage + 1))}
            >
              Lanjut Tahap Berikut &rarr;
            </button>
          </div>
        </main>
      </div>
    </div>
  );
}
