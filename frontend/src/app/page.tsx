import Link from "next/link";
import { brandConfig, formatIdr } from "@/config/brand.config";

const PAIN_POINTS = [
  {
    title: "Buntu di Halaman Kosong Sejak Awal",
    body: "Sudah punya minat topik, tetapi bingung merumuskan judul akademik, rumusan masalah, dan peta Bab I sampai Bab V agar cepat disetujui dosen pembimbing.",
  },
  {
    title: "Harus Pindah-Pindah Banyak Aplikasi",
    body: "Cari referensi di satu situs, olah data di tempat lain, tanya chat AI di tab lain, lalu pusing sendiri menyatukan semuanya ke Microsoft Word.",
  },
  {
    title: "Takut Jurnal Palsu & Buntu Baca Angka Bab IV",
    body: "Chat AI biasa sering mengarang judul jurnal yang tidak pernah ada, dan saat data kuesioner masuk, sulit menerjemahkan tabel angka menjadi pembahasan ilmiah.",
  },
  {
    title: "Begadang Urus Margin & Deg-degan Jelang Sidang",
    body: "Waktu habis membenahi nomor halaman Romawi-Arab dan Daftar Isi, padahal masih harus menyiapkan slide presentasi serta mental menghadapi pertanyaan dosen penguji.",
  },
];

const FIVE_STAGES = [
  {
    num: "1",
    title: "Judul & Peta Bab I–V",
    body: "Masukkan topik, jurusan, dan objek penelitian Anda. Dapatkan 3 pilihan judul akademik, rumusan masalah, rekomendasi metode, serta kerangka Bab I sampai Bab V yang siap didiskusikan ke dosen pembimbing.",
  },
  {
    num: "2",
    title: "Tulis di Editor ala Word + Saran AI",
    body: "Ketik dan sunting naskah langsung di ruang tulis bergaya Word. Minta saran draf subbab atau rapikan catatan revisi dosen dengan tampilan Sebelum vs Sesudah yang 100% Anda kendalikan (Sisipkan, Edit, atau Abaikan).",
  },
  {
    num: "3",
    title: "Sisip Jurnal Asli Ber-DOI",
    body: "Cari artikel ilmiah nyata langsung di samping editor tanpa pindah tab. Baca abstraknya, buka tautan resminya, lalu klik sekali untuk menyisipkan sitasi dan Daftar Pustaka gaya APA 7, IEEE, atau Harvard.",
  },
  {
    num: "4",
    title: "Olah Data Spreadsheet Bab IV",
    body: "Unggah tabel data Excel atau CSV dari kuesioner dan penelitian lapangan Anda. Angka dihitung secara akurat terlebih dahulu, lalu asisten membantu menyusun draf tabel dan narasi pembahasan tanpa mengarang data.",
  },
  {
    num: "5",
    title: "Unduh Word Rapi Kampus + PPT & Latihan Sidang",
    body: "Ekspor seluruh Bab I–V dan Daftar Pustaka ke file Word (.docx) rapi sesuai margin, spasi, dan nomor halaman kampus. Lanjutkan menyusun slide presentasi sidang serta berlatih tanya-jawab bersama simulasi dosen penguji.",
  },
];

const FEATURE_NOTES: Record<string, { benefit: string; statusNote: string }> = {
  journal_doi_search: {
    benefit: "Cari artikel ilmiah asli bertautan resmi + sisip otomatis ke Daftar Pustaka",
    statusNote: "0 hasil = 0 kredit terpotong",
  },
  outline_generator: {
    benefit: "Susun 3 pilihan judul, rumusan masalah, rekomendasi metode & kerangka Bab I–V",
    statusNote: "Siap diedit & didiskusikan ke dosen",
  },
  auto_format_docx: {
    benefit: "Rapikan margin, spasi, nomor halaman Romawi-Arab, dan Daftar Isi pedoman kampus",
    statusNote: "Bebas diedit ulang di MS Word / Google Docs",
  },
  chapter_copilot: {
    benefit: "Saran alur paragraf kontekstual dengan tombol Sisipkan / Edit / Abaikan",
    statusNote: "Kendali penuh di penulis (maks. 12.000 karakter)",
  },
  revision_lab: {
    benefit: "Tampilan Sebelum vs Sesudah + alasan perbaikan sesuai catatan pembimbing",
    statusNote: "Maks. 12.000 karakter per sesi",
  },
  spreadsheet_analysis: {
    benefit: "Baca Excel/CSV, hitung angka akurat dulu, lalu susun saran tabel & narasi Bab IV",
    statusNote: "0 angka karangan • Tahap berikutnya",
  },
  auto_ppt_sidang: {
    benefit: "Merangkum Bab I–V proyek menjadi 10–15 slide presentasi sidang bersih",
    statusNote: "Hadir di tahap Persiapan Sidang",
  },
  defense_simulation: {
    benefit: "Latihan menjawab pertanyaan dosen penguji berdasarkan isi naskah proyek Anda",
    statusNote: "Hadir di tahap Persiapan Sidang",
  },
};

