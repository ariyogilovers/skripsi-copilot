"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { brandConfig } from "@/config/brand.config";
import { campusProfilesConfig, type CampusProfile } from "@/config/campus.config";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8010";
const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024;

interface WalletState {
  balance: number;
  dailyUsed: number;
  dailyCap: number;
  autoFormatCost: number;
}

interface FormatSuccessState {
  downloadUrl: string;
  filename: string;
  campusName: string;
  creditsDebited: number;
  creditsRemaining: number | null;
}

const TOOLTIPS: Record<string, string> = {
  top: "Jarak kosong dari tepi atas kertas ke baris tulisan pertama. Umumnya kampus memakai 3 cm atau 4 cm.",
  left: "Jarak kosong di sisi kiri kertas. Biasanya dibuat lebih lebar (4 cm) supaya tulisan tidak ikut terjepit saat skripsi dijilid.",
  bottom:
    "Jarak kosong dari baris tulisan terakhir ke tepi bawah kertas. Standar yang paling sering dipakai adalah 3 cm.",
  right: "Jarak kosong di sisi kanan kertas. Umumnya kampus memakai ukuran 3 cm.",
  font: "Pilih jenis huruf utama sesuai panduan prodi Anda. Times New Roman paling sering digunakan untuk skripsi dan tesis di Indonesia.",
  size: "Ukuran huruf untuk paragraf isi. Biasanya 12 pt untuk Times New Roman, atau 11 pt untuk Arial dan Calibri.",
  spacing:
    "Kelonggaran jarak antarbaris tulisan. Mayoritas kampus meminta 1,5 spasi atau 2 spasi agar dosen pembimbing mudah membaca dan memberi coretan revisi.",
  pageRule:
    "Halaman sebelum BAB I (seperti Kata Pengantar & Daftar Isi) otomatis memakai angka Romawi kecil (i, ii, iii). Mulai BAB I dan seterusnya otomatis berganti menjadi angka biasa (1, 2, 3).",
  pagePos:
    'Atur posisi nomor halaman sesuai aturan kampus Anda. Jika buku pedoman tidak menyebutkan aturan khusus, pilih "Bawah Tengah" agar aman.',
};

