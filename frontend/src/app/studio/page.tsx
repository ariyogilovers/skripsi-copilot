"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { brandConfig, getCreditRule } from "@/config/brand.config";
import { campusProfilesConfig, CampusProfile } from "@/config/campus.config";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8010";

interface SubchapterItem {
  code: string;
  title: string;
  guidance: string;
}

interface ChapterOutline {
  summary: string;
  estimatedWords: number;
  subchapters: SubchapterItem[];
  keyTips: string[];
}

interface ProjectChapter {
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

interface ProjectReference {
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
}

interface MethodologyRec {
  approach: string;
  design: string;
  dataCollection: string;
  analysisTechnique: string;
  sampleGuidance: string;
}

interface OutlineMeta {
  titleOptions: string[];
  problemStatements: string[];
  researchObjectives: string[];
  methodologyRecommendation: MethodologyRec | null;
  providerUsed: string;
  ethicsReminder: string;
  generatedAt: string | null;
}

interface ProjectSummary {
  id: string;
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
}

interface ProjectDetail extends ProjectSummary {
  outlineMeta: OutlineMeta;
  chapters: ProjectChapter[];
  references: ProjectReference[];
}

const DEGREE_OPTIONS = [
  { value: "S1", label: "Skripsi S1" },
  { value: "S2", label: "Tesis S2" },
  { value: "KTI", label: "KTI Kesehatan" },
];

const CITATION_OPTIONS = [
  { value: "APA7", label: "APA 7 (Umum / Sosial / Ekonomi / Kesehatan)" },
  { value: "IEEE", label: "IEEE (Teknik & Informatika)" },
  { value: "HARVARD", label: "Harvard (Hukum / Pertanian / Bisnis)" },
];

const CHAPTER_STATUS_LABELS: Record<string, string> = {
  not_started: "Belum Mulai",
  outlined: "Kerangka Siap",
  drafting: "Sedang Ditulis",
  revised: "Sedang Direvisi",
  completed: "Selesai",
};

const QUICK_IDEAS = [
  {
    label: "UMKM & Pembayaran QRIS",
    topic: "Pemanfaatan Pembayaran QRIS dan Media Sosial terhadap Omzet Penjualan",
    major: "Manajemen Pemasaran",
    researchObject: "UMKM Kuliner di Kota Bandung",
    degreeLevel: "S1",
  },
  {
    label: "KTI Keperawatan (Puskesmas)",
    topic: "Kepatuhan Diet dan Kontrol Gula Darah pada Pasien Diabetes Melitus Tipe 2",
    major: "Ilmu Keperawatan",
    researchObject: "Puskesmas Wilayah Kota Semarang",
    degreeLevel: "KTI",
  },
  {
    label: "Pendidikan & Metode Belajar",
    topic: "Penerapan Pembelajaran Berbasis Proyek terhadap Kemampuan Berpikir Kritis",
    major: "Pendidikan Guru Sekolah Dasar",
    researchObject: "Siswa Kelas V SDN di Kabupaten Sleman",
    degreeLevel: "S1",
  },
];

function extractErrorMessage(data: unknown, fallback: string): string {
  if (!data || typeof data !== "object") return fallback;
  const detail = (data as { detail?: unknown }).detail;
  if (typeof detail === "string" && detail.trim()) return detail;
  if (detail && typeof detail === "object") {
    const msg = (detail as { message?: unknown }).message;
    if (typeof msg === "string" && msg.trim()) return msg;
  }
  return fallback;
}

export default function SkripsiStudioPage() {
  const outlineCost = getCreditRule("outline_generator")?.costCredits ?? 5;

  const [campuses, setCampuses] = useState<CampusProfile[]>(campusProfilesConfig.campuses);
  const [balance, setBalance] = useState<number>(20);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);
  const [activeProject, setActiveProject] = useState<ProjectDetail | null>(null);
  const [showWizard, setShowWizard] = useState<boolean>(true);
  const [selectedChapterNum, setSelectedChapterNum] = useState<number>(1);

  // Wizard form fields
  const [topic, setTopic] = useState("");
  const [major, setMajor] = useState("");
  const [researchObject, setResearchObject] = useState("");
  const [degreeLevel, setDegreeLevel] = useState("S1");
  const [campusCode, setCampusCode] = useState("ui");
  const [citationStyle, setCitationStyle] = useState("APA7");
  const [customTitle, setCustomTitle] = useState("");

  // Quick chapter draft editor state
  const [draftText, setDraftText] = useState("");
  const [draftStatus, setDraftStatus] = useState("drafting");