const FAQS = [
  {
    q: "Apakah Skripsi Studio ini jasa joki atau membuat skripsi 1 klik jadi?",
    a: "Bukan. Skripsi Studio adalah ruang kerja penulisan terbimbing AI, bukan jasa joki. Anda memasukkan topik, gagasan, dan data penelitian Anda sendiri. Asisten AI membantu menyusun kerangka, mencarikan jurnal asli bertautan resmi, merapikan catatan revisi dosen, dan memformat Word, sementara setiap kalimat harus Anda tinjau, sunting, dan setujui sendiri.",
  },
  {
    q: "Apakah saya tetap bisa mengedit naskahnya di Microsoft Word nanti?",
    a: "Tentu bisa. Selain mengedit langsung di editor bergaya Word dalam Studio, kapan pun Anda bisa memakai fitur Unduh Word Rapi Kampus (.docx) untuk mendapatkan file Microsoft Word asli yang sudah rapi margin, spasi, nomor halaman Romawi-Arab, dan Daftar Isinya, lalu bebas Anda sunting lagi di Microsoft Word maupun Google Docs.",
  },
  {
    q: "Bagaimana cara kerja fitur olah data Spreadsheet untuk Bab IV?",
    a: "Anda cukup mengunggah file Excel (.xlsx) atau CSV hasil kuesioner dan observasi Anda. Sistem menghitung angka statistiknya secara akurat terlebih dahulu, lalu membantu menyusun saran tabel dan narasi pembahasan Bab IV berdasarkan angka nyata Anda tersebut tanpa pernah mengarang data penelitian.",
  },
  {
    q: "Apakah jurnal yang ditemukan benar-benar asli dan bisa dibuka dosen?",
    a: "Ya. Fitur Pencari Jurnal terhubung langsung ke katalog karya ilmiah resmi. Setiap artikel dilengkapi tautan resmi jurnal yang dapat Anda klik untuk membaca abstraknya terlebih dahulu, dan jika suatu pencarian tidak menemukan hasil, kredit Anda tidak terpotong (0 kredit).",
  },
  {
    q: "Bagaimana cara pembayaran paket dan aturan kreditnya?",
    a: "Anda bisa bayar cepat menggunakan QRIS (GoPay, OVO, DANA, ShopeePay, dan seluruh m-banking) maupun transfer bank, lalu kredit langsung masuk otomatis dalam hitungan menit. Biaya kredit setiap fitur selalu tampil transparan sebelum diproses, dan seluruh draf naskah Anda tetap tersimpan aman walau kredit habis.",
  },
  {
    q: "Apakah cocok untuk Tesis S2 atau KTI Kesehatan selain Skripsi S1?",
    a: "Cocok. Saat membuat proyek baru, Anda dapat memilih jenjang Skripsi (S1), Tesis (S2), maupun KTI / Diploma, serta memilih pedoman kampus yang tersedia atau mengatur margin dan huruf sendiri sesuai buku pedoman program studi Anda.",
  },
];

