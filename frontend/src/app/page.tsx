import Link from "next/link";
import { brandConfig, formatIdr } from "@/config/brand.config";

const PAIN_POINTS = [
  {
    title: "Format Word Selalu Berantakan",
    body: "Margin kiri 4 cm, kanan-atas-bawah 3 cm, halaman Romawi di depan, angka Arab di Bab I — geser satu paragraf saja, Daftar Isi langsung kacau semua.",
  },
  {
    title: "Referensi dari Chat AI Biasa Sering Palsu",
    body: "Niat hati cari sumber cepat, eh pas dicek dosen judul jurnalnya ternyata tidak pernah ada. Bikin malu sekaligus tambah revisi.",
  },
  {
    title: "Revisi Dosen Numpuk Menjelang Deadline",
    body: "Catatan pembimbing banyak, bahasa masih terlalu kaku atau kurang akademis, bingung harus mulai merapikan kalimat dari bagian mana dulu.",
  },
  {
    title: "Ingin Cepat Selesai, Tapi Ogah Pakai Joki",
    body: "Maunya tetap lulus terhormat dengan karya sendiri — bukan beli tulisan orang — apalagi untuk pejuang Skripsi S1, Tesis S2 sambil kerja, atau KTI Kesehatan yang waktunya serba mepet.",
  },
];

const STEPS = [
  {
    num: "1",
    title: "Unggah Naskah & Pilih Kampus",
    body: "Unggah file Word (.docx) yang sedang Anda kerjakan, lalu pilih pedoman kampus atau atur ukuran margin sendiri.",
  },
  {
    num: "2",
    title: "Rapikan, Cari Jurnal, atau Tinjau Revisi",
    body: "Gunakan fitur yang sedang dibutuhkan. Untuk perbaikan kalimat, Anda selalu melihat perbandingan sebelum-sesudah sebelum menyetujuinya.",
  },
  {
    num: "3",
    title: "Unduh File Rapi Siap Kumpul",
    body: "Unduh kembali dalam bentuk file Word rapi yang langsung enak dibuka di Microsoft Word maupun Google Docs.",
  },
];

const MVP_FEATURES = [
  {
    title: "Auto-Format .docx Pedoman Kampus",
    subtitle: "Unggah Word berantakan, keluar naskah rapi sesuai aturan kampus.",
    body: "Tidak perlu lagi begadang mengatur pemisah halaman di Microsoft Word. Pilih 10 profil kampus top Indonesia atau atur margin bebas sendiri, lalu sistem otomatis merapikan margin, jenis huruf, spasi, penomoran halaman Romawi (i, ii, iii) pada bagian awal, angka Arab (1, 2, 3) mulai Bab I, hingga struktur Daftar Isi otomatis.",
    bullets: [
      "Mendukung Skripsi S1, Tesis S2, hingga KTI Kesehatan",
      "Tersedia opsi atur margin, huruf, dan spasi sesuai buku pedoman kampus Anda",
      "Hasil tetap berupa file Word (.docx) yang bebas Anda sunting lagi kapan saja",
    ],
  },
  {
    title: "Pencari Jurnal Asli Anti-Palsu & Daftar Pustaka",
    subtitle: "Referensi nyata bertautan resmi — bukan jurnal karangan AI.",
    body: "Cari artikel ilmiah relevan langsung dari katalog literatur akademik global. Setiap hasil menampilkan penulis, tahun terbit, dan tautan resmi jurnal yang bisa langsung diklik untuk dibaca dan dibuktikan ke dosen pembimbing. Tinggal salin gaya APA 7, IEEE, atau Harvard secara rapi.",
    bullets: [
      "Tautan sumber asli dapat dibuka dan diverifikasi langsung",
      "Format kutipan dalam teks & Daftar Pustaka tersusun otomatis",
      "Cocok untuk memperkaya Bab I, Tinjauan Pustaka Bab II, dan Pembahasan",
    ],
  },
  {
    title: "Lab Revisi Catatan Dosen & Parafrase Akademik",
    subtitle: "Pahami catatan pembimbing, rapikan kalimat tanpa mengubah makna.",
    body: "Unggah naskah atau tempel paragraf bersama catatan revisi dari dosen pembimbing. Asisten AI membantu menyarankan perbaikan alur kalimat, pilihan kata baku, dan gaya bahasa ilmiah dengan tampilan perbandingan sebelum dan sesudah yang jelas — Anda sendiri yang memutuskan mana saran yang dipakai.",
    bullets: [
      "Tampilan perbandingan perubahan yang transparan (kendali 100% di Anda)",
      "Bahasa Indonesia akademik yang natural dan enak dibaca",
      "Mempercepat revisi tanpa menghilangkan suara asli penelitian Anda",
    ],
  },
];

