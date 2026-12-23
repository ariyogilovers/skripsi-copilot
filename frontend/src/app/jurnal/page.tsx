"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { brandConfig } from "@/config/brand.config";

const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") || "http://127.0.0.1:8010";

type CitationStyle = "apa7" | "ieee" | "harvard";
type SortOption = "relevance" | "newest" | "most_cited";

interface JournalCitations {
  apa7: string;
  apa7InText: string;
  ieee: string;
  ieeeInText: string;
  harvard: string;
  harvardInText: string;
}

interface JournalArticle {
  title: string;
  authors: string[];
  year: number | null;
  journalName: string;
  doi: string;
  doiUrl: string;
  openalexUrl: string | null;
  citedByCount: number;
  abstractSnippet: string | null;
  source: string;
  citations: JournalCitations;
}

interface JournalSearchResponse {
  query: string;
  style: CitationStyle;
  yearFrom: number | null;
  totalFound: number;
  creditsDebited: number;
  creditsRemaining: number | null;
  ethicsReminder: string;
  emptyStateMessage: string | null;
  results: JournalArticle[];
}

const QUICK_CHIPS = [
  { label: "UMKM & QRIS", query: "social media marketing SMEs digital payment Indonesia" },
  { label: "Pembelajaran berbasis proyek", query: "project-based learning critical thinking students" },
  { label: "Kelelahan akademik mahasiswa", query: "academic burnout peer social support students" },
  { label: "Pelayanan publik digital", query: "e-government digital public service quality satisfaction" },
];

const STYLE_LABELS: Record<CitationStyle, { name: string; hint: string }> = {
  apa7: {
    name: "APA 7",
    hint: "Paling umum untuk Manajemen, Psikologi, Pendidikan, Kesehatan, Akuntansi, Komunikasi, & Sosial.",
  },
  ieee: {
    name: "IEEE",
    hint: "Memakai nomor urut [1], standar jurusan Teknik & Informatika.",
  },
  harvard: {
    name: "Harvard",
    hint: "Gaya penulis-tahun, sering dipakai Hukum, Pertanian, & sebagian prodi Ekonomi.",
  },
};