export default function HomePage() {
  const { brand, pricingPlans, creditRules } = brandConfig;

  return (
    <div>
      {/* Navigasi Utama */}
      <header className="topbar">
        <div className="container topbar-inner">
          <Link href="/" className="brand-mark">
            {brand.name}
          </Link>
          <nav className="nav-links" aria-label="Navigasi utama">
            <Link href="/studio" className="nav-active">
              Skripsi Studio
            </Link>
            <a href="#cara-kerja">Cara Kerja</a>
            <Link href="/format">Auto-Format</Link>
            <Link href="/jurnal">Cari Jurnal</Link>
            <a href="#harga">Harga</a>
            <a href="#faq">FAQ</a>
          </nav>
          <div className="nav-actions">
            <Link href="/jurnal" className="btn btn-secondary">
              Cari Jurnal
            </Link>
            <Link href="/studio" className="btn btn-primary">
              Mulai Gratis
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero Section v2 */}
        <section className="hero container">
          <span className="ethics-pill">
            Skripsi Studio &bull; Dari Judul Kosong sampai Lulus Sidang &bull; {brand.ethicsBadge}
          </span>
          <h1>
            Ruang Kerja Penyusun Skripsi dari 0 (Judul) sampai Lulus Sidang &mdash; 100% Karya
            Sendiri, Bukan Joki.
          </h1>
          <p className="hero-lead">
            Mulai dari mempertajam judul dan peta Bab I sampai Bab V, menulis di editor bergaya
            Word ditemani saran AI, menyisipkan jurnal ilmiah asli bertautan resmi, mengolah data
            spreadsheet Bab IV, hingga mengunduh file Word rapi pedoman kampus dan berlatih sidang.{" "}
            <strong>Bukan joki 1 klik tanpa mikir</strong> &mdash; kendali penuh dan karya tetap
            100% milik Anda.
          </p>
          <div className="hero-cta">
            <Link href="/studio" className="btn btn-primary">
              Mulai Susun Skripsi Gratis
            </Link>
            <a href="#cara-kerja" className="btn btn-secondary">
              Lihat 5 Tahap Kerjanya
            </a>
          </div>
          <div className="trust-bar">
            <span>
              &#10003; Satu ruang kerja lengkap: Judul, Editor Word, Jurnal Asli, Data Bab IV &amp;
              Sidang
            </span>
            <span>
              &#10003; Referensi dari katalog jurnal ilmiah asli bertautan resmi (bukan karangan
              AI)
            </span>
            <span>
              &#10003; Ekspor Word (.docx) rapi sesuai aturan kampus &bull; Bayar praktis via QRIS
            </span>
          </div>
        </section>

        {/* Masalah Mahasiswa v2 */}
        <section className="section container">
          <span className="section-eyebrow">Kenapa menyusun skripsi sering terasa buntu?</span>
          <h2 className="section-title">
            Dari Bingung Mulai sampai Pusing Revisi, Semua Terpisah-pisah
          </h2>
          <p className="section-sub">
            Menyusun karya ilmiah seharusnya fokus pada gagasan dan data penelitian Anda &mdash;
            bukan habis waktu berpindah aplikasi atau begadang membenahi margin.
          </p>
          <div className="grid-2">
            {PAIN_POINTS.map((item) => (
              <article key={item.title} className="card">
                <h3>{item.title}</h3>
                <p>{item.body}</p>
              </article>
            ))}
          </div>
        </section>

        {/* 5 Tahap Perjalanan 0 sampai Lulus Sidang */}
        <section id="cara-kerja" className="section container">
          <span className="section-eyebrow">Alur terpandu dari nol sampai wisuda</span>
          <h2 className="section-title">Lima Tahap Ringkas di Skripsi Studio</h2>
          <p className="section-sub">
            Semua alat penting disatukan dalam satu ruang kerja agar Anda tahu langkah berikutnya
            dari halaman judul kosong hingga siap menghadapi sidang.
          </p>
          <div className="grid-3">
            {FIVE_STAGES.map((step) => (
              <article key={step.num} className="card">
                <div className="step-num">{step.num}</div>
                <h3>{step.title}</h3>
                <p>{step.body}</p>
              </article>
            ))}
          </div>
        </section>

        {/* Tabel Transparan 8 Fitur Kredit Studio */}
        <section id="fitur" className="section container">
          <span className="section-eyebrow">Transparan tanpa janji unlimited palsu</span>
          <h2 className="section-title">Biaya Kredit Jujur untuk Seluruh 8 Fitur Studio</h2>
          <p className="section-sub">
            Setiap langkah jelas terlihat biayanya sebelum Anda menekan tombol. Jika pencarian
            jurnal tidak menemukan hasil atau file unggahan gagal dibaca,{" "}
            <strong>kredit Anda tidak terpotong (0 kredit)</strong>.
          </p>
          <div className="card" style={{ overflowX: "auto" }}>
            <table className="credit-table">
              <thead>
                <tr>
                  <th>Fitur di Skripsi Studio</th>
                  <th>Manfaat Utama</th>
                  <th>Biaya</th>
                  <th>Keterangan Jujur</th>
                </tr>
              </thead>
              <tbody>
                {creditRules.map((rule) => {
                  const meta = FEATURE_NOTES[rule.featureCode];
                  return (
                    <tr key={rule.featureCode}>
                      <td>
                        <strong>{rule.label}</strong>
                      </td>
                      <td>{meta ? meta.benefit : rule.fupNote}</td>
                      <td>
                        <span className="badge-soft">{rule.costCredits} kredit</span>
                      </td>
                      <td style={{ color: "var(--muted)" }}>
                        {meta ? meta.statusNote : rule.unit}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        {/* 4 Paket Harga Ramah Mahasiswa */}
        <section id="harga" className="section container">
          <span className="section-eyebrow">Harga ramah kantong mahasiswa</span>
          <h2 className="section-title">Pilih Paket Sesuai Tahap Skripsimu</h2>
          <p className="section-sub">
            Aktif otomatis lewat QRIS (GoPay, OVO, DANA, ShopeePay, dan m-banking) maupun transfer
            bank &mdash; tanpa kirim bukti manual ke admin dan tanpa perpanjangan otomatis.
          </p>
          <div className="grid-4">
            {pricingPlans.map((plan) => (
              <article
                key={plan.code}
                className={`card plan-card ${plan.recommended ? "plan-featured" : ""}`}
              >
                {plan.badge && <span className="badge-soft">{plan.badge}</span>}
                <h3 style={{ marginTop: 8 }}>{plan.name}</h3>
                <div className="plan-price">{formatIdr(plan.priceIdr)}</div>
                <div className="plan-billing">{plan.billingLabel}</div>
                <div className="plan-quota">
                  {plan.creditsQuota} kredit &bull; batas harian {plan.dailyFairUseCap} kredit
                </div>
                <ul className="plan-list">
                  {plan.highlights.map((hl) => (
                    <li key={hl}>{hl}</li>
                  ))}
                </ul>
                <Link
                  href="/studio"
                  className={plan.recommended ? "btn btn-primary" : "btn btn-secondary"}
                  style={{ width: "100%", marginTop: "auto" }}
                >
                  {plan.priceIdr === 0 ? "Mulai Gratis" : "Mulai di Studio"}
                </Link>
              </article>
            ))}
          </div>
        </section>

        {/* 6 FAQ v2 */}
        <section id="faq" className="section container">
          <span className="section-eyebrow">Pertanyaan yang sering ditanyakan</span>
          <h2 className="section-title">Masih Ragu? Ini Jawaban Jujurnya</h2>
          <div className="faq-list">
            {FAQS.map((item) => (
              <article key={item.q} className="card">
                <h3 style={{ fontSize: "1.02rem", marginBottom: 6 }}>{item.q}</h3>
                <p style={{ color: "var(--muted)", fontSize: "0.94rem" }}>{item.a}</p>
              </article>
            ))}
          </div>
        </section>

        {/* CTA Penutup */}
        <section className="section container">
          <div className="cta-box">
            <h2>Mulai Langkah Pertama Skripsimu Hari Ini</h2>
            <p>
              Dari judul kosong sampai naskah rapi siap sidang &mdash; semua tersusun tenang dalam
              satu ruang kerja yang menghargai keaslian karya Anda.
            </p>
            <div className="hero-cta" style={{ justifyContent: "center" }}>
              <Link href="/studio" className="btn btn-primary">
                Mulai Susun Skripsi Gratis
              </Link>
              <Link href="/format" className="btn btn-secondary">
                Coba Auto-Format Word (.docx)
              </Link>
            </div>
            <p style={{ fontSize: "0.84rem", color: "var(--muted)", marginTop: 12 }}>
              Gratis dicoba &bull; Kendali 100% di penulis &bull; Tanpa kartu kredit
            </p>
          </div>
        </section>
      </main>

      {/* Footer + Pernyataan Etika Resmi Anti-Joki */}
      <footer className="site-footer">
        <div className="container">
          <div style={{ fontWeight: 800, color: "var(--primary)", marginBottom: 8 }}>
            {brand.name} &mdash; {brand.ethicsBadge}
          </div>
          <p style={{ fontSize: "0.86rem", color: "var(--muted)", maxWidth: 880 }}>
            {brand.name} adalah perangkat lunak ruang kerja penulisan, pengelolaan referensi ilmiah
            asli, olah data dasar, dan tata letak dokumen akademik bagi mahasiswa Indonesia. Kami
            tidak menyediakan jasa joki penulisan atau pembuatan karya ilmiah otomatis tanpa peran
            penulis. Seluruh ide penelitian, data lapangan, penyuntingan akhir, dan tanggung jawab
            akademik 100% berada di tangan penulis. Platform ini bersifat independen dan tidak
            berafiliasi dengan perguruan tinggi mana pun.
          </p>
        </div>
      </footer>
    </div>
  );
}