export default function FormatDocxPage() {
  const autoFormatCost =
    brandConfig.creditRules.find((r) => r.featureCode === "auto_format_docx")?.costCredits ?? 5;

  const [campuses, setCampuses] = useState<CampusProfile[]>(campusProfilesConfig.campuses);
  const [campusSearch, setCampusSearch] = useState<string>("");
  const [selectedCampus, setSelectedCampus] = useState<string>("ui");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [activeTooltip, setActiveTooltip] = useState<string | null>(null);
  const [guideTab, setGuideTab] = useState<"word" | "gdocs">("word");

  // Mode pengaturan bebas (Atur Margin Sendiri)
  const defaults = campusProfilesConfig.customModeDefaults;
  const constraints = campusProfilesConfig.customConstraints;
  const [marginTop, setMarginTop] = useState<string>("4");
  const [marginLeft, setMarginLeft] = useState<string>("4");
  const [marginBottom, setMarginBottom] = useState<string>("3");
  const [marginRight, setMarginRight] = useState<string>("3");
  const [fontName, setFontName] = useState<string>(defaults.fontName);
  const [fontSizePt, setFontSizePt] = useState<string>(String(defaults.fontSizePt));
  const [lineSpacing, setLineSpacing] = useState<string>(String(defaults.lineSpacing));
  const [pageNumberPosition, setPageNumberPosition] = useState<string>("top_right");

  const [wallet, setWallet] = useState<WalletState | null>(null);
  const [isProcessing, setIsProcessing] = useState(false);
  const [loadingStage, setLoadingStage] = useState<string>("");
  const [errorTitle, setErrorTitle] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [success, setSuccess] = useState<FormatSuccessState | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    let active = true;

    async function loadInitialData() {
      try {
        const [campRes, walletRes] = await Promise.all([
          fetch(`${API_BASE_URL}/api/campuses`),
          fetch(`${API_BASE_URL}/api/demo/wallet`),
        ]);
        if (active && campRes.ok) {
          const data = await campRes.json();
          if (Array.isArray(data.campuses) && data.campuses.length > 0) {
            setCampuses(data.campuses);
          }
        }
        if (active && walletRes.ok) {
          const w = await walletRes.json();
          setWallet({
            balance: Number(w.balance ?? 20),
            dailyUsed: Number(w.dailyUsed ?? 0),
            dailyCap: Number(w.dailyCap ?? 10),
            autoFormatCost: Number(w.autoFormatCost ?? autoFormatCost),
          });
        }
      } catch {
        // Fallback aman jika layanan lokal belum dinyalakan
      }
    }

    loadInitialData();
    return () => {
      active = false;
    };
  }, [autoFormatCost]);

  useEffect(() => {
    return () => {
      if (success?.downloadUrl) {
        URL.revokeObjectURL(success.downloadUrl);
      }
    };
  }, [success]);

  const filteredCampuses = useMemo(() => {
    const q = campusSearch.trim().toLowerCase();
    if (!q) return campuses;
    return campuses.filter(
      (c) =>
        c.campusName.toLowerCase().includes(q) ||
        c.shortName.toLowerCase().includes(q) ||
        c.code.toLowerCase().includes(q)
    );
  }, [campuses, campusSearch]);

  const activeProfile = useMemo(() => {
    if (selectedCampus === "custom" || !selectedCampus) {
      return null;
    }
    return campuses.find((c) => c.code === selectedCampus) ?? null;
  }, [campuses, selectedCampus]);

  function applyCommonStandard() {
    setMarginTop("4");
    setMarginLeft("4");
    setMarginBottom("3");
    setMarginRight("3");
    setFontName("Times New Roman");
    setFontSizePt("12");
    setLineSpacing("1.5");
    setPageNumberPosition("top_right");
  }

  function toggleTooltip(key: string) {
    setActiveTooltip((prev) => (prev === key ? null : key));
  }

  function validateAndPickFile(file: File | null) {
    setErrorTitle(null);
    setErrorMsg(null);
    if (!file) return;

    if (!file.name.toLowerCase().endsWith(".docx")) {
      setSelectedFile(null);
      setErrorTitle("Format file belum sesuai");
      setErrorMsg(
        'Fitur Auto-Format khusus untuk file Microsoft Word berakhiran .docx. Jika naskah Anda masih berupa PDF atau Word versi lama (.doc), buka dulu di Word lalu pilih "Simpan Sebagai (.docx)" dan unggah kembali. Kredit Anda tidak terpotong.'
      );
      return;
    }
    if (file.size === 0) {
      setSelectedFile(null);
      setErrorTitle("Naskah masih kosong");
      setErrorMsg(
        "Kami tidak menemukan tulisan di dalam file Word yang Anda unggah. Pastikan Anda memilih file skripsi yang sudah berisi teks, lalu coba lagi. Kredit Anda tidak terpotong."
      );
      return;
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      setSelectedFile(null);
      setErrorTitle("Ukuran file melebihi 10 MB");
      setErrorMsg(
        "Ukuran naskah Anda saat ini lebih dari batas maksimal 10 MB. Biasanya ini terjadi karena ada foto atau grafik beresolusi sangat besar di dalam dokumen. Coba perkecil ukuran gambar di Word terlebih dahulu, atau unggah naskah secara bertahap. Kredit Anda tidak terpotong."
      );
      return;
    }
    setSelectedFile(file);
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    setErrorTitle(null);
    setErrorMsg(null);

    if (!selectedFile) {
      setErrorTitle("Pilih file Word dulu ya");
      setErrorMsg(
        "Silakan unggah file Microsoft Word (.docx) yang ingin Anda rapikan terlebih dahulu. Kredit Anda tidak terpotong."
      );
      return;
    }

    if (!selectedCampus) {
      setErrorTitle("Pilih pedoman kampus dulu ya");
      setErrorMsg(
        'Anda belum memilih pedoman format kampus. Silakan pilih salah satu dari 10 kampus yang tersedia di daftar, atau klik "Atur Margin Sendiri" jika kampus Anda belum tercantum.'
      );
      return;
    }

    setIsProcessing(true);
    setLoadingStage("Sebentar ya, kami sedang membaca isi dan susunan bab di naskah Anda...");
    try {
      const formData = new FormData();
      formData.append("file", selectedFile);
      formData.append("campus_code", selectedCampus);

      if (selectedCampus === "custom") {
        formData.append("margin_top_cm", marginTop);
        formData.append("margin_left_cm", marginLeft);
        formData.append("margin_bottom_cm", marginBottom);
        formData.append("margin_right_cm", marginRight);
        formData.append("font_name", fontName);
        formData.append("font_size_pt", fontSizePt);
        formData.append("line_spacing", lineSpacing);
      }

      setLoadingStage(
        "Sedang merapikan margin, huruf, spasi, nomor halaman Romawi-Arab, dan struktur Daftar Isi..."
      );
      const response = await fetch(`${API_BASE_URL}/api/format/docx`, {
        method: "POST",
        body: formData,
      });

      if (!response.ok) {
        let friendlyTitle = "Proses belum berhasil";
        let friendlyMessage =
          "Koneksi sedang melambat. Tenang, kredit Anda tidak terpotong karena proses belum selesai. Tunggu beberapa detik lalu coba lagi.";
        try {
          const errData = await response.json();
          if (response.status === 402) {
            friendlyTitle = "Kredit belum cukup untuk merapikan naskah";
          } else if (response.status === 429) {
            friendlyTitle = "Batas pemakaian harian sudah tercapai";
          } else if (response.status === 400) {
            friendlyTitle = "Periksa kembali file atau pengaturan Anda";
          }
          if (typeof errData.detail === "string") {
            friendlyMessage = `${errData.detail} Kredit Anda tidak terpotong.`;
          } else if (errData.detail && typeof errData.detail.message === "string") {
            friendlyMessage = errData.detail.message;
          }
        } catch {
          // Gunakan pesan default yang menenangkan
        }
        setErrorTitle(friendlyTitle);
        setErrorMsg(friendlyMessage);
        return;
      }

      const blob = await response.blob();
      const downloadUrl = URL.createObjectURL(blob);

      const disposition = response.headers.get("Content-Disposition") || "";
      const filenameMatch = disposition.match(/filename="([^"]+)"/i);
      const outputFilename =
        filenameMatch?.[1] ||
        `${selectedFile.name.replace(/\.docx$/i, "")}_rapi_${selectedCampus}.docx`;

      const campusLabel =
        response.headers.get("X-Campus-Name") ||
        activeProfile?.campusName ||
        "Atur Margin Sendiri";
      const debited = Number(response.headers.get("X-Credits-Debited") || autoFormatCost);
      const remainingHeader = response.headers.get("X-Credits-Remaining");
      const remaining = remainingHeader !== null ? Number(remainingHeader) : null;

      if (success?.downloadUrl) {
        URL.revokeObjectURL(success.downloadUrl);
      }

      setSuccess({
        downloadUrl,
        filename: outputFilename,
        campusName: campusLabel,
        creditsDebited: debited,
        creditsRemaining: remaining,
      });

      if (remaining !== null) {
        setWallet((prev) =>
          prev
            ? {
                ...prev,
                balance: remaining,
                dailyUsed: prev.dailyUsed + debited,
              }
            : {
                balance: remaining,
                dailyUsed: debited,
                dailyCap: 10,
                autoFormatCost: debited,
              }
        );
      }
    } catch {
      setErrorTitle("Layanan sedang belum tersambung");
      setErrorMsg(
        "Koneksi ke layanan perapian naskah sedang melambat. Tenang, kredit Anda tidak terpotong. Pastikan aplikasi lokal sedang berjalan lalu coba lagi."
      );
    } finally {
      setIsProcessing(false);
      setLoadingStage("");
    }
  }

  const step1Done = Boolean(selectedFile);
  const step2Done = Boolean(selectedCampus);
  const step3Done = Boolean(success);

  return (
    <>
      <header className="topbar">
        <div className="container topbar-inner">
          <Link href="/" className="brand-mark">
            {brandConfig.brand.name}
          </Link>
          <nav className="nav-links" aria-label="Navigasi aplikasi">
            <Link href="/studio">Skripsi Studio</Link>
            <Link href="/format" className="nav-active">
              Auto-Format (.docx)
            </Link>
            <Link href="/jurnal">Cari Jurnal Asli</Link>
            <Link href="/#harga">Paket Harga</Link>
          </nav>
          <div className="nav-actions">
            <span className="credit-pill">Sisa Kredit: {wallet ? wallet.balance : 20}</span>
            <Link href="/jurnal" className="btn btn-secondary">
              Cari Jurnal
            </Link>
          </div>
        </div>
      </header>

      <main className="container">
        <section className="section" style={{ paddingBottom: 0 }}>
          <span className="ethics-pill">
            Biaya proses: {autoFormatCost} kredit &bull; 100% Karya Sendiri
          </span>
          <h1 className="section-title" style={{ marginTop: 12 }}>
            Rapikan Format Skripsi (.docx)
          </h1>
          <p className="section-sub" style={{ marginBottom: 0 }}>
            Unggah naskah Word Anda, pilih pedoman kampus, lalu unduh file yang sudah rapi margin,
            spasi, nomor halaman Romawi-Arab, dan struktur Daftar Isinya.
          </p>

          {/* Indikator 3 Langkah Ringkas */}
          <div className="stepper" aria-label="Tahapan merapikan naskah">
            <span className={`stepper-item ${step1Done ? "stepper-item-active" : ""}`}>
              1. Unggah Word (.docx)
            </span>
            <span className={`stepper-item ${step2Done ? "stepper-item-active" : ""}`}>
              2. Pilih Pedoman Kampus
            </span>
            <span className={`stepper-item ${step3Done ? "stepper-item-active" : ""}`}>
              3. Unduh Hasil Rapi
            </span>
          </div>
        </section>

        <div className="tool-layout">
          <form className="card" onSubmit={handleSubmit}>
            {/* Langkah 1: Area Unggah */}
            <div className="field-group">
              <label htmlFor="docx-upload">1. Unggah Naskah Word</label>
              <div
                className={`dropzone ${isDragging ? "dropzone-active" : ""}`}
                onClick={() => fileInputRef.current?.click()}
                onDragOver={(e) => {
                  e.preventDefault();
                  setIsDragging(true);
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={(e) => {
                  e.preventDefault();
                  setIsDragging(false);
                  validateAndPickFile(e.dataTransfer.files?.[0] ?? null);
                }}
              >
                <input
                  ref={fileInputRef}
                  id="docx-upload"
                  type="file"
                  accept=".docx"
                  style={{ display: "none" }}
                  onChange={(e) => validateAndPickFile(e.target.files?.[0] ?? null)}
                />
                <div className="dropzone-title">
                  {selectedFile
                    ? `File dipilih: ${selectedFile.name}`
                    : "Tarik file Word (.docx) ke kotak ini, atau klik untuk memilih file dari HP/laptop Anda"}
                </div>
                <div className="dropzone-sub">
                  {selectedFile
                    ? `Ukuran: ${(selectedFile.size / 1024).toFixed(1)} KB • Klik kotak ini untuk Ganti File`
                    : "Khusus file .docx • Maksimal 10 MB • Naskah Anda bersifat privat"}
                </div>
              </div>
            </div>

            {/* Langkah 2: Pilih Pedoman Kampus */}
            <div className="field-group">
              <label htmlFor="campus-search">2. Pilih Pedoman Kampus Anda</label>
              <input
                id="campus-search"
                type="text"
                className="input"
                placeholder="Cari nama kampus, misal: UI, UGM, atau UT..."
                value={campusSearch}
                onChange={(e) => setCampusSearch(e.target.value)}
              />
              <select
                id="campus-select"
                className="select"
                value={selectedCampus}
                onChange={(e) => setSelectedCampus(e.target.value)}
              >
                {filteredCampuses.map((campus) => (
                  <option key={campus.code} value={campus.code}>
                    {campus.campusName} — Margin {campus.marginsCm.left}-{campus.marginsCm.top}-
                    {campus.marginsCm.right}-{campus.marginsCm.bottom} cm, Spasi{" "}
                    {campus.lineSpacing}
                  </option>
                ))}
                <option value="custom">
                  Kampus saya belum ada / Atur Margin Sendiri
                </option>
              </select>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ alignSelf: "flex-start" }}
                onClick={() => setSelectedCampus("custom")}
              >
                Atur Margin Sendiri (Sesuai Buku Pedoman Prodi)
              </button>
            </div>

            {/* Formulir Atur Margin Sendiri dengan Tooltip Ramah Mahasiswa */}
            {selectedCampus === "custom" && (
              <div
                className="card"
                style={{ background: "#f8fafc", padding: 16, borderStyle: "dashed" }}
              >
                <div className="journal-header">
                  <div>
                    <h3>Atur Format Sesuai Buku Pedoman Kampus Anda</h3>
                    <p style={{ fontSize: "0.86rem" }}>
                      Isi ukuran yang tertera di buku pedoman skripsi atau tesis Anda. Jika ragu,
                      klik tombol standar umum di samping.
                    </p>
                  </div>
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={applyCommonStandard}
                  >
                    Pakai Standar Umum (4-4-3-3 cm)
                  </button>
                </div>

                <div className="margin-grid">
                  <div className="field-group">
                    <div className="label-row">
                      <label htmlFor="m-top">Batas Atas (cm)</label>
                      <button
                        type="button"
                        className="tooltip-btn"
                        title={TOOLTIPS.top}
                        aria-label="Penjelasan Batas Atas"
                        onClick={() => toggleTooltip("top")}
                      >
                        ?
                      </button>
                    </div>
                    <input
                      id="m-top"
                      type="number"
                      step="0.5"
                      min={constraints.marginMinCm}
                      max={constraints.marginMaxCm}
                      className="input"
                      value={marginTop}
                      onChange={(e) => setMarginTop(e.target.value)}
                    />
                    {activeTooltip === "top" && (
                      <div className="tooltip-text">{TOOLTIPS.top}</div>
                    )}
                  </div>

                  <div className="field-group">
                    <div className="label-row">
                      <label htmlFor="m-left">Batas Kiri / Sisi Jilid (cm)</label>
                      <button
                        type="button"
                        className="tooltip-btn"
                        title={TOOLTIPS.left}
                        aria-label="Penjelasan Batas Kiri"
                        onClick={() => toggleTooltip("left")}
                      >
                        ?
                      </button>
                    </div>
                    <input
                      id="m-left"
                      type="number"
                      step="0.5"
                      min={constraints.marginMinCm}
                      max={constraints.marginMaxCm}
                      className="input"
                      value={marginLeft}
                      onChange={(e) => setMarginLeft(e.target.value)}
                    />
                    {activeTooltip === "left" && (
                      <div className="tooltip-text">{TOOLTIPS.left}</div>
                    )}
                  </div>

                  <div className="field-group">
                    <div className="label-row">
                      <label htmlFor="m-bottom">Batas Bawah (cm)</label>
                      <button
                        type="button"
                        className="tooltip-btn"
                        title={TOOLTIPS.bottom}
                        aria-label="Penjelasan Batas Bawah"
                        onClick={() => toggleTooltip("bottom")}
                      >
                        ?
                      </button>
                    </div>
                    <input
                      id="m-bottom"
                      type="number"
                      step="0.5"
                      min={constraints.marginMinCm}
                      max={constraints.marginMaxCm}
                      className="input"
                      value={marginBottom}
                      onChange={(e) => setMarginBottom(e.target.value)}
                    />
                    {activeTooltip === "bottom" && (
                      <div className="tooltip-text">{TOOLTIPS.bottom}</div>
                    )}
                  </div>

                  <div className="field-group">
                    <div className="label-row">
                      <label htmlFor="m-right">Batas Kanan (cm)</label>
                      <button
                        type="button"
                        className="tooltip-btn"
                        title={TOOLTIPS.right}
                        aria-label="Penjelasan Batas Kanan"
                        onClick={() => toggleTooltip("right")}
                      >
                        ?
                      </button>
                    </div>
                    <input
                      id="m-right"
                      type="number"
                      step="0.5"
                      min={constraints.marginMinCm}
                      max={constraints.marginMaxCm}
                      className="input"
                      value={marginRight}
                      onChange={(e) => setMarginRight(e.target.value)}
                    />
                    {activeTooltip === "right" && (
                      <div className="tooltip-text">{TOOLTIPS.right}</div>
                    )}
                  </div>
                </div>

                <div className="margin-grid">
                  <div className="field-group">
                    <div className="label-row">
                      <label htmlFor="font-name">Jenis Huruf Utama</label>
                      <button
                        type="button"
                        className="tooltip-btn"
                        title={TOOLTIPS.font}
                        aria-label="Penjelasan Jenis Huruf"
                        onClick={() => toggleTooltip("font")}
                      >
                        ?
                      </button>
                    </div>
                    <select
                      id="font-name"
                      className="select"
                      value={fontName}
                      onChange={(e) => setFontName(e.target.value)}
                    >
                      {constraints.allowedFonts.map((f) => (
                        <option key={f} value={f}>
                          {f}
                        </option>
                      ))}
                    </select>
                    {activeTooltip === "font" && (
                      <div className="tooltip-text">{TOOLTIPS.font}</div>
                    )}
                  </div>

                  <div className="field-group">
                    <div className="label-row">
                      <label htmlFor="font-size">Ukuran Huruf Isi (pt)</label>
                      <button
                        type="button"
                        className="tooltip-btn"
                        title={TOOLTIPS.size}
                        aria-label="Penjelasan Ukuran Huruf"
                        onClick={() => toggleTooltip("size")}
                      >
                        ?
                      </button>
                    </div>
                    <input
                      id="font-size"
                      type="number"
                      min={constraints.fontSizeMinPt}
                      max={constraints.fontSizeMaxPt}
                      className="input"
                      value={fontSizePt}
                      onChange={(e) => setFontSizePt(e.target.value)}
                    />
                    {activeTooltip === "size" && (
                      <div className="tooltip-text">{TOOLTIPS.size}</div>
                    )}
                  </div>
                </div>

                <div className="margin-grid">
                  <div className="field-group">
                    <div className="label-row">
                      <label htmlFor="line-spacing">Jarak Antarbaris (Spasi)</label>
                      <button
                        type="button"
                        className="tooltip-btn"
                        title={TOOLTIPS.spacing}
                        aria-label="Penjelasan Jarak Spasi"
                        onClick={() => toggleTooltip("spacing")}
                      >
                        ?
                      </button>
                    </div>
                    <select
                      id="line-spacing"
                      className="select"
                      value={lineSpacing}
                      onChange={(e) => setLineSpacing(e.target.value)}
                    >
                      <option value="1.15">1,15 spasi</option>
                      <option value="1.5">1,5 spasi (Standar Umum Skripsi)</option>
                      <option value="2">2 spasi (Ganda)</option>
                    </select>
                    {activeTooltip === "spacing" && (
                      <div className="tooltip-text">{TOOLTIPS.spacing}</div>
                    )}
                  </div>

                  <div className="field-group">
                    <div className="label-row">
                      <label htmlFor="page-pos">Letak Nomor Halaman</label>
                      <button
                        type="button"
                        className="tooltip-btn"
                        title={TOOLTIPS.pagePos}
                        aria-label="Penjelasan Letak Nomor Halaman"
                        onClick={() => toggleTooltip("pagePos")}
                      >
                        ?
                      </button>
                    </div>
                    <select
                      id="page-pos"
                      className="select"
                      value={pageNumberPosition}
                      onChange={(e) => setPageNumberPosition(e.target.value)}
                    >
                      <option value="top_right">
                        Kanan Atas (Halaman Awal Bab di Bawah Tengah)
                      </option>
                      <option value="bottom_center">Bawah Tengah</option>
                    </select>
                    {activeTooltip === "pagePos" && (
                      <div className="tooltip-text">{TOOLTIPS.pagePos}</div>
                    )}
                  </div>
                </div>

                <div className="field-group">
                  <div className="label-row">
                    <label>Aturan Nomor Halaman</label>
                    <button
                      type="button"
                      className="tooltip-btn"
                      title={TOOLTIPS.pageRule}
                      aria-label="Penjelasan Aturan Nomor Halaman"
                      onClick={() => toggleTooltip("pageRule")}
                    >
                      ?
                    </button>
                  </div>
                  <div className="meta">
                    Otomatis: Standar Skripsi (Romawi i, ii, iii di bagian awal &bull; Angka biasa
                    1, 2, 3 mulai BAB I)
                  </div>
                  {activeTooltip === "pageRule" && (
                    <div className="tooltip-text">{TOOLTIPS.pageRule}</div>
                  )}
                </div>

                <p className="meta">
                  Ukuran kertas otomatis memakai standar <strong>A4</strong>. Seluruh pengaturan di
                  atas tidak mengubah isi tulisan Anda, hanya merapikan tata letaknya.
                </p>
              </div>
            )}

            {/* Info Perkiraan Kredit */}
            <div className="alert alert-info">
              <strong>Perkiraan biaya: {autoFormatCost} kredit</strong> per file yang dirapikan.
              Kredit hanya terpotong jika file valid dan berhasil diproses.
            </div>

            {isProcessing && <div className="alert alert-warn">{loadingStage}</div>}

            {errorMsg && (
              <div className="alert alert-error">
                {errorTitle && (
                  <p style={{ fontWeight: 700, marginBottom: 4 }}>{errorTitle}</p>
                )}
                <p>{errorMsg}</p>
              </div>
            )}

            {/* Langkah 3: Hasil Sukses + Kartu Panduan Pasca-Unduh */}
            {success && (
              <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
                <div className="alert alert-success">
                  <p style={{ marginBottom: 10 }}>
                    <strong>Selesai!</strong> Naskah Word Anda sudah rapi sesuai pedoman{" "}
                    <strong>{success.campusName}</strong> (Terpakai: {success.creditsDebited} kredit
                    {success.creditsRemaining !== null
                      ? ` • Sisa kredit: ${success.creditsRemaining}`
                      : ""}
                    ). Unduh file Word di bawah ini, lalu perbarui Daftar Isi dengan 1 klik.
                  </p>
                  <a
                    href={success.downloadUrl}
                    download={success.filename}
                    className="btn btn-primary"
                  >
                    Unduh File Word Rapi (.docx)
                  </a>
                </div>

                {/* Kartu Panduan Pasca-Unduh (MS Word & Google Docs + Cek Cepat) */}
                <div className="post-guide-card">
                  <div>
                    <span className="badge">Tips Penting Setelah Unduh</span>
                    <h3 style={{ marginTop: 8 }}>Cara Perbarui Daftar Isi 1 Klik</h3>
                    <p style={{ fontSize: "0.9rem", marginTop: 4 }}>
                      Agar nomor halaman di <strong>Daftar Isi</strong> langsung cocok dengan isi
                      naskah Anda, ikuti 3 langkah singkat ini saat membuka file hasil unduhan:
                    </p>
                  </div>

                  <div className="tab-bar" role="tablist" aria-label="Pilih aplikasi pembuka Word">
                    <button
                      type="button"
                      role="tab"
                      aria-selected={guideTab === "word"}
                      className={`tab-btn ${guideTab === "word" ? "tab-btn-active" : ""}`}
                      onClick={() => setGuideTab("word")}
                    >
                      Microsoft Word (Windows &amp; Mac)
                    </button>
                    <button
                      type="button"
                      role="tab"
                      aria-selected={guideTab === "gdocs"}
                      className={`tab-btn ${guideTab === "gdocs" ? "tab-btn-active" : ""}`}
                      onClick={() => setGuideTab("gdocs")}
                    >
                      Google Docs (HP &amp; Browser Laptop)
                    </button>
                  </div>

                  {guideTab === "word" ? (
                    <ol className="guide-steps">
                      <li>
                        <strong>Buka file .docx hasil unduhan.</strong> Jika muncul kotak
                        konfirmasi{" "}
                        <em>&ldquo;Dokumen ini berisi bagian yang dapat diperbarui...&rdquo;</em>,
                        langsung klik <strong>Ya (Yes)</strong> agar Daftar Isi terisi otomatis.
                      </li>
                      <li>
                        <strong>Klik di area Daftar Isi</strong> pada dokumen Anda, lalu klik
                        tombol <strong>Perbarui Tabel (Update Table)</strong> di pojok kiri atas
                        kotak Daftar Isi (bisa juga klik kanan lalu pilih{" "}
                        <strong>Update Field</strong>).
                      </li>
                      <li>
                        <strong>
                          Pilih &ldquo;Perbarui seluruh tabel (Update entire table)&rdquo; lalu
                          klik OK.
                        </strong>{" "}
                        Selesai! Semua judul bab dan nomor halaman langsung rapi otomatis.
                      </li>
                    </ol>
                  ) : (
                    <ol className="guide-steps">
                      <li>
                        <strong>Unggah file .docx ke Google Drive</strong>, lalu buka menggunakan{" "}
                        <strong>Google Docs</strong>.
                      </li>
                      <li>
                        <strong>Arahkan ke bagian Daftar Isi</strong> dan klik sekali di area
                        daftar tersebut hingga muncul ikon{" "}
                        <strong>panah melingkar (Perbarui daftar isi)</strong> di sisi kirinya.
                      </li>
                      <li>
                        <strong>Klik ikon panah melingkar tersebut.</strong> Jika di HP ikon tidak
                        muncul, gunakan mode situs desktop di browser atau buka di laptop agar
                        pembaruan Daftar Isi berjalan maksimal.
                      </li>
                    </ol>
                  )}

                  <div className="quick-check-box">
                    <strong>Cek sebentar (1 menit) sebelum dikumpulkan ke dosen:</strong>
                    <ul>
                      <li>
                        Pastikan setiap judul bab utama diawali kata <strong>BAB I</strong>,{" "}
                        <strong>BAB II</strong>, dan seterusnya agar terbaca rapi di Daftar Isi.
                      </li>
                      <li>
                        Periksa tabel atau gambar yang berukuran sangat lebar supaya tidak keluar
                        dari batas tepi kertas.
                      </li>
                    </ul>
                  </div>
                </div>
              </div>
            )}

            <button
              type="submit"
              className="btn btn-primary btn-lg btn-full"
              disabled={isProcessing}
            >
              {isProcessing
                ? "Sedang Merapikan Naskah..."
                : `Rapikan Format Naskah (${autoFormatCost} Kredit)`}
            </button>
          </form>

          {/* Kolom Kanan: Ringkasan Pengaturan Pilihan */}
          <aside className="card">
            <span className="badge">Ringkasan Pengaturan Pilihan Anda</span>
            <h3>{activeProfile ? activeProfile.campusName : "Atur Margin Sendiri"}</h3>
            <p>
              {activeProfile
                ? activeProfile.guidelineNote
                : "Anda sedang memakai pengaturan margin, huruf, dan spasi sesuai buku panduan prodi Anda sendiri."}
            </p>

            <ul className="spec-list">
              <li className="spec-row">
                <span className="spec-label">Ukuran Kertas</span>
                <span className="spec-val">A4 (21 x 29,7 cm)</span>
              </li>
              <li className="spec-row">
                <span className="spec-label">Margin (Kiri-Atas-Kanan-Bawah)</span>
                <span className="spec-val">
                  {activeProfile
                    ? `${activeProfile.marginsCm.left} - ${activeProfile.marginsCm.top} - ${activeProfile.marginsCm.right} - ${activeProfile.marginsCm.bottom} cm`
                    : `${marginLeft} - ${marginTop} - ${marginRight} - ${marginBottom} cm`}
                </span>
              </li>
              <li className="spec-row">
                <span className="spec-label">Huruf &amp; Ukuran</span>
                <span className="spec-val">
                  {activeProfile
                    ? `${activeProfile.fontName} ${activeProfile.fontSizePt} pt`
                    : `${fontName} ${fontSizePt} pt`}
                </span>
              </li>
              <li className="spec-row">
                <span className="spec-label">Spasi Baris</span>
                <span className="spec-val">
                  {activeProfile ? `${activeProfile.lineSpacing} spasi` : `${lineSpacing} spasi`}
                </span>
              </li>
              <li className="spec-row">
                <span className="spec-label">Halaman Bagian Awal</span>
                <span className="spec-val">Romawi kecil (i, ii, iii)</span>
              </li>
              <li className="spec-row">
                <span className="spec-label">Halaman Mulai BAB I</span>
                <span className="spec-val">Angka biasa (1, 2, 3)</span>
              </li>
              <li className="spec-row">
                <span className="spec-label">Daftar Isi Otomatis</span>
                <span className="spec-val">Siap diperbarui 1 klik</span>
              </li>
            </ul>

            <p className="meta" style={{ marginTop: 6 }}>
              Pengingat baik: Selalu periksa kembali hasil akhir di Microsoft Word dan sesuaikan
              dengan catatan terbaru dari dosen pembimbing atau fakultas Anda.
            </p>
          </aside>
        </div>
      </main>
    </>
  );
}