  // UI feedback states
  const [isLoadingList, setIsLoadingList] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [isGenerating, setIsGenerating] = useState(false);
  const [isSavingDraft, setIsSavingDraft] = useState(false);
  const [applyingTitle, setApplyingTitle] = useState<string | null>(null);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const campusNameMap = useMemo(() => {
    const map: Record<string, string> = {};
    for (const c of campuses) {
      map[c.code.toLowerCase()] = c.shortName || c.campusName;
    }
    return map;
  }, [campuses]);

  const activeChapter = useMemo(() => {
    if (!activeProject) return null;
    return (
      activeProject.chapters.find((c) => c.chapterNumber === selectedChapterNum) ??
      activeProject.chapters[0] ??
      null
    );
  }, [activeProject, selectedChapterNum]);

  useEffect(() => {
    if (activeChapter) {
      setDraftText(activeChapter.contentText || "");
      setDraftStatus(activeChapter.status || "outlined");
    }
  }, [activeChapter?.id, activeChapter?.chapterNumber, activeChapter?.updatedAt]);

  async function refreshWalletAndProjects(selectProjectId?: string) {
    try {
      const [walletRes, projRes, campRes] = await Promise.all([
        fetch(`${API_BASE_URL}/api/demo/wallet`),
        fetch(`${API_BASE_URL}/api/projects`),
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
      if (projRes.ok) {
        const pData = await projRes.json();
        const list: ProjectSummary[] = Array.isArray(pData.projects) ? pData.projects : [];
        setProjects(list);

        const targetId = selectProjectId || activeProject?.id || list[0]?.id;
        if (targetId) {
          await loadProjectDetail(targetId, false);
        } else {
          setActiveProject(null);
          setShowWizard(true);
        }
      }
    } catch {
      setNotice({
        kind: "error",
        text: "Koneksi ke layanan penyusunan lokal belum aktif. Pastikan aplikasi pendamping sudah dijalankan lalu muat ulang halaman ini.",
      });
    } finally {
      setIsLoadingList(false);
    }
  }

  async function loadProjectDetail(projectId: string, hideWizard = true) {
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${projectId}`);
      if (!res.ok) return;
      const detail: ProjectDetail = await res.json();
      setActiveProject(detail);
      if (hideWizard) setShowWizard(false);
    } catch {
      // Abaikan jika gagal sementara
    }
  }

  useEffect(() => {
    refreshWalletAndProjects();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function applyQuickIdea(idea: (typeof QUICK_IDEAS)[number]) {
    setTopic(idea.topic);
    setMajor(idea.major);
    setResearchObject(idea.researchObject);
    setDegreeLevel(idea.degreeLevel);
    setNotice(null);
  }

  async function handleCreateProject(withOutline: boolean, event?: FormEvent) {
    if (event) event.preventDefault();
    setNotice(null);

    if (!topic.trim()) {
      setNotice({
        kind: "error",
        text: "Isi topik atau ide penelitian Anda terlebih dahulu ya. Kredit Anda tidak terpotong.",
      });
      return;
    }
    if (!major.trim()) {
      setNotice({
        kind: "error",
        text: "Isi jurusan atau program studi Anda terlebih dahulu ya. Kredit Anda tidak terpotong.",
      });
      return;
    }

    setIsSubmitting(true);
    try {
      const createRes = await fetch(`${API_BASE_URL}/api/projects`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          topic: topic.trim(),
          major: major.trim(),
          researchObject: researchObject.trim(),
          degreeLevel,
          campusCode,
          citationStyle,
          title: customTitle.trim() || null,
        }),
      });
      const createData = await createRes.json().catch(() => ({}));
      if (!createRes.ok) {
        setNotice({
          kind: "error",
          text: extractErrorMessage(
            createData,
            "Proyek belum dapat dibuat. Periksa kembali isian Anda ya."
          ),
        });
        return;
      }

      const created: ProjectDetail = createData;
      setActiveProject(created);
      setSelectedChapterNum(1);
      setShowWizard(false);

      if (!withOutline) {
        setNotice({
          kind: "success",
          text: "Proyek baru berhasil disimpan! Anda bisa menyusun kerangka Bab I–V kapan saja.",
        });
        await refreshWalletAndProjects(created.id);
        return;
      }

      setIsGenerating(true);
      const outRes = await fetch(`${API_BASE_URL}/api/projects/${created.id}/generate-outline`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const outData = await outRes.json().catch(() => ({}));
      if (!outRes.ok) {
        setNotice({
          kind: "error",
          text: extractErrorMessage(
            outData,
            "Proyek sudah tersimpan, tetapi kerangka Bab I–V belum bisa disusun. Periksa sisa kredit Anda."
          ),
        });
        await refreshWalletAndProjects(created.id);
        return;
      }

      setActiveProject(outData.project);
      if (typeof outData.creditsRemaining === "number") {
        setBalance(outData.creditsRemaining);
      }
      setNotice({
        kind: "success",
        text: `Berhasil! 3 opsi judul, rumusan masalah, rekomendasi metode, dan kerangka Bab I–V sudah siap (${outData.creditsDebited} kredit terpakai).`,
      });
      setTopic("");
      setMajor("");
      setResearchObject("");
      setCustomTitle("");
      await refreshWalletAndProjects(outData.project.id);
    } catch {
      setNotice({
        kind: "error",
        text: "Gagal terhubung ke layanan lokal. Pastikan layanan pendamping aktif lalu coba lagi.",
      });
    } finally {
      setIsSubmitting(false);
      setIsGenerating(false);
    }
  }

  async function handleGenerateOutlineForActive() {
    if (!activeProject) return;
    setNotice(null);
    setIsGenerating(true);
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${activeProject.id}/generate-outline`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({
          kind: "error",
          text: extractErrorMessage(data, "Kerangka Bab I–V belum dapat disusun saat ini."),
        });
        return;
      }
      setActiveProject(data.project);
      if (typeof data.creditsRemaining === "number") {
        setBalance(data.creditsRemaining);
      }
      setNotice({
        kind: "success",
        text: `Kerangka Bab I–V & 3 opsi judul berhasil diperbarui (${data.creditsDebited} kredit terpakai).`,
      });
      await refreshWalletAndProjects(data.project.id);
    } catch {
      setNotice({
        kind: "error",
        text: "Tidak dapat terhubung ke layanan lokal untuk menyusun kerangka.",
      });
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleApplyTitleOption(chosenTitle: string) {
    if (!activeProject) return;
    setApplyingTitle(chosenTitle);
    setNotice(null);
    try {
      const res = await fetch(`${API_BASE_URL}/api/projects/${activeProject.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ title: chosenTitle }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({
          kind: "error",
          text: extractErrorMessage(data, "Judul proyek belum berhasil diperbarui."),
        });
        return;
      }
      setActiveProject(data);
      setProjects((prev) =>
        prev.map((p) => (p.id === data.id ? { ...p, title: data.title } : p))
      );
      setNotice({
        kind: "success",
        text: "Judul terpilih berhasil diterapkan ke proyek skripsi Anda!",
      });
    } catch {
      setNotice({
        kind: "error",
        text: "Gagal memperbarui judul proyek. Coba lagi beberapa saat.",
      });
    } finally {
      setApplyingTitle(null);
    }
  }

  async function handleSaveChapterDraft() {
    if (!activeProject || !activeChapter) return;
    setIsSavingDraft(true);
    setNotice(null);
    try {
      const res = await fetch(
        `${API_BASE_URL}/api/projects/${activeProject.id}/chapters/${activeChapter.chapterNumber}`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            contentText: draftText,
            contentHtml: draftText
              .split(/\n+/)
              .filter((p) => p.trim())
              .map((p) => `<p>${p.trim()}</p>`)
              .join(""),
            status: draftStatus,
          }),
        }
      );
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        setNotice({
          kind: "error",
          text: extractErrorMessage(data, "Draf bab belum berhasil disimpan."),
        });
        return;
      }
      await refreshWalletAndProjects(activeProject.id);
      setNotice({
        kind: "success",
        text: `${activeChapter.chapterCode} berhasil disimpan (${data.chapter.wordCount} kata, progres keseluruhan ${data.progressPercent}%).`,
      });
    } catch {
      setNotice({
        kind: "error",
        text: "Gagal menyimpan draf bab. Pastikan layanan lokal sedang aktif.",
      });
    } finally {
      setIsSavingDraft(false);
    }
  }

  return (
    <div>
      <header className="topbar">
        <div className="container topbar-inner">
          <Link href="/" className="brand-mark">
            {brandConfig.brand.name}
          </Link>
          <nav className="nav-links" aria-label="Navigasi aplikasi">
            <Link href="/studio" className="nav-active">
              Skripsi Studio
            </Link>
            <Link href="/format">Auto-Format (.docx)</Link>
            <Link href="/jurnal">Cari Jurnal Asli</Link>
            <Link href="/#harga">Paket Harga</Link>
          </nav>
          <div className="nav-actions">
            <span className="credit-pill">Sisa Kredit: {balance}</span>
            <button
              type="button"
              className="btn btn-primary"
              onClick={() => {
                setShowWizard(true);
                setNotice(null);
              }}
            >
              + Proyek Baru
            </button>
          </div>
        </div>
      </header>

      <main className="container">
        <section className="section" style={{ paddingBottom: 20 }}>
          <span className="ethics-pill">
            Ruang Kerja 0 sampai Sidang &bull; {brandConfig.brand.ethicsBadge}
          </span>
          <h1 className="section-title" style={{ marginTop: 12 }}>
            Skripsi Studio: Mulai dari Judul hingga Siap Sidang
          </h1>
          <p className="section-sub" style={{ marginBottom: 0 }}>
            Susun ide judul, rumusan masalah, rekomendasi metode, dan peta Bab I–V dalam satu
            ruang kerja terpadu. Tetap 100% karya Anda sendiri, siap didiskusikan dengan dosen
            pembimbing.
          </p>
        </section>

        {notice && (
          <div
            className={notice.kind === "success" ? "alert alert-success" : "alert alert-danger"}
            role="status"
            style={{ marginBottom: 18 }}
          >
            {notice.text}
          </div>
        )}

        <div className="studio-layout">
          {/* Kolom Kiri: Daftar Proyek Saya */}
          <aside className="studio-sidebar">
            <div className="card">
              <div className="studio-sidebar-head">
                <h2 style={{ fontSize: "1.05rem" }}>Proyek Skripsi Saya ({projects.length})</h2>
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ padding: "6px 12px", fontSize: "0.84rem" }}
                  onClick={() => setShowWizard(true)}
                >
                  + Baru
                </button>
              </div>

              {isLoadingList ? (
                <p style={{ color: "var(--muted)", fontSize: "0.92rem", marginTop: 12 }}>
                  Memuat daftar proyek Anda...
                </p>
              ) : projects.length === 0 ? (
                <div className="studio-empty-sidebar">
                  <p style={{ fontWeight: 700, marginBottom: 4 }}>Belum ada proyek skripsi</p>
                  <p style={{ color: "var(--muted)", fontSize: "0.88rem" }}>
                    Isi formulir Mulai dari 0 di samping untuk menyusun judul dan kerangka Bab I–V
                    pertama Anda.
                  </p>
                </div>
              ) : (
                <div className="project-list">
                  {projects.map((proj) => {
                    const isSelected = !showWizard && activeProject?.id === proj.id;
                    return (
                      <div
                        key={proj.id}
                        className={`project-card ${isSelected ? "project-card-active" : ""}`}
                      >
                        <button
                          type="button"
                          style={{
                            background: "transparent",
                            border: "none",
                            textAlign: "left",
                            padding: 0,
                            cursor: "pointer",
                            display: "flex",
                            flexDirection: "column",
                            gap: 8,
                            width: "100%",
                          }}
                          onClick={() => loadProjectDetail(proj.id, true)}
                        >
                          <div className="project-card-badges">
                            <span className="badge-soft">{proj.degreeLevel}</span>
                            <span className="badge-soft">
                              {campusNameMap[proj.campusCode.toLowerCase()] || proj.campusCode.toUpperCase()}
                            </span>
                          </div>
                          <div className="project-card-title">{proj.title}</div>
                          <div className="progress-meta">
                            <span>Progres Bab I–V</span>
                            <strong>{proj.progressPercent}%</strong>
                          </div>
                          <div className="progress-track">
                            <div
                              className="progress-fill"
                              style={{ width: `${Math.max(4, proj.progressPercent)}%` }}
                            />
                          </div>
                          <div className="project-card-foot">
                            <span>{proj.wordCount} kata</span>
                            <span>&bull;</span>
                            <span>{proj.referenceCount} jurnal tersimpan</span>
                          </div>
                        </button>
                        <Link
                          href={`/studio/${proj.id}`}
                          className="btn btn-primary"
                          style={{ width: "100%", padding: "7px 12px", fontSize: "0.84rem", marginTop: 4 }}
                        >
                          Buka Editor Skripsi &rarr;
                        </Link>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            <div className="card" style={{ marginTop: 16 }}>
              <h3 style={{ fontSize: "0.98rem", marginBottom: 8 }}>Alur Kerja di Studio</h3>
              <ol className="studio-checklist">
                <li>Masukkan topik, jurusan, dan objek penelitian.</li>
                <li>Pilih 1 dari 3 saran judul akademik terbaik.</li>
                <li>Tulis isi tiap bab mengikuti panduan subbab.</li>
                <li>Cari jurnal asli di menu Cari Jurnal Asli.</li>
                <li>Rapikan hasil akhir Word di menu Auto-Format.</li>
              </ol>
            </div>
          </aside>

          {/* Kolom Utama: Wizard Mulai dari 0 ATAU Ruang Detail Proyek */}
          <section className="studio-main">
            {showWizard || !activeProject ? (
              <div className="card">
                <div className="studio-panel-head">
                  <div>
                    <span className="badge-soft">Langkah Awal</span>
                    <h2 style={{ fontSize: "1.35rem", marginTop: 6 }}>
                      Mulai Skripsi dari 0 (Judul &amp; Kerangka Bab I–V)
                    </h2>
                    <p style={{ color: "var(--muted)", fontSize: "0.94rem", marginTop: 4 }}>
                      Ceritakan ide awal Anda. Asisten akan membantu merumuskan 3 opsi judul,
                      rumusan masalah, rekomendasi metode, dan peta subbab Bab I–V.
                    </p>
                  </div>
                  {activeProject && (
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => setShowWizard(false)}
                    >
                      Kembali ke Proyek Aktif
                    </button>
                  )}
                </div>

                <div style={{ marginTop: 16 }}>
                  <div style={{ fontSize: "0.86rem", fontWeight: 700, color: "var(--muted)" }}>
                    Butuh inspirasi cepat? Coba isi otomatis dari contoh:
                  </div>
                  <div className="chip-row">
                    {QUICK_IDEAS.map((idea) => (
                      <button
                        key={idea.label}
                        type="button"
                        className="chip"
                        onClick={() => applyQuickIdea(idea)}
                      >
                        {idea.label}
                      </button>
                    ))}
                  </div>
                </div>

                <form
                  onSubmit={(e) => handleCreateProject(true, e)}
                  className="studio-form"
                  style={{ marginTop: 18 }}
                >
                  <div className="field">
                    <label htmlFor="studio-topic">
                      Topik atau Ide Penelitian Utama <span style={{ color: "#b91c1c" }}>*</span>
                    </label>
                    <textarea
                      id="studio-topic"
                      rows={3}
                      value={topic}
                      onChange={(e) => setTopic(e.target.value)}
                      placeholder="Contoh: Pengaruh penggunaan QRIS dan promosi media sosial terhadap peningkatan omzet UMKM kuliner"
                    />
                  </div>

                  <div className="filter-grid">
                    <div className="field">
                      <label htmlFor="studio-major">
                        Jurusan / Program Studi <span style={{ color: "#b91c1c" }}>*</span>
                      </label>
                      <input
                        id="studio-major"
                        type="text"
                        value={major}
                        onChange={(e) => setMajor(e.target.value)}
                        placeholder="Contoh: Manajemen, Keperawatan, Informatika, Hukum"
                      />
                    </div>

                    <div className="field">
                      <label htmlFor="studio-object">Objek / Lokasi Penelitian</label>
                      <input
                        id="studio-object"
                        type="text"
                        value={researchObject}
                        onChange={(e) => setResearchObject(e.target.value)}
                        placeholder="Contoh: UMKM Kuliner Kota Bandung / Puskesmas X"
                      />
                    </div>
                  </div>

                  <div className="filter-grid">
                    <div className="field">
                      <label htmlFor="studio-degree">Jenjang Karya Ilmiah</label>
                      <select
                        id="studio-degree"
                        value={degreeLevel}
                        onChange={(e) => setDegreeLevel(e.target.value)}
                      >
                        {DEGREE_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="field">
                      <label htmlFor="studio-campus">Pedoman Format Kampus</label>
                      <select
                        id="studio-campus"
                        value={campusCode}
                        onChange={(e) => setCampusCode(e.target.value)}
                      >
                        {campuses.map((c) => (
                          <option key={c.code} value={c.code}>
                            {c.campusName} ({c.shortName})
                          </option>
                        ))}
                      </select>
                    </div>

                    <div className="field">
                      <label htmlFor="studio-citation">Gaya Daftar Pustaka</label>
                      <select
                        id="studio-citation"
                        value={citationStyle}
                        onChange={(e) => setCitationStyle(e.target.value)}
                      >
                        {CITATION_OPTIONS.map((opt) => (
                          <option key={opt.value} value={opt.value}>
                            {opt.label}
                          </option>
                        ))}
                      </select>
                    </div>
                  </div>

                  <div className="field">
                    <label htmlFor="studio-title">Judul Sementara (Opsional)</label>
                    <input
                      id="studio-title"
                      type="text"
                      value={customTitle}
                      onChange={(e) => setCustomTitle(e.target.value)}
                      placeholder="Kosongkan bila ingin dibuatkan 3 pilihan judul otomatis"
                    />
                  </div>

                  <div className="ethics-banner">
                    <strong>Komitmen Karya Sendiri:</strong> Hasil kerangka adalah panduan struktur
                    akademik untuk mempermudah Anda berpikir dan berdiskusi dengan dosen
                    pembimbing, bukan tulisan instan siap kumpul.
                  </div>

                  <div className="action-row" style={{ marginTop: 4 }}>
                    <button
                      type="submit"
                      className="btn btn-primary"
                      disabled={isSubmitting || isGenerating}
                    >
                      {isSubmitting || isGenerating
                        ? "Sedang menyusun kerangka Bab I–V..."
                        : `Buat Proyek & Susun Kerangka Bab I–V (${outlineCost} Kredit)`}
                    </button>
                    <button
                      type="button"
                      className="btn btn-secondary"
                      disabled={isSubmitting || isGenerating}
                      onClick={() => handleCreateProject(false)}
                    >
                      Simpan Proyek Kosong Dulu (Gratis)
                    </button>
                  </div>
                </form>
              </div>
            ) : (
              <div className="studio-detail-stack">
                {/* Ringkasan Proyek Aktif */}
                <div className="card">
                  <div className="studio-panel-head">
                    <div>
                      <div className="project-card-badges" style={{ marginBottom: 8 }}>
                        <span className="badge-soft">{activeProject.degreeLevel}</span>
                        <span className="badge-soft">
                          {campusNameMap[activeProject.campusCode.toLowerCase()] ||
                            activeProject.campusCode.toUpperCase()}
                        </span>
                        <span className="badge-soft">Sitasi {activeProject.citationStyle}</span>
                      </div>
                      <h2 style={{ fontSize: "1.3rem", lineHeight: 1.35 }}>
                        {activeProject.title}
                      </h2>
                      <p style={{ color: "var(--muted)", fontSize: "0.92rem", marginTop: 6 }}>
                        <strong>Jurusan:</strong> {activeProject.major || "-"} &bull;{" "}
                        <strong>Objek/Lokasi:</strong> {activeProject.researchObject || "-"}
                      </p>
                    </div>

                    <div className="action-row">
                      <Link href={`/studio/${activeProject.id}`} className="btn btn-primary">
                        Buka Editor Skripsi &rarr;
                      </Link>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        disabled={isGenerating}
                        onClick={handleGenerateOutlineForActive}
                      >
                        {isGenerating
                          ? "Menyusun kerangka..."
                          : activeProject.hasOutline
                          ? `Susun Ulang Kerangka (${outlineCost} Kredit)`
                          : `Susun Kerangka Bab I–V (${outlineCost} Kredit)`}
                      </button>
                      <Link href="/jurnal" className="btn btn-secondary">
                        Cari Jurnal Asli
                      </Link>
                    </div>
                  </div>

                  <div style={{ marginTop: 16 }}>
                    <div className="progress-meta">
                      <span>
                        Progres Keseluruhan Bab I–V ({activeProject.outlinedChapters}/5 bab sudah
                        berkerangka &bull; {activeProject.wordCount} kata tersimpan)
                      </span>
                      <strong>{activeProject.progressPercent}%</strong>
                    </div>
                    <div className="progress-track" style={{ height: 10 }}>
                      <div
                        className="progress-fill"
                        style={{ width: `${Math.max(4, activeProject.progressPercent)}%` }}
                      />
                    </div>
                  </div>
                </div>

                {/* Pengingat Etis */}
                {activeProject.outlineMeta.ethicsReminder && (
                  <div className="ethics-banner">
                    <strong>Pengingat Karya Asli:</strong>{" "}
                    {activeProject.outlineMeta.ethicsReminder}
                  </div>
                )}

                {/* 3 Opsi Judul Akademik */}
                {activeProject.outlineMeta.titleOptions.length > 0 && (
                  <div className="card">
                    <h3 style={{ fontSize: "1.08rem", marginBottom: 4 }}>
                      3 Pilihan Judul Akademik Siap Pakai
                    </h3>
                    <p style={{ color: "var(--muted)", fontSize: "0.9rem", marginBottom: 14 }}>
                      Klik tombol <strong>Pakai Judul Ini</strong> untuk langsung menjadikannya
                      judul utama proyek skripsi Anda.
                    </p>
                    <div className="title-option-list">
                      {activeProject.outlineMeta.titleOptions.map((option, idx) => {
                        const isCurrent = activeProject.title.trim() === option.trim();
                        return (
                          <div
                            key={option}
                            className={`title-option-card ${
                              isCurrent ? "title-option-active" : ""
                            }`}
                          >
                            <div>
                              <span className="badge-soft">Opsi {idx + 1}</span>
                              <p style={{ fontWeight: 700, marginTop: 6 }}>{option}</p>
                            </div>
                            <button
                              type="button"
                              className={isCurrent ? "btn btn-secondary" : "btn btn-primary"}
                              disabled={isCurrent || applyingTitle === option}
                              onClick={() => handleApplyTitleOption(option)}
                            >
                              {isCurrent
                                ? "Judul Aktif"
                                : applyingTitle === option
                                ? "Menerapkan..."
                                : "Pakai Judul Ini"}
                            </button>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* Rumusan Masalah, Tujuan & Rekomendasi Metode */}
                {activeProject.outlineMeta.problemStatements.length > 0 && (
                  <div className="studio-two-col">
                    <div className="card">
                      <h3 style={{ fontSize: "1.05rem", marginBottom: 10 }}>
                        Rumusan Masalah &amp; Tujuan Penelitian
                      </h3>
                      <div style={{ marginBottom: 14 }}>
                        <div className="mini-heading">Rumusan Masalah</div>
                        <ol className="studio-ordered">
                          {activeProject.outlineMeta.problemStatements.map((item) => (
                            <li key={item}>{item}</li>
                          ))}
                        </ol>
                      </div>
                      <div>
                        <div className="mini-heading">Tujuan Penelitian</div>
                        <ol className="studio-ordered">
                          {activeProject.outlineMeta.researchObjectives.map((item) => (
                            <li key={item}>{item}</li>
                          ))}
                        </ol>
                      </div>
                    </div>

                    {activeProject.outlineMeta.methodologyRecommendation && (
                      <div className="card">
                        <h3 style={{ fontSize: "1.05rem", marginBottom: 10 }}>
                          Rekomendasi Metode Penelitian
                        </h3>
                        <dl className="method-list">
                          <div>
                            <dt>Pendekatan</dt>
                            <dd>{activeProject.outlineMeta.methodologyRecommendation.approach}</dd>
                          </div>
                          <div>
                            <dt>Rancangan</dt>
                            <dd>{activeProject.outlineMeta.methodologyRecommendation.design}</dd>
                          </div>
                          <div>
                            <dt>Pengumpulan Data</dt>
                            <dd>
                              {activeProject.outlineMeta.methodologyRecommendation.dataCollection}
                            </dd>
                          </div>
                          <div>
                            <dt>Analisis Data</dt>
                            <dd>
                              {
                                activeProject.outlineMeta.methodologyRecommendation
                                  .analysisTechnique
                              }
                            </dd>
                          </div>
                          <div>
                            <dt>Panduan Sampel / Informan</dt>
                            <dd>
                              {activeProject.outlineMeta.methodologyRecommendation.sampleGuidance}
                            </dd>
                          </div>
                        </dl>
                      </div>
                    )}
                  </div>
                )}

                {/* Peta Kerangka Bab I-V & Simpan Draf */}
                <div className="card">
                  <h3 style={{ fontSize: "1.1rem", marginBottom: 6 }}>
                    Peta Kerangka &amp; Draf Bab I–V
                  </h3>
                  <p style={{ color: "var(--muted)", fontSize: "0.9rem", marginBottom: 14 }}>
                    Pilih bab di bawah untuk melihat panduan subbab, lalu tulis atau simpan draf
                    awal Anda.
                  </p>

                  <div className="chapter-tabs" role="tablist" aria-label="Daftar Bab Skripsi">
                    {activeProject.chapters.map((ch) => (
                      <button
                        key={ch.id}
                        type="button"
                        role="tab"
                        aria-selected={selectedChapterNum === ch.chapterNumber}
                        className={`chapter-tab ${
                          selectedChapterNum === ch.chapterNumber ? "chapter-tab-active" : ""
                        }`}
                        onClick={() => setSelectedChapterNum(ch.chapterNumber)}
                      >
                        <strong>{ch.chapterCode}</strong>
                        <span>{CHAPTER_STATUS_LABELS[ch.status] || ch.status}</span>
                      </button>
                    ))}
                  </div>

                  {activeChapter && (
                    <div className="chapter-panel">
                      <div className="studio-panel-head" style={{ marginBottom: 12 }}>
                        <div>
                          <h4 style={{ fontSize: "1.06rem" }}>
                            {activeChapter.chapterCode}: {activeChapter.title}
                          </h4>
                          {activeChapter.outline.summary && (
                            <p style={{ color: "var(--muted)", fontSize: "0.92rem", marginTop: 4 }}>
                              {activeChapter.outline.summary}
                            </p>
                          )}
                        </div>
                        <span className="badge-soft">
                          {activeChapter.wordCount} kata tersimpan
                          {activeChapter.outline.estimatedWords > 0
                            ? ` • Target ~${activeChapter.outline.estimatedWords} kata`
                            : ""}
                        </span>
                      </div>

                      {activeChapter.outline.subchapters.length > 0 ? (
                        <div className="subchapter-list">
                          {activeChapter.outline.subchapters.map((sub) => (
                            <div key={sub.code} className="subchapter-item">
                              <div className="subchapter-title">
                                {sub.code} {sub.title}
                              </div>
                              <p className="subchapter-guidance">{sub.guidance}</p>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <div className="studio-empty-sidebar" style={{ marginBottom: 14 }}>
                          Kerangka subbab untuk {activeChapter.chapterCode} belum dibuat. Klik
                          tombol <strong>Susun Kerangka Bab I–V ({outlineCost} Kredit)</strong> di
                          atas agar panduan otomatis muncul di sini.
                        </div>
                      )}

                      {activeChapter.outline.keyTips.length > 0 && (
                        <div className="tips-box">
                          <strong>Tips Penting {activeChapter.chapterCode}:</strong>
                          <ul>
                            {activeChapter.outline.keyTips.map((tip) => (
                              <li key={tip}>{tip}</li>
                            ))}
                          </ul>
                        </div>
                      )}

                      {/* Kotak Tulis & Simpan Draf Cepat */}
                      <div className="draft-box">
                        <div className="studio-panel-head" style={{ marginBottom: 8 }}>
                          <label
                            htmlFor="chapter-draft-input"
                            style={{ fontWeight: 700, fontSize: "0.95rem" }}
                          >
                            Draf Naskah {activeChapter.chapterCode}
                          </label>
                          <div className="action-row">
                            <label
                              htmlFor="chapter-status-select"
                              style={{ fontSize: "0.85rem", color: "var(--muted)" }}
                            >
                              Status Bab:
                            </label>
                            <select
                              id="chapter-status-select"
                              value={draftStatus}
                              onChange={(e) => setDraftStatus(e.target.value)}
                              style={{ padding: "6px 10px", borderRadius: 8 }}
                            >
                              {Object.entries(CHAPTER_STATUS_LABELS).map(([val, lbl]) => (
                                <option key={val} value={val}>
                                  {lbl}
                                </option>
                              ))}
                            </select>
                          </div>
                        </div>

                        <textarea
                          id="chapter-draft-input"
                          rows={6}
                          value={draftText}
                          onChange={(e) => setDraftText(e.target.value)}
                          placeholder={`Mulai ketik atau tempel draf ${activeChapter.chapterCode} Anda di sini...`}
                          style={{ width: "100%" }}
                        />

                        <div className="action-row" style={{ marginTop: 10 }}>
                          <button
                            type="button"
                            className="btn btn-primary"
                            disabled={isSavingDraft}
                            onClick={handleSaveChapterDraft}
                          >
                            {isSavingDraft ? "Menyimpan..." : `Simpan Draf ${activeChapter.chapterCode}`}
                          </button>
                          <span style={{ fontSize: "0.86rem", color: "var(--muted)" }}>
                            Menyimpan draf gratis (0 kredit) dan otomatis menghitung jumlah kata.
                          </span>
                        </div>
                      </div>
                    </div>
                  )}
                </div>

                {/* Daftar Pustaka Tersimpan */}
                <div className="card">
                  <div className="studio-panel-head">
                    <div>
                      <h3 style={{ fontSize: "1.05rem" }}>
                        Daftar Pustaka Proyek ({activeProject.references.length})
                      </h3>
                      <p style={{ color: "var(--muted)", fontSize: "0.88rem", marginTop: 2 }}>
                        Koleksi jurnal ilmiah asli bertautan resmi yang terhubung ke proyek ini.
                      </p>
                    </div>
                    <Link href="/jurnal" className="btn btn-secondary">
                      + Cari Jurnal Asli
                    </Link>
                  </div>

                  {activeProject.references.length === 0 ? (
                    <p style={{ color: "var(--muted)", fontSize: "0.9rem", marginTop: 12 }}>
                      Belum ada jurnal tersimpan pada proyek ini. Gunakan menu{" "}
                      <strong>Cari Jurnal Asli</strong> untuk menemukan referensi nyata dan
                      menyalin daftar pustaka otomatis.
                    </p>
                  ) : (
                    <div className="ref-list" style={{ marginTop: 12 }}>
                      {activeProject.references.map((ref) => (
                        <div key={ref.id} className="citation-box">
                          <div style={{ fontWeight: 700, marginBottom: 4 }}>{ref.title}</div>
                          <div style={{ fontSize: "0.88rem", color: "var(--muted)" }}>
                            {ref.citationApa7 || `${ref.journalName} (${ref.year ?? "-"})`}
                          </div>
                          <a
                            href={ref.doiUrl}
                            target="_blank"
                            rel="noreferrer"
                            style={{
                              display: "inline-block",
                              marginTop: 6,
                              fontSize: "0.85rem",
                              color: "var(--primary)",
                              fontWeight: 700,
                            }}
                          >
                            Buka Sumber Resmi &rarr;
                          </a>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}
          </section>
        </div>
      </main>
    </div>
  );
}