const PLAN_CTA_LABELS: Record<string, string> = {
  free: "Mulai Gratis",
  kepepet_14d: "Pilih Paket Kepepet",
  pro_monthly: "Pilih Pro Bulanan",
  pro_quarterly: "Pilih Paket 3 Bulan",
};

const PLAN_SUITED_FOR: Record<string, string> = {
  free: "Mahasiswa yang mau coba dulu sebelum bayar",
  kepepet_14d: "Pejuang deadline seminar proposal, revisi cepat, atau siap kumpul",
  pro_monthly: "Mahasiswa yang sedang rutin bimbingan setiap minggu",
  pro_quarterly: "Penyusunan tuntas dari proposal hingga siap sidang (termasuk Tesis S2)",
};

const FAQS = [
  {
    q: "Apakah memakai platform ini aman dari tuduhan plagiarisme atau dianggap joki?",
    a: "Aman, karena kami dirancang sebagai alat bantu penulisan dan tata letak (AI Copilot), bukan jasa joki. Ide, data lapangan, dan isi penelitian tetap berasal dari Anda. Fitur kami membantu pekerjaan teknis seperti merapikan format kampus, mencari jurnal asli bertautan resmi, dan memberi saran perbaikan kalimat yang tetap harus Anda tinjau serta setujui sendiri sebelum dikumpulkan.",
  },
  {
    q: "Bagaimana cara pembayarannya? Apakah harus kirim bukti transfer ke WhatsApp admin?",
    a: "Tidak perlu repot kirim bukti transfer. Anda cukup memilih paket, lalu bayar menggunakan QRIS (bisa lewat semua aplikasi m-banking, GoPay, OVO, DANA, atau ShopeePay) maupun transfer bank yang tersedia. Begitu pembayaran terkonfirmasi, akun dan kuota kredit Anda langsung aktif otomatis dalam hitungan menit.",
  },
  {
    q: "Bagaimana jika pedoman kampus saya belum ada di daftar format otomatis?",
    a: "Tenang, Anda tetap bisa menggunakan menu Pengaturan Format Bebas untuk memasukkan sendiri ukuran margin (misalnya 4-3-3-3 cm atau 4-4-3-3 cm), jenis dan ukuran huruf, jarak spasi, serta penomoran halaman sesuai buku panduan kampus Anda. Daftar profil kampus juga terus kami tambah secara berkala.",
  },
  {
    q: "Apakah jurnal yang ditemukan benar-benar asli dan bisa dicek dosen pembimbing?",
    a: "Ya. Berbeda dengan chat AI biasa yang terkadang mengarang judul referensi, fitur Pencari Jurnal kami mengambil data langsung dari basis data karya ilmiah global yang asli. Setiap rekomendasi dilengkapi tautan resmi ke halaman artikel aslinya agar Anda bisa membaca isinya terlebih dahulu dan membuktikannya ke dosen.",
  },
  {
    q: "Bagaimana cara kerja fitur Lab Revisi dari catatan dosen?",
    a: "Cukup unggah file Word (.docx) atau tempel bagian naskah yang sedang direvisi, lalu masukkan catatan dari dosen pembimbing. Sistem akan menampilkan saran perbaikan secara berdampingan (sebelum dan sesudah) beserta alasan singkatnya. Anda bebas menerima, menyunting ulang, atau menolak setiap saran agar gaya tulisan tetap sesuai karakter Anda.",
  },
  {
    q: "Bagaimana aturan kuota kreditnya, dan apa yang terjadi kalau kredit saya habis?",
    a: "Setiap paket memiliki jatah kuota kredit yang tertulis transparan di dasbor akun Anda, dan jumlah kredit yang dibutuhkan selalu tampil sebelum Anda menjalankan suatu fitur. Jika kredit habis, fitur pemrosesan baru akan berhenti sementara agar tidak ada biaya tak terduga — namun semua proyek dan dokumen yang sudah selesai tetap tersimpan aman dan tetap bisa Anda unduh.",
  },
];

