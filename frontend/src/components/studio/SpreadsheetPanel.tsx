"use client";

import { ChangeEvent, DragEvent, useRef, useState } from "react";
import Link from "next/link";
import { getCreditRule } from "@/config/brand.config";
import {
  extractFriendlyError,
  SpreadsheetAnalysisResult,
} from "@/components/studio/types";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8010";

const MAX_FILE_BYTES = 5 * 1024 * 1024;

type SampleKey = "umkm_qris" | "burnout_mahasiswa";

interface LocalPreview {
  headers: string[];
  rows: string[][];
  totalRows: number;
}

interface SpreadsheetPanelProps {
  projectId: string;
  balance: number;
  onBalanceChange: (nextBalance: number) => void;
  onInsertToBab4: (tableHtml: string, narrativeHtml: string, plainFallback: string) => Promise<void>;
  onToast: (kind: "success" | "error", text: string) => void;
  onBackToEditor: () => void;
}

const KAMUS_STATISTIK = [
  {
    term: "Rata-rata (Mean)",
    meaning:
      "Nilai tengah keseluruhan jawaban responden yang menggambarkan kecenderungan umum dari data Anda.",
    example:
      "Jika rata-rata skor kepuasan 4,2 dari skala 1-5, artinya secara umum responden menilai cukup tinggi/puas.",
  },
  {
    term: "Simpangan Baku (SD)",
    meaning:
      "Ukuran seberapa beragam atau menyebar jawaban responden dari nilai rata-ratanya.",
    example:
      "Makin kecil angkanya berarti jawaban makin seragam; makin besar berarti jawaban makin bervariasi.",
  },
  {
    term: "Nilai Minimum & Maksimum",
    meaning:
      "Nilai paling rendah dan paling tinggi yang tercatat di dalam data responden Anda.",
    example:
      "Minimum 2 dan Maksimum 5 berarti tidak ada responden yang memberi skor 1, dan skor tertinggi adalah 5.",
  },
  {
    term: "Distribusi Frekuensi",
    meaning:
      "Ringkasan berapa banyak (dan berapa persen) responden yang memilih tiap kategori atau skor jawaban.",
    example:
      "Misalnya 18 orang (60%) memilih skor 4 atau 5, memudahkan Anda menjelaskan jawaban mayoritas di Bab IV.",
  },
  {
    term: "Arah Hubungan / Korelasi (r)",
    meaning:
      "Angka antara -1 sampai +1 yang menunjukkan apakah dua variabel cenderung bergerak searah, berlawanan arah, atau tidak berkaitan erat.",
    example:
      "Tanda + berarti searah (satu naik, yang lain ikut naik); tanda - berarti berlawanan (satu naik, yang lain cenderung turun).",
  },
];

const PANDUAN_KEKUATAN_KORELASI = [
  { range: "0,00 sampai 0,19", label: "Sangat Lemah", note: "Hampir tidak menunjukkan pola hubungan yang jelas." },
  { range: "0,20 sampai 0,39", label: "Lemah", note: "Ada kecenderungan tipis, masih banyak faktor lain." },
  { range: "0,40 sampai 0,59", label: "Sedang", note: "Hubungan mulai terlihat jelas dan layak dibahas di Bab IV." },
  { range: "0,60 sampai 0,79", label: "Kuat", note: "Hubungan antarvariabel erat dan konsisten pada mayoritas responden." },
  { range: "0,80 sampai 1,00", label: "Sangat Kuat", note: "Perubahan satu variabel sangat erat diikuti pasangannya." },
];

const SAMPLE_CARDS: Record<SampleKey, { title: string; badge: string; desc: string }> = {
  umkm_qris: {
    title: "Coba Data Simulasi UMKM QRIS",
    badge: "[CONTOH UJI SIMULASI]",
    desc: "30 responden simulasi: omzet, usia usaha, promosi medsos, kemudahan QRIS, dan minat beli.",
  },
  burnout_mahasiswa: {
    title: "Coba Data Simulasi Burnout Mahasiswa",
    badge: "[CONTOH UJI SIMULASI]",
    desc: "30 responden simulasi: semester, dukungan sosial, kelelahan akademik, dan kecemasan skripsi.",
  },
};