export default function JournalSearchPage() {
  const journalCost =
    brandConfig.creditRules.find((r) => r.featureCode === "journal_doi_search")?.costCredits ?? 2;

  const currentYear = new Date().getFullYear();

  const [query, setQuery] = useState("");
  const [yearRange, setYearRange] = useState<"3" | "5" | "10" | "all">("5");
  const [style, setStyle] = useState<CitationStyle>("apa7");
  const [sortBy, setSortBy] = useState<SortOption>("relevance");
  const [balance, setBalance] = useState<number>(20);

  const [isSearching, setIsSearching] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [searchResult, setSearchResult] = useState<JournalSearchResponse | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);
  const [selectedDois, setSelectedDois] = useState<string[]>([]);

  useEffect(() => {
    let active = true;
    async function loadWallet() {
      try {
        const res = await fetch(`${API_BASE_URL}/api/demo/wallet`);
        if (active && res.ok) {
          const data = await res.json();
          setBalance(Number(data.balance ?? 20));
        }
      } catch {
        // Fallback aman saat offline
      }
    }
    loadWallet();
    return () => {
      active = false;
    };
  }, []);

  function computeYearFrom(rangeValue: "3" | "5" | "10" | "all"): number | null {
    if (rangeValue === "all") return null;
    return currentYear - Number(rangeValue);
  }

  function getCitationText(article: JournalArticle): { ref: string; inText: string } {
    if (style === "ieee") {
      return { ref: article.citations.ieee, inText: article.citations.ieeeInText };
    }
    if (style === "harvard") {
      return { ref: article.citations.harvard, inText: article.citations.harvardInText };
    }
    return { ref: article.citations.apa7, inText: article.citations.apa7InText };
  }

  async function copyText(key: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => {
        setCopiedKey((prev) => (prev === key ? null : prev));
      }, 2200);
    } catch {
      setErrorMsg("Browser tidak mengizinkan salin otomatis. Silakan blok teks lalu tekan Ctrl+C.");
    }
  }

  function toggleSelectDoi(doi: string) {
    setSelectedDois((prev) =>
      prev.includes(doi) ? prev.filter((item) => item !== doi) : [...prev, doi]
    );
  }

  async function runSearch(customQuery?: string, customRange?: "3" | "5" | "10" | "all") {
    const activeQuery = (customQuery ?? query).trim();
    const activeRange = customRange ?? yearRange;

    setErrorMsg(null);
    if (!activeQuery) {
      setErrorMsg("Ketik topik atau beberapa kata kunci skripsi Anda dulu ya sebelum mulai mencari.");
      return;
    }

    setIsSearching(true);
    setSelectedDois([]);
    try {
      const response = await fetch(`${API_BASE_URL}/api/journals/search`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query: activeQuery,
          limit: 6,
          yearFrom: computeYearFrom(activeRange),
          style,
          sortBy,
        }),
      });

      if (!response.ok) {
        let friendlyMessage =
          "Katalog jurnal sedang sedikit melambat. Tenang, kredit Anda tidak terpotong. Tunggu sebentar lalu coba klik cari lagi.";
        try {
          const err = await response.json();
          if (typeof err.detail === "string") {
            friendlyMessage = err.detail;
          } else if (err.detail && typeof err.detail.message === "string") {
            friendlyMessage = err.detail.message;
          }
        } catch {
          // Gunakan pesan default
        }
        setErrorMsg(friendlyMessage);
        return;
      }

      const data: JournalSearchResponse = await response.json();
      setSearchResult(data);
      if (data.creditsRemaining !== null) {
        setBalance(data.creditsRemaining);
      }
    } catch {
      setErrorMsg(
        "Katalog jurnal sedang sedikit melambat atau aplikasi lokal belum menyala. Tenang, kredit Anda tidak terpotong. Coba lagi beberapa saat."
      );
    } finally {
      setIsSearching(false);
    }
  }

  function handleFormSubmit(e: React.FormEvent) {
    e.preventDefault();
    runSearch();
  }

  function copySelectedBibliography() {
    if (!searchResult || selectedDois.length === 0) return;
    const lines = searchResult.results
      .filter((item) => selectedDois.includes(item.doi))
      .map((item) => getCitationText(item).ref);
    copyText("bulk", lines.join("\n\n"));
  }

  return (
    <>
      <header className="topbar">
        <div className="container topbar-inner">
          <Link href="/" className="brand-mark">
            {brandConfig.brand.name}
          </Link>
          <nav className="nav-links" aria-label="Navigasi aplikasi">
            <Link href="/studio">Skripsi Studio</Link>
            <Link href="/format">Auto-Format (.docx)</Link>
            <Link href="/jurnal" className="nav-active">
              Cari Jurnal Asli
            </Link>
            <Link href="/#harga">Paket Harga</Link>
          </nav>
          <div className="nav-actions">
            <span className="credit-pill">Sisa Kredit: {balance}</span>
            <Link href="/format" className="btn btn-secondary">
              Auto-Format
            </Link>
          </div>
        </div>
      </header>

      <main className="container">
        <section className="section" style={{ paddingBottom: 20 }}>
          <span className="ethics-pill">
            Biaya pencarian: {journalCost} kredit &bull; 0 Hasil = 0 Kredit Terpotong
          </span>
          <h1 className="section-title" style={{ marginTop: 12 }}>
            Cari Jurnal Ilmiah Asli &amp; Daftar Pustaka
          </h1>
          <p className="section-sub" style={{ marginBottom: 0 }}>
            Temukan referensi nyata langsung dari katalog literatur akademik lengkap dengan tautan
            sumber aslinya, bukan jurnal karangan AI.
          </p>
        </section>

        {/* Form Pencarian & Filter */}
        <form className="card" onSubmit={handleFormSubmit}>
          <div className="field-group">
            <label htmlFor="journal-query">Topik atau Kata Kunci Skripsi Anda</label>
            <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
              <input
                id="journal-query"
                type="text"
                className="input"
                style={{ flex: "1 1 320px" }}
                placeholder='Ketik 2 sampai 5 kata kunci utama, misal: "dukungan keluarga kepatuhan obat diabetes" atau "digital payment SMEs"'
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
              <button type="submit" className="btn btn-primary btn-lg" disabled={isSearching}>
                {isSearching ? "Sedang Menelusuri..." : `Cari Jurnal Asli (${journalCost} Kredit)`}
              </button>
            </div>

            <div className="chip-row" aria-label="Contoh topik cepat">
              {QUICK_CHIPS.map((chip) => (
                <button
                  key={chip.label}
                  type="button"
                  className="chip"
                  onClick={() => {
                    setQuery(chip.query);
                    runSearch(chip.query);
                  }}
                >
                  {chip.label}
                </button>
              ))}
            </div>
          </div>

          <div className="filter-grid">
            <div className="field-group">
              <label htmlFor="year-range">Rentang Tahun Terbit</label>
              <select
                id="year-range"
                className="select"
                value={yearRange}
                onChange={(e) => setYearRange(e.target.value as "3" | "5" | "10" | "all")}
              >
                <option value="5">5 tahun terakhir (Disarankan dosen)</option>
                <option value="3">3 tahun terakhir</option>
                <option value="10">10 tahun terakhir</option>
                <option value="all">Semua tahun</option>
              </select>
            </div>

            <div className="field-group">
              <label htmlFor="citation-style">Format Daftar Pustaka</label>
              <select
                id="citation-style"
                className="select"
                value={style}
                onChange={(e) => setStyle(e.target.value as CitationStyle)}
              >
                <option value="apa7">APA 7 (Umum / Sosial / Kesehatan)</option>
                <option value="ieee">IEEE (Teknik &amp; Informatika)</option>
                <option value="harvard">Harvard (Hukum / Pertanian / Ekonomi)</option>
              </select>
              <span className="meta">{STYLE_LABELS[style].hint}</span>
            </div>

            <div className="field-group">
              <label htmlFor="sort-by">Urutkan Berdasarkan</label>
              <select
                id="sort-by"
                className="select"
                value={sortBy}
                onChange={(e) => setSortBy(e.target.value as SortOption)}
              >
                <option value="relevance">Paling Relevan</option>
                <option value="newest">Terbaru</option>
                <option value="most_cited">Paling Banyak Dikutip</option>
              </select>
            </div>
          </div>
        </form>

        {/* Status Loading & Error */}
        <div style={{ marginTop: 20, display: "flex", flexDirection: "column", gap: 16 }}>
          {isSearching && (
            <div className="alert alert-warn">
              Sedang menelusuri katalog jurnal ilmiah asli dan menyusun format sitasi untuk topik
              Anda...
            </div>
          )}

          {errorMsg && <div className="alert alert-error">{errorMsg}</div>}

          {/* Empty State Jujur (0 Hasil = 0 Kredit Terpotong) */}
          {searchResult && searchResult.totalFound === 0 && (
            <div className="card">
              <h3>Belum ditemukan jurnal yang cocok untuk kata kunci ini</h3>
              <p>
                Kata kunci yang dimasukkan sepertinya terlalu panjang atau terlalu spesifik,
                sehingga belum ada artikel yang pas di rentang tahun pilihan Anda.
              </p>
              <div className="alert alert-success">
                <strong>Jaminan Kredit:</strong> Karena hasil pencarian kosong,{" "}
                <strong>kredit Anda tidak terpotong (0 kredit)</strong>.
              </div>
              <ol className="guide-steps">
                <li>
                  <strong>Persingkat kata kunci</strong> menjadi 2 hingga 4 kata inti saja (hindari
                  menyalin satu kalimat judul skripsi secara utuh).
                </li>
                <li>
                  <strong>Perluas rentang tahun terbit</strong>, misalnya dari 5 tahun terakhir
                  menjadi 10 tahun terakhir.
                </li>
                <li>
                  <strong>Coba padanan bahasa Inggris</strong> untuk menjangkau lebih banyak jurnal
                  internasional yang relevan.
                </li>
              </ol>
              <div className="action-row">
                <button
                  type="button"
                  className="btn btn-secondary"
                  onClick={() => document.getElementById("journal-query")?.focus()}
                >
                  Ubah Kata Kunci
                </button>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => {
                    setYearRange("10");
                    runSearch(query, "10");
                  }}
                >
                  Perluas ke 10 Tahun Terakhir
                </button>
              </div>
            </div>
          )}

          {/* Hasil Pencarian Jurnal Asli */}
          {searchResult && searchResult.totalFound > 0 && (
            <>
              <div className="alert alert-success">
                <strong>
                  Ketemu {searchResult.totalFound} jurnal asli!
                </strong>{" "}
                Semua dilengkapi tautan resmi untuk Anda cek langsung. (Terpakai:{" "}
                {searchResult.creditsDebited} kredit
                {searchResult.creditsRemaining !== null
                  ? ` • Sisa kredit: ${searchResult.creditsRemaining}`
                  : ""}
                )
              </div>

              {/* Pengingat Etis Wajib (Atas) */}
              <div className="ethics-banner">
                <strong>Pengingat Akademik: {searchResult.ethicsReminder}</strong> Pastikan isi,
                metode, dan hasil penelitian dalam jurnal tersebut benar-benar mendukung argumen
                skripsi Anda sebelum memasukkannya ke Daftar Pustaka. Gunakan tombol{" "}
                <strong>Buka Jurnal Asli</strong> untuk mengecek sumber langsung.
              </div>

              {/* Aksi Salin Banyak Sekaligus */}
              {selectedDois.length > 0 && (
                <div className="card" style={{ padding: 14 }}>
                  <div className="journal-header" style={{ alignItems: "center" }}>
                    <strong>{selectedDois.length} jurnal dicentang</strong>
                    <button
                      type="button"
                      className="btn btn-primary"
                      onClick={copySelectedBibliography}
                    >
                      {copiedKey === "bulk"
                        ? "Tersalin! Tinggal tempel di Word"
                        : `Salin ${selectedDois.length} Daftar Pustaka Sekaligus`}
                    </button>
                  </div>
                </div>
              )}

              {searchResult.results.map((article) => {
                const cit = getCitationText(article);
                const checked = selectedDois.includes(article.doi);
                const authorsPreview =
                  article.authors.length > 3
                    ? `${article.authors.slice(0, 3).join(", ")} dkk.`
                    : article.authors.join(", ");

                return (
                  <article key={article.doi} className="journal-card">
                    <div className="journal-header">
                      <div style={{ display: "flex", gap: 10, alignItems: "flex-start" }}>
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleSelectDoi(article.doi)}
                          aria-label={`Pilih jurnal ${article.title}`}
                          style={{ marginTop: 6, width: 18, height: 18 }}
                        />
                        <div>
                          <span className="ethics-pill" style={{ marginBottom: 8 }}>
                            Jurnal Asli &bull; Tautan Resmi Tersedia
                          </span>
                          <h2 style={{ fontSize: "1.12rem", lineHeight: 1.35, marginTop: 6 }}>
                            {article.title}
                          </h2>
                          <div className="meta" style={{ marginTop: 4 }}>
                            {authorsPreview} &bull; {article.year ?? "Tahun tidak tercantum"}{" "}
                            &bull; {article.journalName} &bull; Dikutip {article.citedByCount}x
                          </div>
                        </div>
                      </div>
                    </div>

                    <div>
                      <div className="meta" style={{ fontWeight: 700, marginBottom: 4 }}>
                        Abstrak / Ringkasan Singkat
                      </div>
                      <p style={{ fontSize: "0.92rem", color: "var(--muted)" }}>
                        {article.abstractSnippet ||
                          'Ringkasan abstrak tidak tersedia di katalog; klik "Buka Jurnal Asli" untuk membaca langsung di situs penerbit.'}
                      </p>
                    </div>

                    <div>
                      <div className="meta" style={{ fontWeight: 700, marginBottom: 4 }}>
                        Siap Tempel di Daftar Pustaka ({STYLE_LABELS[style].name})
                      </div>
                      <div className="citation-box">{cit.ref}</div>
                    </div>

                    <div className="action-row">
                      <a
                        href={article.doiUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="btn btn-primary"
                      >
                        Buka Jurnal Asli
                      </a>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => copyText(`intext-${article.doi}`, cit.inText)}
                      >
                        {copiedKey === `intext-${article.doi}`
                          ? "Tersalin!"
                          : `Salin Kutipan ${cit.inText}`}
                      </button>
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => copyText(`ref-${article.doi}`, cit.ref)}
                      >
                        {copiedKey === `ref-${article.doi}`
                          ? "Tersalin! Tinggal tempel di Word"
                          : "Salin Daftar Pustaka"}
                      </button>
                    </div>
                  </article>
                );
              })}

              {/* Pengingat Etis Wajib (Bawah) */}
              <div className="ethics-banner">
                <strong>Pengingat Akademik: {searchResult.ethicsReminder}</strong>
              </div>
            </>
          )}
        </div>
      </main>

      <footer>
        <div className="container">
          <strong>{brandConfig.brand.name}</strong> &mdash; {brandConfig.brand.ethicsBadge}.
          Semua tautan jurnal berasal langsung dari katalog literatur ilmiah asli.
        </div>
      </footer>
    </>
  );
}
