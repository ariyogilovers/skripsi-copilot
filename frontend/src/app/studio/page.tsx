"use client";

import { FormEvent, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { brandConfig, getCreditRule } from "@/config/brand.config";
import {
  campusProfilesConfig,
  CampusProfile,
  formatCampusDropdownLabel,
} from "@/config/campus.config";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8010";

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

const FIVE_STAGE_OVERVIEW = [
  { num: 1, title: "Judul & Kerangka", note: "3 opsi judul & peta 9 bagian" },
  { num: 2, title: "Bank Pustaka", note: "Jurnal ilmiah resmi & sitasi" },
  { num: 3, title: "Data Bab IV", note: "Olah Excel/CSV akurat" },
  { num: 4, title: "Naskah 9 Bagian", note: "Cover, Kata Pengantar, Bab I–V & Pustaka" },
  { num: 5, title: "Cek Mutu & Cetak", note: "Skor kesiapan & Word utuh rapi" },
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

function estimateCompletedStageCount(proj: ProjectSummary): number {
  let done = 0;
  if (proj.hasOutline) done += 1;
  if (proj.referenceCount >= 3) done += 1;
  if (proj.wordCount >= 120) done += 1;
  if (proj.completedChapters >= 5) done += 1;
  if (proj.progressPercent >= 85 && proj.referenceCount >= 3) done += 1;
  return Math.max(done, proj.hasOutline ? 1 : 0);
}

export default function SkripsiStudioPage() {
  const router = useRouter();
  const outlineCost = getCreditRule("outline_generator")?.costCredits ?? 5;

  const [campuses, setCampuses] = useState<CampusProfile[]>(campusProfilesConfig.campuses);
  const [balance, setBalance] = useState<number>(20);
  const [projects, setProjects] = useState<ProjectSummary[]>([]);

  // Form Mulai Proyek Baru
  const [topic, setTopic] = useState("");
  const [major, setMajor] = useState("");
  const [researchObject, setResearchObject] = useState("");
  const [degreeLevel, setDegreeLevel] = useState("S1");
  const [campusCode, setCampusCode] = useState("ui");
  const [citationStyle, setCitationStyle] = useState("APA7");
  const [customTitle, setCustomTitle] = useState("");

  // UI states
  const [isLoadingList, setIsLoadingList] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [submittingMode, setSubmittingMode] = useState<"outline" | "blank" | null>(null);
  const [notice, setNotice] = useState<{ kind: "success" | "error"; text: string } | null>(null);

  const campusNameMap = useMemo(() => {
    const map: Record<string, string> = {};
    for (const c of campuses) {
      map[c.code.toLowerCase()] = c.shortName || c.campusName;
    }
    return map;
  }, [campuses]);

  async function refreshWalletAndProjects() {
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

  useEffect(() => {
    refreshWalletAndProjects();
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
    setSubmittingMode(withOutline ? "outline" : "blank");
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

      const createdId = String(createData.id || "");
      if (!withOutline) {
        router.push(`/studio/${createdId}`);
        return;
      }

      const outRes = await fetch(`${API_BASE_URL}/api/projects/${createdId}/generate-outline`, {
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
            "Proyek sudah tersimpan, tetapi kerangka Bab I–V belum bisa disusun. Anda tetap bisa membukanya di Ruang Kerja 5 Tahap."
          ),
        });
        await refreshWalletAndProjects();
        return;
      }

      if (typeof outData.creditsRemaining === "number") {
        setBalance(outData.creditsRemaining);
      }
      router.push(`/studio/${createdId}`);
    } catch {
      setNotice({
        kind: "error",
        text: "Gagal terhubung ke layanan lokal. Pastikan layanan pendamping aktif lalu coba lagi.",
      });
    } finally {
      setIsSubmitting(false);
      setSubmittingMode(null);
    }
  }

  return (
    <div className="npp-surface-page">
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
            <a href="#mulai-proyek-baru" className="btn npp-btn-navy">
              + Proyek Baru
            </a>
          </div>
        </div>
      </header>

      <main className="container studio-hub-main">
        {/* Hero Ringkas Berkelas */}
        <section className="studio-hub-hero">
          <div className="studio-hub-hero-copy">
            <span className="npp-eyebrow-pill">
              Ruang Penyusunan Konsep Skripsi 5 Tahap &bull; {brandConfig.brand.ethicsBadge}
            </span>
            <h1 className="studio-hub-title">
              Susun Skripsi Terarah dari Judul sampai Siap Cetak Kampus
            </h1>
            <p className="studio-hub-sub">
              Bukan editor kosong yang bikin buntu. Setiap proyek dipandu lewat{" "}
              <strong>5 tahap terstruktur</strong> untuk merampungkan{" "}
              <strong>9 bagian naskah utuh</strong> (Cover, Kata Pengantar, Daftar Isi, Bab I–IV,
              Bab V Penutup, hingga Daftar Pustaka) siap cetak sesuai pedoman kampus Anda.
            </p>
          </div>

          <div className="studio-stage-strip" aria-label="Ringkasan 5 Tahap Skripsi Studio">
            {FIVE_STAGE_OVERVIEW.map((st) => (
              <div key={st.num} className="studio-stage-pill-card">
                <span className="studio-stage-num">{st.num}</span>
                <div>
                  <strong>{st.title}</strong>
                  <span>{st.note}</span>
                </div>
              </div>
            ))}
          </div>
        </section>

        {notice && (
          <div
            className={notice.kind === "success" ? "alert alert-success" : "alert alert-danger"}
            role="status"
            style={{ marginBottom: 20 }}
          >
            {notice.text}
          </div>
        )}

        <div className="studio-hub-grid">
          {/* Kolom Kiri: Daftar Proyek Skripsi Saya */}
          <section className="studio-hub-projects" aria-label="Daftar Proyek Skripsi Saya">
            <div className="npp-panel-card">
              <div className="studio-panel-head">
                <div>
                  <span className="npp-section-tag">Ruang Kerja Aktif</span>
                  <h2 className="studio-card-heading">Proyek Skripsi Saya ({projects.length})</h2>
                </div>
                <a href="#mulai-proyek-baru" className="btn btn-secondary btn-sm">
                  + Buat Baru
                </a>
              </div>

              {isLoadingList ? (
                <div className="studio-empty-box">
                  <p>Memuat daftar proyek skripsi Anda...</p>
                </div>
              ) : projects.length === 0 ? (
                <div className="studio-empty-box">
                  <strong>Belum ada proyek skripsi tersimpan</strong>
                  <p>
                    Isi formulir <strong>Mulai Proyek Baru</strong> di samping untuk langsung masuk
                    ke Ruang Kerja 5 Tahap pertama Anda.
                  </p>
                </div>
              ) : (
                <div className="studio-project-stack">
                  {projects.map((proj) => {
                    const doneStages = estimateCompletedStageCount(proj);
                    const campusShort =
                      campusNameMap[proj.campusCode.toLowerCase()] || proj.campusCode.toUpperCase();
                    return (
                      <article key={proj.id} className="npp-project-card">
                        <div className="npp-project-top">
                          <div className="project-card-badges">
                            <span className="npp-chip-navy">{proj.degreeLevel}</span>
                            <span className="badge-soft">{campusShort}</span>
                            <span className="badge-soft">{proj.citationStyle}</span>
                          </div>
                          <span className="npp-stage-count-tag">
                            {doneStages}/5 Tahap Terisi
                          </span>
                        </div>

                        <h3 className="npp-project-title">{proj.title}</h3>
                        {proj.major && (
                          <p className="npp-project-meta-line">
                            {proj.major}
                            {proj.researchObject ? ` • ${proj.researchObject}` : ""}
                          </p>
                        )}

                        {/* Progress Bar 5 Tahap Visual */}
                        <div className="npp-stage-segments" aria-label={`Progres ${proj.progressPercent}%`}>
                          {[1, 2, 3, 4, 5].map((step) => (
                            <span
                              key={step}
                              className={`npp-stage-seg ${step <= doneStages ? "npp-stage-seg-done" : ""}`}
                            />
                          ))}
                        </div>

                        <div className="progress-meta">
                          <span>
                            {proj.wordCount.toLocaleString("id-ID")} kata &bull;{" "}
                            {proj.referenceCount} jurnal asli
                          </span>
                          <strong>{proj.progressPercent}% naskah</strong>
                        </div>

                        <Link
                          href={`/studio/${proj.id}`}
                          className="btn npp-btn-navy btn-full"
                          style={{ marginTop: 4 }}
                        >
                          Buka Ruang Kerja 5 Tahap &rarr;
                        </Link>
                      </article>
                    );
                  })}
                </div>
              )}
            </div>
          </section>

          {/* Kolom Kanan: Form Mulai Proyek Baru (Bersih, 2 Kolom Lega, Tanpa Tumpukan Textarea Draf) */}
          <section id="mulai-proyek-baru" className="studio-hub-form-col">
            <div className="npp-panel-card npp-form-card">
              <div className="studio-panel-head">
                <div>
                  <span className="npp-section-tag">Langkah Awal</span>
                  <h2 className="studio-card-heading">
                    Mulai Proyek Skripsi Baru
                  </h2>
                  <p className="studio-card-sub">
                    Ceritakan ide awal penelitian Anda. Setelah disimpan, Anda akan langsung masuk ke{" "}
                    <strong>Ruang Kerja 5 Tahap</strong> untuk meninjau opsi judul, mengumpulkan
                    jurnal asli, mengolah data Bab IV, dan menyusun naskah.
                  </p>
                </div>
              </div>

              {/* 3 Tombol Ide Cepat Bergaya Chip Interaktif */}
              <div className="studio-quick-ideas">
                <div className="studio-quick-label">
                  Ingin langsung mencoba? Pilih salah satu contoh topik:
                </div>
                <div className="chip-row">
                  {QUICK_IDEAS.map((idea) => (
                    <button
                      key={idea.label}
                      type="button"
                      className="chip chip-interactive"
                      onClick={() => applyQuickIdea(idea)}
                    >
                      + {idea.label}
                    </button>
                  ))}
                </div>
              </div>

              <form onSubmit={(e) => handleCreateProject(true, e)} className="studio-form">
                <div className="field">
                  <label htmlFor="studio-topic">
                    Topik atau Ide Penelitian Utama <span className="req-star">*</span>
                  </label>
                  <textarea
                    id="studio-topic"
                    rows={3}
                    value={topic}
                    onChange={(e) => setTopic(e.target.value)}
                    placeholder="Contoh: Pengaruh penggunaan QRIS dan promosi media sosial terhadap peningkatan omzet UMKM kuliner"
                  />
                </div>

                <div className="studio-form-grid-2">
                  <div className="field">
                    <label htmlFor="studio-major">
                      Jurusan / Program Studi <span className="req-star">*</span>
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

                <div className="studio-form-grid-2">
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
                          {formatCampusDropdownLabel(c)}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="studio-form-grid-2">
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

                  <div className="field">
                    <label htmlFor="studio-title">Judul Sementara (Opsional)</label>
                    <input
                      id="studio-title"
                      type="text"
                      value={customTitle}
                      onChange={(e) => setCustomTitle(e.target.value)}
                      placeholder="Kosongkan agar dibuatkan 3 pilihan judul"
                    />
                  </div>
                </div>

                <div className="ethics-banner">
                  <strong>Prinsip 100% Karya Sendiri:</strong> Setiap usulan kerangka dan draf
                  tampil sebagai <em>bahan tinjauan</em> dengan sumber jelas dan penanda celah data
                  jujur. Anda selalu memegang kendali penuh atas setiap kalimat skripsi Anda.
                </div>

                <div className="studio-form-actions">
                  <button
                    type="submit"
                    className="btn npp-btn-navy btn-lg"
                    disabled={isSubmitting}
                  >
                    {submittingMode === "outline"
                      ? "Menyusun Judul & Kerangka Bab I–V..."
                      : `Buat Proyek & Susun Kerangka Bab I–V (${outlineCost} Kredit)`}
                  </button>
                  <button
                    type="button"
                    className="btn btn-secondary btn-lg"
                    disabled={isSubmitting}
                    onClick={() => handleCreateProject(false)}
                  >
                    {submittingMode === "blank"
                      ? "Menyimpan proyek..."
                      : "Buat Proyek Kosong Dulu (Gratis)"}
                  </button>
                </div>
              </form>
            </div>
          </section>
        </div>
      </main>
    </div>
  );
}