function parseCsvQuickPreview(text: string): LocalPreview | null {
  const lines = text
    .replace(/^\uFEFF/, "")
    .split(/\r?\n/)
    .map((line) => line.trim())
    .filter(Boolean);
  if (lines.length < 2) return null;
  const firstLine = lines[0];
  const delimiter =
    (firstLine.match(/;/g)?.length ?? 0) > (firstLine.match(/,/g)?.length ?? 0) ? ";" : ",";
  const headers = firstLine.split(delimiter).map((cell) => cell.trim());
  const dataLines = lines.slice(1);
  const rows = dataLines.slice(0, 5).map((line) =>
    line.split(delimiter).map((cell) => cell.trim())
  );
  return { headers, rows, totalRows: dataLines.length };
}

function formatNum(val: number, digits = 2): string {
  return Number.isFinite(val) ? val.toFixed(digits) : "-";
}

function stripTagsToPlain(input: string): string {
  return input
    .replace(/<\/(p|h1|h2|h3|tr|li)>/gi, "\n")
    .replace(/<\/(td|th)>/gi, "\t")
    .replace(/<[^>]+>/g, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

export default function SpreadsheetPanel({
  projectId,
  balance,
  onBalanceChange,
  onInsertToBab4,
  onToast,
  onBackToEditor,
}: SpreadsheetPanelProps) {
  const costCredits = getCreditRule("spreadsheet_analysis")?.costCredits ?? 8;

  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [selectedSample, setSelectedSample] = useState<SampleKey | null>(null);
  const [localPreview, setLocalPreview] = useState<LocalPreview | null>(null);
  const [focusNote, setFocusNote] = useState<string>("");
  const [isDragging, setIsDragging] = useState<boolean>(false);

  const [isAnalyzing, setIsAnalyzing] = useState<boolean>(false);
  const [isInserting, setIsInserting] = useState<boolean>(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [isCreditShort, setIsCreditShort] = useState<boolean>(false);

  const [result, setResult] = useState<SpreadsheetAnalysisResult | null>(null);
  const [showKamus, setShowKamus] = useState<boolean>(true);
  const [copiedKey, setCopiedKey] = useState<"table" | "narrative" | null>(null);

  const fileInputRef = useRef<HTMLInputElement | null>(null);

  function validateAndStageFile(file: File) {
    setErrorMsg(null);
    setIsCreditShort(false);
    setResult(null);

    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".xlsx") && !lower.endsWith(".csv")) {
      setSelectedFile(null);
      setLocalPreview(null);
      setErrorMsg(
        "Format file data belum sesuai. Fitur Tab Data khusus membaca file spreadsheet berakhiran .xlsx (Microsoft Excel) atau .csv (bisa diekspor dari Google Sheets). Kredit Anda tidak terpotong."
      );
      return;
    }

    if (file.size > MAX_FILE_BYTES) {
      setSelectedFile(null);
      setLocalPreview(null);
      setErrorMsg(
        "Ukuran file melebihi batas 5 MB. Coba salin hanya tabel data bersih ke file Excel/CSV baru, lalu unggah kembali. Kredit Anda tidak terpotong."
      );
      return;
    }

    setSelectedSample(null);
    setSelectedFile(file);

    if (lower.endsWith(".csv")) {
      const reader = new FileReader();
      reader.onload = () => {
        const text = typeof reader.result === "string" ? reader.result : "";
        setLocalPreview(parseCsvQuickPreview(text));
      };
      reader.readAsText(file);
    } else {
      setLocalPreview(null);
    }
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file) {
      validateAndStageFile(file);
    }
  }

  function handleDrop(event: DragEvent<HTMLDivElement>) {
    event.preventDefault();
    setIsDragging(false);
    const file = event.dataTransfer.files?.[0];
    if (file) {
      validateAndStageFile(file);
    }
  }

  function handleSelectSample(key: SampleKey) {
    setErrorMsg(null);
    setIsCreditShort(false);
    setResult(null);
    setSelectedFile(null);
    setLocalPreview(null);
    setSelectedSample(key);
  }

  function handleResetFile() {
    setSelectedFile(null);
    setSelectedSample(null);
    setLocalPreview(null);
    setResult(null);
    setErrorMsg(null);
    setIsCreditShort(false);
  }

  async function handleAnalyze() {
    if (!selectedFile && !selectedSample) {
      setErrorMsg(
        "Pilih file Excel (.xlsx) / CSV terlebih dahulu, atau klik salah satu tombol Data Simulasi untuk mencoba. Kredit Anda tidak terpotong."
      );
      return;
    }

    setErrorMsg(null);
    setIsCreditShort(false);
    setIsAnalyzing(true);

    try {
      const formData = new FormData();
      if (selectedFile) {
        formData.append("file", selectedFile);
      } else if (selectedSample) {
        formData.append("sample_name", selectedSample);
      }
      if (focusNote.trim()) {
        formData.append("focus_note", focusNote.trim());
      }

      const res = await fetch(
        `${API_BASE_URL}/api/projects/${projectId}/spreadsheet/analyze`,
        {
          method: "POST",
          body: formData,
        }
      );

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        if (res.status === 402) {
          setIsCreditShort(true);
        }
        setErrorMsg(
          extractFriendlyError(
            data,
            "Data spreadsheet belum berhasil diproses. Tenang, kredit Anda tidak terpotong."
          )
        );
        return;
      }

      const parsed = data as SpreadsheetAnalysisResult;
      setResult(parsed);
      onBalanceChange(parsed.credits_remaining);
      onToast(
        "success",
        `Selesai! Seluruh angka dihitung langsung dari data Anda (${parsed.credits_debited} kredit terpakai, sisa ${parsed.credits_remaining} kredit).`
      );
    } catch {
      setErrorMsg(
        "Layanan lokal sedang tidak dapat dijangkau. Pastikan layanan pendamping menyala lalu coba kembali. Kredit Anda tidak terpotong."
      );
    } finally {
      setIsAnalyzing(false);
    }
  }

  async function handleInsertIntoBab4() {
    if (!result) return;
    setIsInserting(true);
    try {
      const plainCombined = `${stripTagsToPlain(result.table_html)}\n\n${result.narrative_text}`;
      await onInsertToBab4(result.table_html, result.narrative_html, plainCombined);
    } finally {
      setIsInserting(false);
    }
  }

  function handleCopyOnly(kind: "table" | "narrative") {
    if (!result) return;
    const text = kind === "table" ? stripTagsToPlain(result.table_html) : result.narrative_text;
    navigator.clipboard?.writeText(text);
    setCopiedKey(kind);
    setTimeout(() => setCopiedKey(null), 2000);
    onToast(
      "success",
      kind === "table" ? "Tabel statistik tersalin ke papan klip." : "Saran narasi Bab IV tersalin ke papan klip."
    );
  }

  const activeSourceLabel = selectedFile
    ? selectedFile.name
    : selectedSample
    ? SAMPLE_CARDS[selectedSample].title
    : null;

  return (
    <div className="ws-card sheet-panel">
      {/* Header Tab Data Bab IV */}
      <div className="sheet-header">
        <div>
          <span className="badge-soft">
            Biaya analisis: {costCredits} kredit &bull; Maksimal file: 5 MB &bull; Sisa kredit:{" "}
            {balance}
          </span>
          <h2 style={{ fontSize: "1.28rem", marginTop: 8 }}>
            Data Spreadsheet &amp; Pembahasan Bab IV
          </h2>
          <p style={{ color: "var(--muted)", fontSize: "0.91rem", marginTop: 4 }}>
            Unggah file Excel (<code>.xlsx</code>) atau <code>.csv</code> hasil kuesioner/observasi
            Anda. Angka dihitung langsung dari data secara akurat, lalu sistem membantu menyusun
            draf tabel dan narasi pembahasan untuk Bab IV.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-secondary"
          style={{ padding: "7px 12px", fontSize: "0.84rem" }}
          onClick={onBackToEditor}
        >
          &larr; Kembali ke Editor
        </button>
      </div>

      {/* LANGKAH 1: AREA UNGGAH EXCEL / CSV + 2 TOMBOL DATA SIMULASI */}
      <div className="sheet-step-box">
        <div className="sheet-step-title">Langkah 1: Pilih File Data Excel / CSV Anda</div>

        <div
          className={`dropzone ${isDragging ? "dropzone-active" : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setIsDragging(true);
          }}
          onDragLeave={() => setIsDragging(false)}
          onDrop={handleDrop}
          onClick={() => fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              fileInputRef.current?.click();
            }
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept=".xlsx,.csv"
            style={{ display: "none" }}
            onChange={handleFileChange}
          />
          <div className="dropzone-title">
            Tarik file Excel (.xlsx) atau CSV ke sini, atau klik untuk memilih file dari HP/laptop Anda
          </div>
          <div className="dropzone-sub">
            Gunakan baris pertama sebagai nama kolom (misal: usia, skor_layanan, skor_kepuasan) &bull;
            Maksimal 5 MB &bull; Data Anda bersifat privat
          </div>
          <div style={{ marginTop: 12 }}>
            <span className="btn btn-secondary" style={{ padding: "7px 14px", fontSize: "0.85rem" }}>
              Pilih File Excel / CSV
            </span>
          </div>
        </div>

        {/* 2 Tombol Cepat Data Simulasi */}
        <div className="sheet-sample-block">
          <div className="sheet-sample-label">
            Belum punya data? Coba pakai <strong>[CONTOH UJI SIMULASI]</strong>:
          </div>
          <div className="sheet-sample-grid">
            {(["umkm_qris", "burnout_mahasiswa"] as SampleKey[]).map((key) => {
              const item = SAMPLE_CARDS[key];
              const isSelected = selectedSample === key;
              return (
                <button
                  key={key}
                  type="button"
                  className={`sheet-sample-btn ${isSelected ? "sheet-sample-btn-active" : ""}`}
                  onClick={() => handleSelectSample(key)}
                >
                  <span className="sheet-sim-tag">{item.badge}</span>
                  <strong>{item.title}</strong>
                  <span className="sheet-sample-desc">{item.desc}</span>
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {/* Mode Latihan Warning bila pakai data simulasi */}
      {selectedSample && (
        <div className="alert alert-warn">
          <strong>Mode Latihan [CONTOH UJI SIMULASI]:</strong> Anda sedang menggunakan data
          simulasi untuk mencoba fitur. Unggah file data Anda sendiri untuk menyusun Bab IV yang asli.
        </div>
      )}

      {/* LANGKAH 2: PRATINJAU FILE & TOMBOL HITUNG STATISTIK */}
      {activeSourceLabel && (
        <div className="sheet-step-box">
          <div className="sheet-step-head">
            <div>
              <div className="sheet-step-title">Langkah 2: Periksa Data &amp; Hitung Statistik</div>
              <div style={{ fontSize: "0.86rem", color: "var(--muted)" }}>
                Sumber aktif: <strong>{activeSourceLabel}</strong>
                {localPreview ? ` • ${localPreview.totalRows} baris data terbaca` : ""}
              </div>
            </div>
            <button
              type="button"
              className="btn btn-secondary"
              style={{ padding: "6px 12px", fontSize: "0.82rem" }}
              onClick={handleResetFile}
            >
              Ganti File Data
            </button>
          </div>

          {localPreview && (
            <div style={{ marginTop: 10 }}>
              <div style={{ fontSize: "0.82rem", color: "var(--muted)", marginBottom: 6 }}>
                Menampilkan 5 baris pertama untuk memastikan nama kolom dan angka Anda sudah terbaca rapi:
              </div>
              <div className="sheet-table-scroll">
                <table className="sheet-table">
                  <thead>
                    <tr>
                      {localPreview.headers.map((h, i) => (
                        <th key={`${h}-${i}`}>{h}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {localPreview.rows.map((row, rIdx) => (
                      <tr key={rIdx}>
                        {localPreview.headers.map((_, cIdx) => (
                          <td key={cIdx}>{row[cIdx] ?? ""}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          <div className="field-group" style={{ marginTop: 12 }}>
            <label htmlFor="sheet-focus-note">Fokus Pembahasan yang Ingin Disorot (Opsional)</label>
            <input
              id="sheet-focus-note"
              type="text"
              className="input"
              value={focusNote}
              onChange={(e) => setFocusNote(e.target.value)}
              placeholder="Contoh: Jelaskan apakah kemudahan QRIS dan promosi media sosial berhubungan dengan minat beli pelanggan."
            />
          </div>

          <div className="action-row" style={{ marginTop: 14 }}>
            <button
              type="button"
              className="btn btn-primary"
              disabled={isAnalyzing}
              onClick={handleAnalyze}
            >
              {isAnalyzing
                ? "Sedang menghitung statistik & menyusun narasi Bab IV..."
                : `Hitung Statistik & Buat Saran Narasi Bab IV (${costCredits} Kredit)`}
            </button>
          </div>

          {/* Pengingat Etis Wajib Titik 1 */}
          <div className="ethics-banner" style={{ marginTop: 12 }}>
            <strong>100% Dari Data Asli Anda (Bukan Angka Karangan AI):</strong> Seluruh nilai
            rata-rata, simpangan baku, persentase frekuensi, dan korelasi dihitung langsung dari
            tabel Excel/CSV yang Anda unggah. Asisten AI hanya membantu merangkai draf kalimat
            pembahasan dari hasil hitung nyata tersebut.
          </div>
        </div>
      )}

      {/* Pesan Validasi Ramah (0 Kredit Terpotong) */}
      {errorMsg && (
        <div className="alert alert-error">
          <div>{errorMsg}</div>
          {isCreditShort && (
            <div className="action-row" style={{ marginTop: 10 }}>
              <Link href="/#harga" className="btn btn-primary" style={{ padding: "7px 14px", fontSize: "0.84rem" }}>
                Isi Kredit via QRIS
              </Link>
              <Link href="/#harga" className="btn btn-secondary" style={{ padding: "7px 12px", fontSize: "0.84rem" }}>
                Lihat Pilihan Paket
              </Link>
            </div>
          )}
        </div>
      )}

      {/* LANGKAH 3: HASIL STATISTIK + KAMUS MINI + SARAN NARASI + TOMBOL 1-KLIK BAB IV */}
      {result && (
        <div className="sheet-results">
          {/* Banner Etis Titik 2 */}
          <div className="alert alert-success">
            <strong>Selesai!</strong> {result.ethical_notice}{" "}
            <span style={{ fontSize: "0.84rem" }}>
              (Terpakai: {result.credits_debited} kredit &bull; Sisa kredit:{" "}
              {result.credits_remaining} kredit)
            </span>
          </div>

          <div className="alert alert-info">
            <strong>Cek Kembali Sebelum Disisipkan ke Bab IV:</strong> Pastikan nama variabel,
            jumlah responden ({result.total_rows} baris), dan makna temuan sesuai dengan penelitian
            lapangan Anda. Jika dosen pembimbing meminta uji lanjutan khusus (misalnya regresi
            berganda di SPSS), lengkapi juga sesuai arahan pembimbing Anda.
          </div>

          {/* Pratinjau Data Terbaca */}
          <div className="sheet-result-card">
            <div className="sheet-step-head">
              <div>
                <h3 style={{ fontSize: "1.02rem" }}>Pratinjau Data Terbaca</h3>
                <p style={{ fontSize: "0.83rem", color: "var(--muted)" }}>
                  File: <strong>{result.file_name}</strong> &bull; {result.total_rows} baris
                  responden &bull; {result.numeric_columns.length} kolom angka siap dihitung
                  {result.is_sample ? " • [CONTOH UJI SIMULASI]" : ""}
                </p>
              </div>
            </div>
            <div className="sheet-table-scroll" style={{ marginTop: 8 }}>
              <table className="sheet-table">
                <thead>
                  <tr>
                    {result.columns.map((col) => (
                      <th key={col}>{col}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {result.preview_rows.map((row, idx) => (
                    <tr key={idx}>
                      {result.columns.map((col) => (
                        <td key={col}>{row[col] ?? ""}</td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* BLOK 1: RINGKASAN ANGKA STATISTIK + KAMUS MINI BAHASA AWAM */}
          <div className="sheet-result-card">
            <div className="sheet-step-head">
              <h3 style={{ fontSize: "1.04rem" }}>1. Ringkasan Angka Statistik Deskriptif</h3>
              <button
                type="button"
                className="btn btn-secondary"
                style={{ padding: "5px 11px", fontSize: "0.8rem" }}
                onClick={() => setShowKamus((prev) => !prev)}
              >
                ? {showKamus ? "Sembunyikan Kamus Awam" : "Cara Membaca Angka Ini"}
              </button>
            </div>

            <div className="sheet-table-scroll" style={{ marginTop: 10 }}>
              <table className="sheet-table">
                <thead>
                  <tr>
                    <th>Variabel</th>
                    <th>Jumlah (n)</th>
                    <th>Rata-rata</th>
                    <th>Simpangan Baku (SD)</th>
                    <th>Minimum</th>
                    <th>Maksimum</th>
                    <th>Median</th>
                  </tr>
                </thead>
                <tbody>
                  {result.numeric_summary.map((col) => (
                    <tr key={col.column}>
                      <td>
                        <strong>{col.label}</strong>
                      </td>
                      <td>{col.n}</td>
                      <td>{formatNum(col.mean)}</td>
                      <td>{formatNum(col.std_dev)}</td>
                      <td>{formatNum(col.min)}</td>
                      <td>{formatNum(col.max)}</td>
                      <td>{formatNum(col.median)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {showKamus && (
              <div className="kamus-box">
                <div className="kamus-title">Kamus Mini Bahasa Awam (Untuk Mahasiswa Non-Statistika)</div>
                <div className="kamus-grid">
                  {KAMUS_STATISTIK.map((item) => (
                    <div key={item.term} className="kamus-item">
                      <strong>{item.term}</strong>
                      <p>{item.meaning}</p>
                      <span className="kamus-example">{item.example}</span>
                    </div>
                  ))}
                </div>
                <div className="kamus-corr-guide">
                  <strong>Panduan Singkat Kekuatan Korelasi (r):</strong>{" "}
                  {PANDUAN_KEKUATAN_KORELASI.map((g) => (
                    <span key={g.label} className="kamus-corr-pill">
                      <strong>{g.range}</strong> ({g.label}): {g.note}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </div>

          {/* BLOK 2: DISTRIBUSI FREKUENSI & KORELASI ANTARVARIABEL */}
          <div className="sheet-result-card">
            <h3 style={{ fontSize: "1.04rem", marginBottom: 10 }}>
              2. Distribusi Jawaban &amp; Arah Hubungan Antarvariabel
            </h3>

            {result.numeric_summary.some((s) => s.frequency_distribution.length > 0) && (
              <div style={{ marginBottom: 16 }}>
                <div className="sheet-sub-label">Distribusi Frekuensi Skor / Kategori</div>
                <div className="freq-grid">
                  {result.numeric_summary
                    .filter((s) => s.frequency_distribution.length > 0)
                    .map((s) => (
                      <div key={s.column} className="freq-card">
                        <strong>{s.label}</strong>
                        <div className="freq-bars">
                          {s.frequency_distribution.map((f) => (
                            <div key={f.value} className="freq-row">
                              <span>Skor {f.value}</span>
                              <div className="freq-track">
                                <div
                                  className="freq-fill"
                                  style={{ width: `${Math.min(100, Math.max(4, f.percent))}%` }}
                                />
                              </div>
                              <span>
                                {f.count} ({f.percent.toFixed(1)}%)
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    ))}
                </div>
              </div>
            )}

            {result.correlations.length > 0 && (
              <div>
                <div className="sheet-sub-label">Ringkasan Arah Hubungan Antarvariabel (Korelasi r)</div>
                <div className="corr-grid">
                  {result.correlations.map((c) => {
                    const dirCls =
                      c.direction === "Positif"
                        ? "corr-badge-pos"
                        : c.direction === "Negatif"
                        ? "corr-badge-neg"
                        : "corr-badge-neutral";
                    const dirText =
                      c.direction === "Positif"
                        ? "Searah / Positif"
                        : c.direction === "Negatif"
                        ? "Berlawanan / Negatif"
                        : "Netral";
                    return (
                      <div key={`${c.var_x}-${c.var_y}`} className="corr-card">
                        <div className="corr-card-head">
                          <strong>
                            {c.var_x_label} &harr; {c.var_y_label}
                          </strong>
                          <span className={`corr-badge ${dirCls}`}>
                            r = {formatNum(c.r, 3)} &bull; {dirText} ({c.strength})
                          </span>
                        </div>
                        <p style={{ fontSize: "0.84rem", color: "var(--muted)", marginTop: 4 }}>
                          {c.interpretation}
                        </p>
                      </div>
                    );
                  })}
                </div>
                <p style={{ fontSize: "0.81rem", color: "var(--muted)", marginTop: 10 }}>
                  <em>
                    Pengingat Penting: Korelasi menunjukkan adanya keterkaitan pola antarangka,
                    bukan otomatis membuktikan sebab-akibat mutlak. Kaitkan selalu dengan teori Bab
                    II dan kondisi lapangan penelitian Anda.
                  </em>
                </p>
              </div>
            )}
          </div>

          {/* BLOK 3: SARAN TABEL & NARASI BAB IV + TOMBOL 1-KLIK SISIP */}
          <div className="sheet-result-card">
            <h3 style={{ fontSize: "1.04rem", marginBottom: 8 }}>
              3. Saran Tabel &amp; Narasi Pembahasan Bab IV
            </h3>
            <p style={{ fontSize: "0.83rem", color: "var(--muted)", marginBottom: 10 }}>
              Seluruh angka di bawah ini 100% merujuk pada hasil perhitungan data Anda di atas dan
              bebas Anda sunting kembali setelah masuk ke Editor Bab IV.
            </p>

            <div className="sheet-narrative-preview">
              {result.narrative_text.split(/\n\s*\n+/).map((para, idx) => (
                <p key={idx}>{para}</p>
              ))}
            </div>

            <div className="action-row" style={{ marginTop: 14 }}>
              <button
                type="button"
                className="btn btn-primary"
                disabled={isInserting}
                onClick={handleInsertIntoBab4}
              >
                {isInserting
                  ? "Menyisipkan ke Bab IV..."
                  : "Sisipkan Tabel & Narasi ke Bab IV"}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => handleCopyOnly("table")}
              >
                {copiedKey === "table" ? "Tabel Tersalin!" : "Salin Tabel Saja"}
              </button>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => handleCopyOnly("narrative")}
              >
                {copiedKey === "narrative" ? "Narasi Tersalin!" : "Salin Narasi Saja"}
              </button>
            </div>

            <p style={{ fontSize: "0.81rem", color: "var(--muted)", marginTop: 10 }}>
              <em>
                Pengingat baik: Draf pembahasan ini adalah titik awal agar Anda tidak buntu.
                Tambahkan penjelasan konteks lapangan dan bandingkan dengan jurnal asli di Bab II
                agar analisis Bab IV Anda makin tajam.
              </em>
            </p>
          </div>
        </div>
      )}
    </div>
  );
}