export default function HomePage() {
  const { brand, pricingPlans, creditRules } = brandConfig;

  const autoFormatRule = creditRules.find((r) => r.featureCode === "auto_format_docx");
  const journalRule = creditRules.find((r) => r.featureCode === "journal_doi_search");
  const revisionRule = creditRules.find((r) => r.featureCode === "revision_lab");

  return (
    <>
      <header className="topbar">
        <div className="container topbar-inner">
          <Link href="/" className="brand-mark">
            {brand.name}
          </Link>
          <nav className="nav-links" aria-label="Navigasi utama">
            <Link href="/studio" className="nav-active">Skripsi Studio</Link>
            <Link href="/format">Auto-Format</Link>
            <Link href="/jurnal">Cari Jurnal</Link>
            <a href="#fitur">Fitur</a>
            <a href="#harga">Harga</a>
            <a href="#faq">FAQ</a>
          </nav>
          <div className="nav-actions">
            <Link href="/jurnal" className="btn btn-secondary">
              Cari Jurnal
            </Link>
            <Link href="/studio" className="btn btn-primary">
              Buka Skripsi Studio
            </Link>
          </div>
        </div>
      </header>

      <main>
        {/* Hero Section */}
        <section className="hero container">
          <span className="ethics-pill">
            AI Copilot &amp; Auto-Format Akademik &bull; 100% Karya Sendiri
          </span>
          <h1>
            Skripsi Berantakan &amp; Revisi Numpuk? Rapikan Sesuai Pedoman Kampus dalam Hitungan
            Menit.
          </h1>
          <p className="hero-sub">
            Unggah naskah Word Anda untuk merapikan margin, nomor halaman Romawi-Arab, dan Daftar
            Isi otomatis. Dilengkapi pencari jurnal ilmiah asli bertautan resmi serta Lab Revisi
            catatan dosen — <strong>bukan joki, 100% tetap karya Anda.</strong>
          </p>
          <div className="hero-cta">
            <Link href="/format" className="btn btn-primary btn-lg">
              Coba Gratis Sekarang
            </Link>
            <a href="#cara-kerja" className="btn btn-secondary btn-lg">
              Lihat Cara Kerjanya
            </a>
          </div>
          <div className="trust-bar">
            <span className="trust-item">Sesuai aturan margin &amp; halaman kampus Indonesia</span>
            <span className="trust-item">
              Referensi dari katalog jurnal ilmiah asli (bukan karangan AI)
            </span>
            <span className="trust-item">
              Bisa dicoba gratis &bull; Bayar praktis via QRIS &amp; E-Wallet
            </span>
          </div>
        </section>

        {/* 4 Masalah Mahasiswa */}
        <section className="section section-alt">
          <div className="container">
            <div className="eyebrow">Kenapa Ngerjain Skripsi Terasa Berat?</div>
            <h2 className="section-title">
              Nulisnya Sudah Capek, Eh Waktu Habis Cuma Buat Urusan Teknis
            </h2>
            <p className="section-sub">
              Masalah paling sering bikin mahasiswa begadang bukan kurang ide penelitian, melainkan
              urusan format Word, referensi, dan revisi berulang.
            </p>
            <div className="grid-4">
              {PAIN_POINTS.map((item) => (
                <article key={item.title} className="card">
                  <h3>{item.title}</h3>
                  <p>{item.body}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* 3 Langkah Cara Kerja */}
        <section className="section" id="cara-kerja">
          <div className="container">
            <div className="eyebrow">Cara Kerja</div>
            <h2 className="section-title">Tiga Langkah Ringkas Menuju Naskah Siap Bimbingan</h2>
            <p className="section-sub">
              Tanpa pengaturan rumit. Unggah naskah Anda, pilih pedoman kampus, lalu unduh kembali
              dalam bentuk file Word yang siap dibuka di Microsoft Word maupun Google Docs.
            </p>
            <div className="grid-3">
              {STEPS.map((step) => (
                <article key={step.num} className="card">
                  <span className="step-num">{step.num}</span>
                  <h3>{step.title}</h3>
                  <p>{step.body}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* 3 Fitur Utama MVP */}
        <section className="section section-alt" id="fitur">
          <div className="container">
            <div className="eyebrow">Fitur Inti yang Langsung Terasa Manfaatnya</div>
            <h2 className="section-title">
              Tiga Alat Bantu Paling Dibutuhkan Pejuang Skripsi &amp; Tesis
            </h2>
            <p className="section-sub">
              Dirancang khusus untuk kebutuhan tugas akhir mahasiswa Indonesia — dari Skripsi S1,
              Tesis S2, sampai KTI Kesehatan.
            </p>
            <div className="grid-3">
              {MVP_FEATURES.map((feat) => (
                <article key={feat.title} className="card">
                  <h3>{feat.title}</h3>
                  <p>
                    <strong>{feat.subtitle}</strong>
                  </p>
                  <p>{feat.body}</p>
                  <ul className="highlights">
                    {feat.bullets.map((point) => (
                      <li key={point}>{point}</li>
                    ))}
                  </ul>
                </article>
              ))}
            </div>

            <div className="coming-soon">
              <strong>Segera hadir di pembaruan berikutnya:</strong> Kami juga sedang menyiapkan
              fitur <strong>Auto-PPT Sidang</strong>,{" "}
              <strong>Simulasi Tanya-Jawab Dosen Penguji AI</strong>, dan{" "}
              <strong>Asisten Olah Data Kuesioner Bab 4</strong> untuk menemani Anda sampai hari
              kelulusan.
            </div>
          </div>
        </section>

        {/* Tabel Harga 4 Paket & Penjelasan Kuota Kredit Jujur */}
        <section className="section" id="harga">
          <div className="container">
            <div className="eyebrow">Harga Ramah Kantong Mahasiswa</div>
            <h2 className="section-title">Bayar Sesuai Kebutuhan, Bukan Langganan Berat</h2>
            <p className="section-sub">
              Mulai dari paket gratis untuk mencoba, hingga <strong>Paket Kepepet Rp 29.000</strong>{" "}
              sekali bayar saat dikejar jadwal bimbingan atau sidang. Aktif otomatis lewat QRIS
              tanpa perlu konfirmasi manual.
            </p>

            <div className="grid-4">
              {pricingPlans.map((plan) => (
                <article
                  key={plan.code}
                  className={`card ${plan.recommended ? "card-recommended" : ""}`}
                >
                  <span className="badge">{plan.badge}</span>
                  <h3>{plan.name}</h3>
                  <div className="price">{formatIdr(plan.priceIdr)}</div>
                  <div className="meta">
                    {plan.billingLabel} &bull; {plan.creditsQuota.toLocaleString("id-ID")} kredit
                  </div>
                  <p>{PLAN_SUITED_FOR[plan.code] ?? ""}</p>
                  <ul className="highlights">
                    {plan.highlights.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                  <Link
                    href="/format"
                    className={`btn btn-full ${
                      plan.recommended ? "btn-primary" : "btn-secondary"
                    }`}
                  >
                    {PLAN_CTA_LABELS[plan.code] ?? `Pilih ${plan.name}`}
                  </Link>
                </article>
              ))}
            </div>

            <div className="callout">
              <h3>Mengapa Kami Memakai Sistem Kuota Kredit yang Jujur?</h3>
              <p>
                <strong>
                  Transparan sejak awal — tanpa janji &ldquo;unlimited&rdquo; yang membingungkan.
                </strong>{" "}
                Setiap proses merapikan dokumen dan analisis revisi AI membutuhkan biaya komputasi
                nyata. Daripada memasang harga mahal atau diam-diam membatasi akun Anda di belakang
                layar, kami memakai sistem kuota kredit yang jelas dan adil:
              </p>
              <ul>
                <li>
                  Anda selalu melihat <strong>sisa kredit</strong> dan{" "}
                  <strong>perkiraan pemakaian kredit</strong> sebelum menekan tombol proses.
                </li>
                <li>
                  Cari Jurnal Asli &amp; Daftar Pustaka:{" "}
                  <strong>{journalRule?.costCredits ?? 2} kredit</strong> per sesi pencarian.
                </li>
                <li>
                  Auto-Format .docx Pedoman Kampus:{" "}
                  <strong>{autoFormatRule?.costCredits ?? 5} kredit</strong> per naskah yang
                  dirapikan.
                </li>
                <li>
                  Lab Revisi Catatan Dosen &amp; Parafrase:{" "}
                  <strong>{revisionRule?.costCredits ?? 8} kredit</strong> per sesi analisis revisi.
                </li>
                <li>
                  Jika kuota kredit habis di tengah masa aktif,{" "}
                  <strong>seluruh naskah dan hasil unduhan lama Anda tetap aman</strong> dan tetap
                  bisa diunduh kembali.
                </li>
              </ul>
            </div>

            <div className="guarantee-bar">
              <span className="trust-item">
                Pembayaran aman via QRIS, GoPay, OVO, DANA, ShopeePay &amp; Transfer Bank
              </span>
              <span className="trust-item">
                Aktif otomatis dalam hitungan menit setelah bayar — tanpa kirim bukti ke admin
              </span>
              <span className="trust-item">
                Tidak ada pemotongan otomatis diam-diam untuk Paket Kepepet
              </span>
            </div>
          </div>
        </section>

        {/* 6 FAQ */}
        <section className="section section-alt" id="faq">
          <div className="container">
            <div className="eyebrow">Pertanyaan Umum</div>
            <h2 className="section-title">Enam Hal yang Paling Sering Ditanyakan Mahasiswa</h2>
            <p className="section-sub">
              Masih ragu soal etika akademik, pedoman kampus, atau pembayaran? Ini jawaban
              singkatnya.
            </p>
            <div className="faq-list">
              {FAQS.map((item) => (
                <details key={item.q} className="faq-item">
                  <summary>{item.q}</summary>
                  <p>{item.a}</p>
                </details>
              ))}
            </div>
          </div>
        </section>

        {/* CTA Penutup */}
        <section className="section container">
          <div className="cta-banner">
            <h2>Siap Beresin Urusan Format &amp; Revisi Hari Ini?</h2>
            <p>
              Mulai gratis sekarang, rasakan bedanya naskah rapi sesuai pedoman kampus tanpa stres
              begadang.
            </p>
            <Link href="/format" className="btn btn-white btn-lg">
              Coba Gratis Sekarang
            </Link>
            <div className="cta-note">
              Unggah naskah Word pertama Anda &bull; Bisa langsung coba tanpa bayar dulu
            </div>
          </div>
        </section>
      </main>

      <footer>
        <div className="container">
          <div>
            <strong>{brand.name}</strong> &mdash; {brand.ethicsBadge}. Hubungi kami:{" "}
            {brand.supportEmail}
          </div>
          <p className="footer-ethics">
            {brand.name} adalah alat bantu tata letak, pencarian literatur ilmiah, dan penyuntingan
            bahasa akademik untuk mahasiswa Indonesia. Kami tidak menyediakan jasa joki penulisan.
            Seluruh gagasan, data penelitian, dan tanggung jawab isi naskah sepenuhnya milik
            penulis. Platform ini bersifat independen dan tidak berafiliasi dengan perguruan tinggi
            mana pun.
          </p>
        </div>
      </footer>
    </>
  );
}
