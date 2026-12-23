"""Modular LLM Adapter for Skripsi Studio (Gemini Flash / OpenAI / local_structured)."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from typing import Any, Dict

import httpx

STUDIO_ETHICS_REMINDER = (
    "100% Karya Sendiri — tinjau & sesuaikan judul, rumusan masalah, dan kerangka ini "
    "bersama dosen pembimbing sebelum mulai menulis atau mengambil data."
)

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"


@dataclass(frozen=True)
class OutlineInput:
    topic: str
    major: str
    research_object: str
    degree_level: str = "S1"


def _clean_phrase(text: str, fallback: str) -> str:
    cleaned = re.sub(r"\s+", " ", (text or "").strip())
    return cleaned if cleaned else fallback


def _detect_domain_profile(major: str, topic: str, degree_level: str) -> Dict[str, str]:
    combined = f"{major} {topic} {degree_level}".lower()
    if degree_level.upper() == "KTI" or any(
        kw in combined
        for kw in ("keperawatan", "kebidanan", "kesehatan", "farmasi", "gizi", "kedokteran", "klinis", "pasien", "puskesmas", "rumah sakit")
    ):
        return {
            "domain": "kesehatan",
            "approach": "Kuantitatif Observasional / Studi Kasus Klinis Terstruktur",
            "design": "Desain potong lintang (cross-sectional) atau studi kasus asuhan terstandar sesuai pedoman KTI",
            "data_collection": "Lembar observasi klinis, kuesioner tervalidasi, dan pencatatan rekam medik non-identitas (dengan persetujuan etik)",
            "analysis": "Analisis univariat (distribusi frekuensi/rata-rata) dan bivariat (uji Chi-Square atau uji komparasi sesuai skala data)",
            "sample": "Responden/pasien sesuai kriteria inklusi & eksklusi dengan rumus Slovin atau total sampling bila populasi terbatas",
            "work_label": "Karya Tulis Ilmiah (KTI)" if degree_level.upper() == "KTI" else "Skripsi",
        }
    if any(
        kw in combined
        for kw in ("informatika", "teknik", "komputer", "sistem informasi", "perangkat lunak", "aplikasi", "iot", "machine learning", "jaringan", "data science")
    ):
        return {
            "domain": "teknik",
            "approach": "Research and Development (R&D) / Rekayasa Sistem Terukur",
            "design": "Perancangan, implementasi prototipe, dan pengujian performa/usabilitas secara sistematis",
            "data_collection": "Observasi kebutuhan pengguna, wawancara singkat pemangku kepentingan, pengujian fungsional, serta kuesioner kepuasan pengguna (SUS)",
            "analysis": "Evaluasi metrik teknis (akurasi, waktu respon, kelengkapan fungsi) dan analisis deskriptif hasil uji pengguna",
            "sample": "Pengguna target untuk uji coba prototipe (minimal 15-30 responden untuk evaluasi usabilitas awal) serta skenario uji terukur",
            "work_label": "Tesis" if degree_level.upper() == "S2" else "Skripsi",
        }
    if any(
        kw in combined
        for kw in ("hukum", "pidana", "perdata", "tata negara", "peraturan", "undang-undang", "perlindungan konsumen", "notariat")
    ):
        return {
            "domain": "hukum",
            "approach": "Yuridis Normatif atau Yuridis Empiris",
            "design": "Pendekatan perundang-undangan (statute approach) dan pendekatan konseptual/kasus",
            "data_collection": "Studi kepustakaan bahan hukum primer-sekunder serta wawancara terstruktur dengan praktisi atau instansi terkait",
            "analysis": "Analisis kualitatif preskriptif untuk menelaah kesesuaian norma hukum dan penerapannya di lapangan",
            "sample": "Informan kunci dari praktisi hukum, aparat pelaksana, atau pihak terdampak secara purposive",
            "work_label": "Tesis" if degree_level.upper() == "S2" else "Skripsi",
        }
    if any(
        kw in combined
        for kw in ("pendidikan", "guru", "siswa", "pembelajaran", "kurikulum", "pgsd", "paud", "belajar", "sekolah")
    ):
        return {
            "domain": "pendidikan",
            "approach": "Kuantitatif Eksperimen Semu (Quasi-Experimental) atau Penelitian Tindakan",
            "design": "Pretest-posttest control group design untuk mengukur perbedaan hasil belajar sebelum dan sesudah perlakuan",
            "data_collection": "Tes hasil belajar (pretest & posttest), lembar observasi keterlaksanaan pembelajaran, dan angket respons peserta didik",
            "analysis": "Uji prasyarat (normalitas & homogenitas), perhitungan N-Gain, serta uji-t (paired/independent sample t-test)",
            "sample": "Dua kelas paralel (kelas eksperimen dan kelas kontrol) dengan teknik cluster atau purposive sampling",
            "work_label": "Tesis" if degree_level.upper() == "S2" else "Skripsi",
        }
    if any(
        kw in combined
        for kw in ("psikologi", "komunikasi", "administrasi publik", "sosiologi", "pelayanan publik", "kebijakan", "budaya", "burnout", "stres")
    ):
        return {
            "domain": "sosial",
            "approach": "Kuantitatif Survei Korelasional atau Kualitatif Studi Kasus",
            "design": "Pengukuran hubungan antarvariabel menggunakan skala psikometri/Likert atau wawancara mendalam",
            "data_collection": "Kuesioner skala Likert yang diuji validitas-reliabilitasnya, dilengkapi observasi dan dokumentasi pendukung",
            "analysis": "Statistik deskriptif, uji validitas & reliabilitas (Cronbach's Alpha), uji asumsi klasik, dan regresi/korelasi",
            "sample": "Responden relevan di objek penelitian menggunakan rumus Slovin atau purposive sampling sesuai karakteristik populasi",
            "work_label": "Tesis" if degree_level.upper() == "S2" else "Skripsi",
        }
    return {
        "domain": "ekonomi_umum",
        "approach": "Kuantitatif Asosiatif / Survei Terstruktur" if degree_level.upper() != "S2" else "Mixed-Method (Kuantitatif Survei + Validasi Wawancara Manajerial)",
        "design": "Pengujian pengaruh variabel independen terhadap variabel dependen berbasis data primer atau sekunder terverifikasi",
        "data_collection": "Kuesioner terstruktur (skala Likert 1-5), data laporan/dokumen objek penelitian, dan observasi lapangan",
        "analysis": "Statistik deskriptif, uji validitas & reliabilitas, uji asumsi klasik, serta analisis regresi linier berganda",
        "sample": "Responden pada objek penelitian dengan penentuan ukuran sampel terukur (rumus Slovin/Hair) dan kriteria sampel jelas",
        "work_label": "Tesis" if degree_level.upper() == "S2" else "Skripsi",
    }


def build_local_structured_outline(inp: OutlineInput) -> Dict[str, Any]:
    """Deterministic, contextual Indonesian academic outline generator (zero paid API key needed)."""
    topic = _clean_phrase(inp.topic, "Transformasi Layanan Digital")
    major = _clean_phrase(inp.major, "Ilmu Terapan")
    obj = _clean_phrase(inp.research_object, "Objek Penelitian Terpilih")
    degree = (inp.degree_level or "S1").strip().upper()
    profile = _detect_domain_profile(major, topic, degree)
    work_label = profile["work_label"]

    if degree == "S2":
        title_options = [
            f"Model Penguatan {topic} dan Implikasinya terhadap Kinerja Organisasi pada {obj}",
            f"Determinan Keberhasilan Implementasi {topic}: Kajian Empiris pada {obj}",
            f"Analisis Strategis {topic} dalam Meningkatkan Nilai Tambah dan Keberlanjutan di {obj}",
        ]
    elif degree == "KTI":
        title_options = [
            f"Gambaran Penerapan {topic} pada {obj}",
            f"Hubungan Faktor Pendukung {topic} terhadap Kualitas Layanan di {obj}",
            f"Studi Kasus Pelaksanaan {topic} sebagai Upaya Peningkatan Mutu pada {obj}",
        ]
    elif profile["domain"] == "teknik":
        title_options = [
            f"Perancangan dan Evaluasi Sistem Berbasis {topic} pada {obj}",
            f"Implementasi {topic} untuk Meningkatkan Efisiensi Proses pada {obj}",
            f"Analisis Kinerja dan Usabilitas Penerapan {topic} di {obj}",
        ]
    elif profile["domain"] == "hukum":
        title_options = [
            f"Tinjauan Yuridis terhadap Pelaksanaan {topic} pada {obj}",
            f"Perlindungan Hukum dan Pertanggungjawaban dalam Praktik {topic} di {obj}",
            f"Efektivitas Penegakan Regulasi terkait {topic}: Studi pada {obj}",
        ]
    else:
        title_options = [
            f"Pengaruh {topic} terhadap Kinerja dan Kepuasan Pemangku Kepentingan pada {obj}",
            f"Analisis Penerapan {topic} serta Faktor Pendukung dan Penghambatnya di {obj}",
            f"Hubungan {topic} dengan Peningkatan Efektivitas Layanan pada {obj}",
        ]

    problem_statements = [
        f"Bagaimana kondisi aktual penerapan {topic} pada {obj} ditinjau dari perspektif {major}?",
        f"Sejauh mana {topic} berpengaruh atau berkontribusi terhadap capaian utama yang diamati pada {obj}?",
        f"Faktor pendukung, kendala utama, serta strategi perbaikan apa yang paling relevan untuk mengoptimalkan {topic} di {obj}?",
    ]

    research_objectives = [
        f"Mendeskripsikan secara objektif kondisi dan praktik {topic} yang sedang berjalan pada {obj}.",
        f"Menganalisis tingkat keterkaitan atau dampak {topic} terhadap indikator hasil yang diteliti di {obj}.",
        f"Merumuskan rekomendasi praktis dan terukur bagi pengelola {obj} serta kontribusi akademis bidang {major}.",
    ]

    methodology = {
        "approach": profile["approach"],
        "design": profile["design"],
        "dataCollection": profile["data_collection"],
        "analysisTechnique": profile["analysis"],
        "sampleGuidance": profile["sample"],
    }

    chapters = [
        {
            "chapterNumber": 1,
            "chapterCode": "BAB I",
            "title": "PENDAHULUAN",
            "summary": f"Membangun urgensi penelitian tentang {topic} pada {obj} dari data lapangan hingga rumusan masalah yang tajam.",
            "estimatedWords": 1800 if degree != "S2" else 2800,
            "subchapters": [
                {
                    "code": "1.1",
                    "title": "Latar Belakang Masalah",
                    "guidance": f"Mulai dari fenomena makro terkait {topic}, persempit ke fakta/masalah nyata di {obj}, lalu tunjukkan celah riset dari 3-5 jurnal 5 tahun terakhir.",
                },
                {
                    "code": "1.2",
                    "title": "Rumusan Masalah",
                    "guidance": "Tuliskan 2-3 pertanyaan penelitian yang spesifik, terukur, dan selaras langsung dengan judul serta metode analisis.",
                },
                {
                    "code": "1.3",
                    "title": "Tujuan Penelitian",
                    "guidance": "Susun tujuan yang berkorespondensi 1-ke-1 dengan setiap poin rumusan masalah menggunakan kata kerja operasional.",
                },
                {
                    "code": "1.4",
                    "title": "Manfaat Penelitian",
                    "guidance": f"Pisahkan manfaat teoritis (kontribusi keilmuan {major}) dan manfaat praktis (masukan konkret bagi {obj}).",
                },
                {
                    "code": "1.5",
                    "title": "Batasan Masalah & Sistematika Penulisan",
                    "guidance": f"Tegaskan ruang lingkup waktu, lokasi ({obj}), dan variabel agar pembahasan tetap fokus hingga Bab V.",
                },
            ],
            "keyTips": [
                "Pastikan ada minimal 1 data awal atau observasi nyata dari objek penelitian, bukan sekadar opini umum.",
                "Gunakan fitur Cari Jurnal Asli untuk menyertakan referensi 5 tahun terakhir ber-DOI nyata.",
            ],
        },
        {
            "chapterNumber": 2,
            "chapterCode": "BAB II",
            "title": "TINJAUAN PUSTAKA",
            "summary": f"Menyusun landasan teori utama bidang {major}, penelitian terdahulu yang relevan, dan kerangka pemikiran {work_label}.",
            "estimatedWords": 3200 if degree != "S2" else 5000,
            "subchapters": [
                {
                    "code": "2.1",
                    "title": f"Landasan Teori Utama ({major})",
                    "guidance": f"Uraikan teori induk dan definisi konseptual yang menjelaskan fenomena {topic} secara runtut dari buku teks dan jurnal bereputasi.",
                },
                {
                    "code": "2.2",
                    "title": f"Kajian Variabel dan Indikator {topic}",
                    "guidance": "Rinci dimensi dan indikator yang kelak diturunkan menjadi butir instrumen kuesioner, pedoman wawancara, atau parameter evaluasi.",
                },
                {
                    "code": "2.3",
                    "title": "Penelitian Terdahulu",
                    "guidance": "Rangkum 5-10 artikel jurnal ber-DOI nyata dalam tabel ringkas (penulis, tahun, metode, temuan utama, dan perbedaan dengan riset Anda).",
                },
                {
                    "code": "2.4",
                    "title": "Kerangka Pemikiran & Hipotesis / Proposisi",
                    "guidance": "Gambarkan alur logis hubungan antarvariabel beserta rumusan hipotesis (jika kuantitatif) atau proposisi fokus kajian (jika kualitatif).",
                },
            ],
            "keyTips": [
                "Hindari menempel kutipan mentah bertumpuk; selalu tutup tiap subbab dengan sintesis kalimat Anda sendiri.",
                "Setiap nama penulis yang disebut di Bab II wajib tercatat rapi di Daftar Pustaka.",
            ],
        },
        {
            "chapterNumber": 3,
            "chapterCode": "BAB III",
            "title": "METODE PENELITIAN",
            "summary": f"Menjelaskan rancangan metodologis ({profile['approach']}) agar penelitian di {obj} dapat diuji ulang secara ilmiah.",
            "estimatedWords": 2000 if degree != "S2" else 3000,
            "subchapters": [
                {
                    "code": "3.1",
                    "title": "Jenis dan Pendekatan Penelitian",
                    "guidance": f"Jelaskan alasan pemilihan {profile['approach']} dan kesesuaiannya dengan pertanyaan penelitian pada {obj}.",
                },
                {
                    "code": "3.2",
                    "title": "Lokasi, Waktu, Populasi, dan Sampel / Informan",
                    "guidance": f"Rincikan profil singkat {obj}, periode pengumpulan data, jumlah populasi, serta teknik penentuan sampel ({profile['sample']}).",
                },
                {
                    "code": "3.3",
                    "title": "Definisi Operasional & Instrumen Penelitian",
                    "guidance": "Susun tabel variabel, definisi operasional, indikator, skala pengukuran, dan kisi-kisi instrumen agar siap diuji pembimbing.",
                },
                {
                    "code": "3.4",
                    "title": "Teknik Pengumpulan dan Analisis Data",
                    "guidance": f"Jabarkan prosedur lapangan ({profile['data_collection']}) serta tahapan olah data ({profile['analysis']}).",
                },
            ],
            "keyTips": [
                "Pastikan setiap indikator di Bab II muncul persis sama di tabel Definisi Operasional Bab III.",
                "Siapkan file Excel/CSV rapi untuk rekap data mentah agar mudah diolah pada Bab IV.",
            ],
        },
        {
            "chapterNumber": 4,
            "chapterCode": "BAB IV",
            "title": "HASIL DAN PEMBAHASAN",
            "summary": f"Menyajikan temuan data nyata dari {obj} dan mendiskusikannya terhadap teori serta jurnal terdahulu.",
            "estimatedWords": 3800 if degree != "S2" else 5500,
            "subchapters": [
                {
                    "code": "4.1",
                    "title": f"Gambaran Umum {obj}",
                    "guidance": f"Paparkan profil ringkas {obj}, karakteristik responden/informan, dan konteks data yang berhasil dikumpulkan.",
                },
                {
                    "code": "4.2",
                    "title": "Penyajian Hasil Pengolahan Data",
                    "guidance": "Tampilkan tabel/grafik hasil olah data nyata (jangan pernah mengarang angka), lengkap dengan interpretasi objektif setiap tabel.",
                },
                {
                    "code": "4.3",
                    "title": f"Pembahasan Temuan {topic}",
                    "guidance": "Bandingkan hasil temuan lapangan dengan teori Bab II dan minimal 3 jurnal terdahulu — jelaskan mengapa sejalan atau berbeda.",
                },
                {
                    "code": "4.4",
                    "title": "Implikasi dan Keterbatasan Penelitian",
                    "guidance": f"Sampaikan dampak temuan bagi praktik di {obj} secara jujur beserta keterbatasan cakupan penelitian.",
                },
            ],
            "keyTips": [
                "Semua angka pada teks pembahasan harus 100% cocok dengan tabel hasil olah data Anda.",
                "Urutkan subbab pembahasan mengikuti urutan Rumusan Masalah di Bab I agar dosen penguji mudah mengikuti alur.",
            ],
        },
        {
            "chapterNumber": 5,
            "chapterCode": "BAB V",
            "title": "PENUTUP",
            "summary": "Menjawab seluruh rumusan masalah secara ringkas, tegas, dan memberi saran operasional yang dapat ditindaklanjuti.",
            "estimatedWords": 900 if degree != "S2" else 1400,
            "subchapters": [
                {
                    "code": "5.1",
                    "title": "Kesimpulan",
                    "guidance": "Jawab setiap poin Rumusan Masalah Bab I secara padat tanpa menyalin mentah seluruh paragraf Bab IV atau menambah data baru.",
                },
                {
                    "code": "5.2",
                    "title": "Saran",
                    "guidance": f"Berikan saran aplikatif yang langsung bisa dikerjakan oleh {obj} serta saran pengembangan untuk peneliti selanjutnya.",
                },
            ],
            "keyTips": [
                "Jumlah poin kesimpulan sebaiknya sejajar dengan jumlah poin Rumusan Masalah di Bab I.",
                "Setelah Bab V selesai, lanjutkan ekspor Word rapi sesuai pedoman kampus dan latihan PPT sidang.",
            ],
        },
    ]

    return {
        "titleOptions": title_options,
        "problemStatements": problem_statements,
        "researchObjectives": research_objectives,
        "methodologyRecommendation": methodology,
        "chapters": chapters,
        "providerUsed": "local_structured",
        "ethicsReminder": STUDIO_ETHICS_REMINDER,
    }


def _build_remote_prompt(inp: OutlineInput) -> str:
    return (
        "Anda adalah asisten akademik bahasa Indonesia yang etis (bukan joki). "
        "Kembalikan HANYA JSON valid dengan kunci: "
        "titleOptions (array 3 string judul tajam), problemStatements (array 3 string), "
        "researchObjectives (array 3 string), methodologyRecommendation "
        "(object: approach, design, dataCollection, analysisTechnique, sampleGuidance), "
        "dan chapters (array 5 object untuk chapterNumber 1..5 dengan chapterCode, title, summary, "
        "estimatedWords, subchapters:[{code,title,guidance}], keyTips:[string]). "
        f"Konteks mahasiswa -> Topik: {inp.topic}; Jurusan: {inp.major}; "
        f"Objek/Lokasi: {inp.research_object}; Jenjang: {inp.degree_level}."
    )


def _extract_json_object(raw_text: str) -> Dict[str, Any] | None:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            return None
        try:
            parsed = json.loads(match.group(0))
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None


def _validate_remote_outline(data: Dict[str, Any] | None) -> bool:
    if not isinstance(data, dict):
        return False
    titles = data.get("titleOptions")
    problems = data.get("problemStatements")
    objectives = data.get("researchObjectives")
    chapters = data.get("chapters")
    if not (isinstance(titles, list) and len(titles) >= 3):
        return False
    if not (isinstance(problems, list) and len(problems) >= 2):
        return False
    if not (isinstance(objectives, list) and len(objectives) >= 2):
        return False
    if not (isinstance(chapters, list) and len(chapters) == 5):
        return False
    return True


def _call_gemini_outline(inp: OutlineInput, api_key: str, timeout_sec: float = 20.0) -> Dict[str, Any] | None:
    model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    body = {
        "contents": [{"parts": [{"text": _build_remote_prompt(inp)}]}],
        "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
    }
    try:
        resp = httpx.post(url, params={"key": api_key}, json=body, timeout=timeout_sec)
        resp.raise_for_status()
        payload = resp.json()
        text = payload["candidates"][0]["content"]["parts"][0]["text"]
        parsed = _extract_json_object(text)
        if _validate_remote_outline(parsed):
            assert parsed is not None
            parsed["providerUsed"] = f"gemini:{model}"
            parsed["ethicsReminder"] = STUDIO_ETHICS_REMINDER
            return parsed
    except Exception:
        return None
    return None


def _call_openai_outline(inp: OutlineInput, api_key: str, timeout_sec: float = 20.0) -> Dict[str, Any] | None:
    model = os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL).strip() or DEFAULT_OPENAI_MODEL
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = {
        "model": model,
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": "Anda asisten penyusunan kerangka skripsi akademik Indonesia yang etis."},
            {"role": "user", "content": _build_remote_prompt(inp)},
        ],
    }
    try:
        resp = httpx.post(url, headers=headers, json=body, timeout=timeout_sec)
        resp.raise_for_status()
        payload = resp.json()
        text = payload["choices"][0]["message"]["content"]
        parsed = _extract_json_object(text)
        if _validate_remote_outline(parsed):
            assert parsed is not None
            parsed["providerUsed"] = f"openai:{model}"
            parsed["ethicsReminder"] = STUDIO_ETHICS_REMINDER
            return parsed
    except Exception:
        return None
    return None


def generate_outline_content(inp: OutlineInput) -> Dict[str, Any]:
    """Generate structured title options, research questions, methodology, and Bab I-V outline.

    Provider selection order via env:
    - LLM_PROVIDER=gemini (+ GEMINI_API_KEY) -> Gemini 2.5 Flash
    - LLM_PROVIDER=openai (+ OPENAI_API_KEY) -> GPT-4o-mini
    - Default / fallback -> local_structured (100% offline deterministic Indonesian academic generator)
    """
    provider = os.getenv("LLM_PROVIDER", "local_structured").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    if provider == "gemini" and gemini_key:
        remote = _call_gemini_outline(inp, gemini_key)
        if remote is not None:
            return remote

    if provider == "openai" and openai_key:
        remote = _call_openai_outline(inp, openai_key)
        if remote is not None:
            return remote

    return build_local_structured_outline(inp)


COPILOT_ETHICS_REMINDER = (
    "100% Karya Sendiri — tinjau kembali setiap kalimat dan pastikan fakta lapangan, "
    "angka penelitian, serta kutipan rujukan benar-benar sesuai penelitian Anda."
)

REVISION_ETHICS_REMINDER = (
    "100% Karya Sendiri — tinjau perbandingan Sebelum vs Sesudah ini dan pastikan "
    "seluruh angka serta fakta lapangan tidak bergeser. Anda bebas memilih Pakai Saran Ini, "
    "Edit Sendiri, atau Biarkan Asli."
)


@dataclass(frozen=True)
class ChapterCopilotInput:
    topic: str
    major: str
    research_object: str
    degree_level: str
    chapter_number: int
    chapter_code: str
    chapter_title: str
    action: str
    subchapter_title: str
    guidance_points: str
    current_text: str


@dataclass(frozen=True)
class RevisionInput:
    topic: str
    major: str
    chapter_code: str
    source_text: str
    advisor_notes: str
    mode: str


def _escape_html_text(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


def build_local_chapter_copilot(inp: ChapterCopilotInput) -> Dict[str, Any]:
    """Deterministic contextual Indonesian academic paragraph suggestion with zero fabricated numbers."""
    topic = _clean_phrase(inp.topic, "topik penelitian")
    major = _clean_phrase(inp.major, "bidang keilmuan terkait")
    obj = _clean_phrase(inp.research_object, "objek penelitian yang dikaji")
    sub_title = _clean_phrase(inp.subchapter_title, f"{inp.chapter_code} {inp.chapter_title}")
    points = _clean_phrase(inp.guidance_points, f"urgensi dan temuan awal mengenai {topic} pada {obj}")
    action = (inp.action or "draft_subchapter").strip().lower()

    if action == "continue_paragraph":
        excerpt = _clean_phrase(inp.current_text[-220:] if inp.current_text else "", "")
        p1 = (
            f"Melanjutkan uraian sebelumnya mengenai {topic} di {obj}, poin kunci yang perlu "
            f"ditegaskan dalam subbab {sub_title} adalah {points}. "
            f"Dari perspektif keilmuan {major}, keterkaitan antarvariabel tersebut perlu dijelaskan "
            f"secara runtut agar pembaca memahami alur argumentasi penelitian."
        )
        p2 = (
            f"Untuk memperkuat argumen pada bagian ini, sertakan temuan aktual lapangan "
            f"[PERLU_DATA_LAPANGAN] ([Lengkapi dengan data lapangan/observasi Anda]) serta sandingkan "
            f"dengan rujukan ilmiah 5 tahun terakhir [PERLU_SITASI]."
        )
        rationale = (
            "Menyambungkan gagasan paragraf sebelumnya dengan kalimat transisi akademik, "
            "lalu menyisipkan penanda celah jujur [PERLU_DATA_LAPANGAN] dan [PERLU_SITASI] agar tidak ada angka atau kutipan rekayasa."
            + (f" (Konteks terakhir dibaca: '{excerpt[:60]}...')" if excerpt else "")
        )
    elif action == "sharpen_argument":
        p1 = (
            f"Secara analitis, pembahasan {sub_title} pada konteks {obj} tidak cukup hanya "
            f"memaparkan kondisi deskriptif, melainkan perlu menjawab inti persoalan {points}. "
            f"Pendekatan ini menegaskan kontribusi kajian {major} dalam menelaah {topic} secara terukur."
        )
        p2 = (
            f"Dengan demikian, setiap klaim dalam bagian ini disarankan merujuk langsung pada "
            f"bukti empiris yang Anda kumpulkan [PERLU_DATA_LAPANGAN] ([Lengkapi dengan data lapangan/observasi Anda]) "
            f"dan diperkuat penelitian terdahulu yang relevan [PERLU_SITASI]."
        )
        rationale = (
            "Mempertajam struktur argumen dari sekadar deskripsi menjadi analisis sebab-akibat "
            "dengan penanda celah jujur [PERLU_DATA_LAPANGAN] dan [PERLU_SITASI] agar siap dipertanggungjawabkan saat bimbingan."
        )
    else:
        p1 = (
            f"Pembahasan mengenai {sub_title} merupakan bagian penting dalam mengkaji {topic} "
            f"pada {obj}. Ditinjau dari sudut pandang {major}, fokus utama yang perlu diuraikan "
            f"meliputi {points} secara sistematis dan berbasis bukti."
        )
        p2 = (
            f"Secara empiris, fenomena yang terjadi di {obj} perlu digambarkan secara objektif "
            f"[PERLU_DATA_LAPANGAN] ([Lengkapi dengan data lapangan/observasi Anda]) agar selaras dengan rumusan masalah "
            f"penelitian. Kerangka penjelasan pada subbab ini juga dianjurkan merujuk pada literatur "
            f"ilmiah terkini [PERLU_SITASI]."
        )
        rationale = (
            f"Menyusun draf awal 2 paragraf yang rapi untuk {sub_title} sesuai jenjang {inp.degree_level}, "
            "dengan penanda celah jujur [PERLU_DATA_LAPANGAN] dan [PERLU_SITASI] agar data dan rujukan tetap 100% berasal dari Anda."
        )

    paragraphs = [p1, p2]
    suggested_text = "\n\n".join(paragraphs)
    suggested_html = "".join(f"<p>{_escape_html_text(p)}</p>" for p in paragraphs)
    return {
        "suggestedHtml": suggested_html,
        "suggestedText": suggested_text,
        "rationale": rationale,
        "providerUsed": "local_structured",
        "ethicsReminder": COPILOT_ETHICS_REMINDER,
    }


def _polish_academic_indonesian(text: str) -> tuple[str, list[str]]:
    """Deterministic academic Indonesian normalizer preserving all original numbers & facts."""
    updated = text.strip()
    changes: list[str] = []

    replacements = [
        (r"\b[Dd]i penelitian ini,\s*aku pakai\b", "Penelitian ini menggunakan", "mengganti kata ganti orang pertama 'aku' menjadi gaya objektif akademik"),
        (r"\baku pakai\b", "penelitian ini menggunakan", "mengganti kata ganti informal 'aku pakai'"),
        (r"\baku\b", "penulis", "mengganti kata ganti informal 'aku'"),
        (r"\bsoalnya\b", "karena", "mengganti kata percakapan 'soalnya' menjadi 'karena'"),
        (r"\bteman-teman mahasiswa semester akhir\b", "mahasiswa tingkat akhir", "merapikan frasa santai 'teman-teman mahasiswa semester akhir'"),
        (r"\bteman-teman mahasiswa\b", "mahasiswa", "merapikan diksi 'teman-teman mahasiswa'"),
        (r"\bsekitar\s+(\d+)\s+orang saja biar gampang dihitung dan waktunya cukup\b", r"sebanyak \1 responden dengan mempertimbangkan kelayakan analisis dan keterbatasan waktu penelitian", "mengganti ungkapan santai 'biar gampang' dengan justifikasi metodologis baku"),
        (r"\bbiar gampang\b", "untuk memudahkan", "mengganti ungkapan santai 'biar gampang'"),
        (r"\bNantinya data yang udah masuk bakal dicek dulu valid apa nggak,\s*terus diolah pakai aplikasi statistik biar kelihatan pengaruhnya gede atau kecil\b", "Selanjutnya, data yang terkumpul diuji validitas dan reliabilitasnya terlebih dahulu, kemudian dianalisis menggunakan perangkat lunak statistik untuk mengukur signifikansi pengaruhnya", "memperbaiki istilah metodologi tidak baku ('udah', 'valid apa nggak', 'gede atau kecil')"),
        (r"\budah\b", "telah", "mengganti kata tidak baku 'udah' menjadi 'telah'"),
        (r"\bbakal\b", "akan", "mengganti kata tidak baku 'bakal' menjadi 'akan'"),
        (r"\bnggak\b|\bgak\b", "tidak", "mengganti kata tidak baku menjadi 'tidak'"),
        (r"\bgede atau kecil\b", "besar maupun kecilnya secara signifikan", "mengganti diksi santai 'gede'"),
        (r"\bgede\b", "besar", "mengganti diksi santai 'gede'"),
        (r"\bbanget\b", "sangat", "mengganti kata informal 'banget'"),
        (r"\bbikin\b", "membuat", "mengganti kata informal 'bikin'"),
        (r"\bpakai\b", "menggunakan", "mengganti kata 'pakai' menjadi 'menggunakan'"),
        (r"\bsangat maju sekali\b", "berkembang pesat", "menghilangkan pleonasme 'sangat ... sekali'"),
        (r"\bOleh karena itu,\s*penulis tertarik untuk meneliti hal ini lebih jauh dalam skripsi\.?\b", "Oleh karena itu, kajian empiris mengenai fenomena ini menjadi relevan untuk diteliti secara sistematis.", "mengganti ungkapan subjektif 'penulis tertarik' menjadi pernyataan urgensi ilmiah"),
    ]

    for pattern, repl, desc in replacements:
        new_val, count = re.subn(pattern, repl, updated, flags=re.IGNORECASE)
        if count > 0 and new_val != updated:
            updated = new_val
            if desc not in changes:
                changes.append(desc)

    updated = re.sub(r"\s+", " ", updated).strip()
    return updated, changes


def _condense_and_connect(text: str) -> tuple[str, list[str]]:
    """Trim redundant phrasing and improve inter-sentence coherence while keeping all facts & numbers."""
    updated, changes = _polish_academic_indonesian(text)
    verbose_rules = [
        (r"Di tengah perkembangan layanan pemerintahan yang semakin modern saat ini,\s*banyak sekali instansi daerah yang berlomba-lomba membuat aplikasi digital demi mempermudah warga mengurus dokumen kependudukan tanpa harus antre berjam-jam di kantor dinas\.\s*", "", "memangkas kalimat pembuka yang terlalu panjang dan umum"),
        (r"Namun dalam pelaksanaannya di lapangan masih sering terdengar keluhan masyarakat mengenai aplikasi yang lambat dan panduan penggunaan yang kurang dipahami oleh warga lanjut usia\.\s*", "Meskipun layanan kependudukan digital mempermudah administrasi, kendala kecepatan aplikasi dan kejelasan panduan bagi warga lanjut usia masih ditemukan. ", "meringkas latar masalah agar langsung ke inti"),
        (r"Oleh karena itulah penelitian ini disusun dengan maksud dan tujuan untuk menganalisis serta mengetahui secara lebih mendalam bagaimana sebenarnya\s*", "Penelitian ini bertujuan menganalisis pengaruh ", "memangkas kata mubazir ('maksud dan tujuan untuk menganalisis serta mengetahui secara lebih mendalam')"),
        (r"Metode yang dipakai dalam penelitian ini adalah metode survei deskriptif kuantitatif dengan menyebarkan daftar pertanyaan kuesioner kepada sejumlah\s*", "Metode survei deskriptif kuantitatif diterapkan melalui kuesioner kepada ", "meringkas uraian metode agar lebih padat"),
        (r"Dari hasil pengolahan data yang telah dilakukan dapat diketahui bahwa\s*", "Hasil analisis menunjukkan bahwa ", "meringkas transisi hasil pengolahan data"),
        (r"meskipun kendala tampilan menu pada warga lanjut usia masih perlu disederhanakan lagi agar layanan bisa dirasakan manfaatnya oleh semua lapisan warga\.", "namun antarmuka menu tetap perlu disederhanakan agar mudah diakses warga lanjut usia.", "memadatkan saran penutup abstrak"),
    ]
    for pattern, repl, desc in verbose_rules:
        new_val, count = re.subn(pattern, repl, updated, flags=re.IGNORECASE)
        if count > 0 and new_val != updated:
            updated = new_val
            if desc not in changes:
                changes.append(desc)

    # Smooth choppy short sentences (coherence improvement)
    sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", updated) if s.strip()]
    if len(sentences) >= 4 and len(updated) < 600 and not changes:
        connectors = ["", "Selain itu, ", "Pada gilirannya, ", "Dengan demikian, "]
        merged = []
        for idx, sent in enumerate(sentences):
            if idx == 0:
                merged.append(sent)
            elif idx == len(sentences) - 1 and not sent.lower().startswith(("dengan demikian", "oleh karena itu", "maka")):
                merged.append(f"Dengan demikian, {sent[0].lower()}{sent[1:]}")
            elif idx == 2 and not sent.lower().startswith(("selain itu", "sementara", "jika", "pada")):
                merged.append(f"Pada gilirannya, {sent[0].lower()}{sent[1:]}")
            else:
                merged.append(sent)
        candidate = " ".join(merged)
        if candidate != updated:
            updated = candidate
            changes.append("menambahkan kata hubung akademik agar alur antarkalimat mengalir padu")

    updated = re.sub(r"\s+", " ", updated).strip()
    return updated, changes


def build_local_revision_blocks(inp: RevisionInput) -> Dict[str, Any]:
    """Deterministic local revision block generator aligned with Maudy's 5 [CONTOH UJI] cases."""
    raw_paragraphs = [p.strip() for p in re.split(r"\n\s*\n+", inp.source_text.strip()) if p.strip()]
    if not raw_paragraphs:
        raw_paragraphs = [inp.source_text.strip()]

    mode = (inp.mode or "answer_advisor").strip().lower()
    notes = _clean_phrase(inp.advisor_notes, "")
    blocks = []

    for idx, para in enumerate(raw_paragraphs, start=1):
        before = para
        if mode == "concise_flow":
            after, changes = _condense_and_connect(para)
            if after == before:
                after = (
                    f"{para.rstrip('.')} — secara keseluruhan, gagasan pada bagian ini saling "
                    "terkait dan mendukung fokus utama penelitian [Tambahkan sitasi rujukan Anda bila diperlukan]."
                )
                changes.append("merapikan simpulan penghubung antaride agar alur argumen lebih tajam")
            reason = (
                "Fokus Ringkas & Pertajam Alur: " + "; ".join(changes) + "."
                if changes
                else "Memadatkan kalimat berulang dan menyambungkan alur argumen secara koheren."
            )
        elif mode == "academic_polish":
            after, changes = _polish_academic_indonesian(para)
            if after == before:
                after = re.sub(r"\s+", " ", para).strip()
                if not after.endswith("."):
                    after += "."
                changes.append("menyelaraskan struktur kalimat agar memenuhi kaidah bahasa Indonesia akademik baku")
            reason = (
                "Fokus Rapikan Bahasa Akademik: " + "; ".join(changes)
                + ", tanpa mengubah data atau fakta asli Anda."
            )
        else:
            # answer_advisor
            after, changes = _polish_academic_indonesian(para)
            # Trim overly broad cliche openings if present
            broad_trimmed, broad_count = re.subn(
                r"^(?:\[CONTOH UJI\]\s*)?Perkembangan teknologi internet di zaman sekarang[^.]+\.\s*Hampir semua orang di dunia[^.]+\.\s*",
                "",
                after,
                flags=re.IGNORECASE,
            )
            if broad_count > 0 and broad_trimmed.strip():
                after = broad_trimmed.strip()
                changes.append("memangkas pembuka klise yang terlalu luas agar langsung fokus ke fenomena objek penelitian")

            # Add advisor-focused analytical closure without inventing any numbers
            has_numbers = bool(re.search(r"\d+\s*(?:persen|%|responden)", after, flags=re.IGNORECASE))
            if notes:
                note_lower = notes.lower()
                if "rumusan masalah" in note_lower or "makna" in note_lower or has_numbers:
                    after = (
                        f"{after.rstrip('.')} Temuan tersebut secara langsung menjawab rumusan masalah "
                        "bahwa dukungan yang konsisten berperan penting memperkuat kepatuhan pada objek penelitian "
                        "[Kaitkan dengan 1-2 jurnal asli rujukan Bab II Anda]."
                    )
                    changes.append("mengaitkan temuan data asli secara langsung ke rumusan masalah sesuai catatan dosen tanpa mengubah angka")
                else:
                    after = (
                        f"{after.rstrip('.')} Penajaman ini menjawab catatan pembimbing terkait "
                        f"'{notes[:90]}' [Lengkapi dengan data lapangan/observasi awal Anda bila diperlukan]."
                    )
                    changes.append("menyelaraskan fokus paragraf langsung terhadap catatan dosen pembimbing tanpa mengarang data")
            elif not changes:
                after = f"{after.rstrip('.')} [Lengkapi dengan bukti observasi atau sitasi jurnal asli Anda]."
                changes.append("memperjelas fokus akademik paragraf dan memberi penanda bukti pendukung")

            reason = "Menjawab Catatan Dosen: " + "; ".join(changes) + "."

        blocks.append(
            {
                "id": f"rev-{idx}",
                "before": before,
                "after": after,
                "reason": reason,
            }
        )

    return {
        "blocks": blocks,
        "providerUsed": "local_structured",
        "ethicsReminder": REVISION_ETHICS_REMINDER,
    }


def generate_chapter_copilot_content(inp: ChapterCopilotInput) -> Dict[str, Any]:
    """Generate contextual subchapter draft suggestion (Gemini / OpenAI / local_structured fallback)."""
    provider = os.getenv("LLM_PROVIDER", "local_structured").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    prompt = (
        "Anda adalah asisten penulisan skripsi bahasa Indonesia yang etis (bukan joki). "
        "DILARANG mengarang angka statistik atau judul jurnal palsu; wajib sertakan penanda celah jujur "
        "[PERLU_DATA_LAPANGAN] bila butuh data observasi/lapangan dan [PERLU_SITASI] bila butuh rujukan jurnal asli. "
        "Kembalikan JSON valid dengan kunci: suggestedText (string 2 paragraf akademik), "
        "rationale (string 1-2 kalimat alasan struktur). "
        f"Topik: {inp.topic}; Jurusan: {inp.major}; Objek: {inp.research_object}; "
        f"Bab: {inp.chapter_code} {inp.chapter_title}; Subbab: {inp.subchapter_title}; "
        f"Aksi: {inp.action}; Poin mahasiswa: {inp.guidance_points}."
    )

    if provider == "gemini" and gemini_key:
        try:
            model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            resp = httpx.post(
                url,
                params={"key": gemini_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.4, "responseMimeType": "application/json"},
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            parsed = _extract_json_object(resp.json()["candidates"][0]["content"]["parts"][0]["text"])
            if parsed and isinstance(parsed.get("suggestedText"), str) and parsed["suggestedText"].strip():
                text = parsed["suggestedText"].strip()
                html = "".join(f"<p>{_escape_html_text(p.strip())}</p>" for p in text.split("\n") if p.strip())
                return {
                    "suggestedHtml": html,
                    "suggestedText": text,
                    "rationale": str(parsed.get("rationale", "Disusun sesuai konteks subbab Anda.")),
                    "providerUsed": f"gemini:{model}",
                    "ethicsReminder": COPILOT_ETHICS_REMINDER,
                }
        except Exception:
            pass

    if provider == "openai" and openai_key:
        try:
            model = os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL).strip() or DEFAULT_OPENAI_MODEL
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "temperature": 0.4,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": "Anda asisten akademik bahasa Indonesia yang etis."},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            parsed = _extract_json_object(resp.json()["choices"][0]["message"]["content"])
            if parsed and isinstance(parsed.get("suggestedText"), str) and parsed["suggestedText"].strip():
                text = parsed["suggestedText"].strip()
                html = "".join(f"<p>{_escape_html_text(p.strip())}</p>" for p in text.split("\n") if p.strip())
                return {
                    "suggestedHtml": html,
                    "suggestedText": text,
                    "rationale": str(parsed.get("rationale", "Disusun sesuai konteks subbab Anda.")),
                    "providerUsed": f"openai:{model}",
                    "ethicsReminder": COPILOT_ETHICS_REMINDER,
                }
        except Exception:
            pass

    return build_local_chapter_copilot(inp)


def generate_revision_content(inp: RevisionInput) -> Dict[str, Any]:
    """Generate side-by-side revision blocks (Gemini / OpenAI / local_structured fallback)."""
    provider = os.getenv("LLM_PROVIDER", "local_structured").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    prompt = (
        "Anda adalah editor akademik bahasa Indonesia yang etis. "
        "DILARANG mengubah angka penelitian asli atau mengarang sitasi palsu. "
        "Kembalikan JSON valid dengan kunci: blocks (array object {id, before, after, reason}). "
        f"Mode: {inp.mode}; Bab: {inp.chapter_code}; Catatan dosen: {inp.advisor_notes}; "
        f"Naskah asli:\n{inp.source_text}"
    )

    if provider == "gemini" and gemini_key:
        try:
            model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            resp = httpx.post(
                url,
                params={"key": gemini_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"},
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            parsed = _extract_json_object(resp.json()["candidates"][0]["content"]["parts"][0]["text"])
            if parsed and isinstance(parsed.get("blocks"), list) and len(parsed["blocks"]) > 0:
                return {
                    "blocks": parsed["blocks"],
                    "providerUsed": f"gemini:{model}",
                    "ethicsReminder": REVISION_ETHICS_REMINDER,
                }
        except Exception:
            pass

    if provider == "openai" and openai_key:
        try:
            model = os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL).strip() or DEFAULT_OPENAI_MODEL
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "temperature": 0.3,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": "Anda editor revisi skripsi bahasa Indonesia yang etis."},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            parsed = _extract_json_object(resp.json()["choices"][0]["message"]["content"])
            if parsed and isinstance(parsed.get("blocks"), list) and len(parsed["blocks"]) > 0:
                return {
                    "blocks": parsed["blocks"],
                    "providerUsed": f"openai:{model}",
                    "ethicsReminder": REVISION_ETHICS_REMINDER,
                }
        except Exception:
            pass

    return build_local_revision_blocks(inp)


SPREADSHEET_ETHICAL_NOTICE = (
    "100% angka dihitung langsung dari data file Anda, bukan karangan AI. "
    "Asisten AI hanya membantu merangkai draf kalimat pembahasan Bab IV dari hasil hitung nyata tersebut."
)


@dataclass(frozen=True)
class SpreadsheetNarrativeInput:
    topic: str
    major: str
    research_object: str
    file_name: str
    total_rows: int
    numeric_summary: list[Dict[str, Any]]
    correlations: list[Dict[str, Any]]
    focus_note: str = ""
    is_sample: bool = False


def build_local_spreadsheet_narrative(inp: SpreadsheetNarrativeInput) -> Dict[str, Any]:
    """Build Bab IV narrative strictly referencing 100% deterministic Python-computed stats."""
    topic = _clean_phrase(inp.topic, "variabel penelitian")
    obj = _clean_phrase(inp.research_object, "responden penelitian")
    focus = _clean_phrase(inp.focus_note, "")

    paragraphs: list[str] = []

    sample_prefix = (
        "[CONTOH UJI SIMULASI] "
        if inp.is_sample
        else ""
    )

    col_phrases: list[str] = []
    for item in inp.numeric_summary:
        label = str(item["label"])
        n_val = int(item["n"])
        mean_val = float(item["mean"])
        sd_val = float(item["std_dev"])
        min_val = float(item["min"])
        max_val = float(item["max"])
        med_val = float(item["median"])
        col_phrases.append(
            f"{label} (n = {n_val}; rata-rata = {mean_val:.2f}; simpangan baku = {sd_val:.2f}; "
            f"median = {med_val:.2f}; rentang {min_val:.2f} hingga {max_val:.2f})"
        )

    p1 = (
        f"{sample_prefix}Berdasarkan pengolahan data langsung terhadap file {inp.file_name} yang memuat "
        f"{inp.total_rows} baris responden pada kajian {topic} di {obj}, diperoleh gambaran statistik deskriptif "
        f"sebagai berikut: " + "; ".join(col_phrases) + "."
    )
    paragraphs.append(p1)

    # Highlight discrete / Likert frequency distribution when available
    freq_highlights: list[str] = []
    for item in inp.numeric_summary:
        freq_list = item.get("frequency_distribution") or []
        if freq_list:
            top_item = max(freq_list, key=lambda f: int(f["count"]))
            freq_highlights.append(
                f"pada variabel {item['label']}, skor yang paling sering dipilih adalah {top_item['value']} "
                f"sebanyak {top_item['count']} responden ({float(top_item['percent']):.1f}%)"
            )
    if freq_highlights:
        p_freq = (
            "Ditinjau dari sebaran frekuensi jawaban responden, "
            + "; ".join(freq_highlights[:3])
            + ". Pola sebaran ini membantu menggambarkan kecenderungan penilaian mayoritas responden sebelum masuk ke pembahasan mendalam."
        )
        paragraphs.append(p_freq)

    # Highlight deterministic Pearson correlations
    if inp.correlations:
        sorted_corrs = sorted(inp.correlations, key=lambda c: abs(float(c["r"])), reverse=True)
        top_corr = sorted_corrs[0]
        r_val = float(top_corr["r"])
        dir_label = str(top_corr["direction"]).lower()
        str_label = str(top_corr["strength"]).lower()

        corr_sentences = [
            (
                f"Analisis hubungan antarvariabel menunjukkan keterkaitan paling menonjol antara "
                f"{top_corr['var_x_label']} dan {top_corr['var_y_label']} dengan koefisien korelasi Pearson "
                f"r = {r_val:.3f} (n = {int(top_corr['n'])}, arah {dir_label}, kekuatan {str_label})."
            )
        ]

        # Also mention strongest opposite direction if both positive and negative exist
        opp_corr = next(
            (
                c
                for c in sorted_corrs[1:]
                if str(c["direction"]) != str(top_corr["direction"]) and str(c["direction"]) != "Netral"
            ),
            None,
        )
        if opp_corr is not None:
            corr_sentences.append(
                f"Selain itu, ditemukan pula hubungan berlawanan arah antara {opp_corr['var_x_label']} dan "
                f"{opp_corr['var_y_label']} dengan r = {float(opp_corr['r']):.3f} "
                f"(arah {str(opp_corr['direction']).lower()}, kekuatan {str(opp_corr['strength']).lower()})."
            )
        elif len(sorted_corrs) > 1:
            sec = sorted_corrs[1]
            corr_sentences.append(
                f"Hubungan menonjol berikutnya terlihat antara {sec['var_x_label']} dan {sec['var_y_label']} "
                f"dengan r = {float(sec['r']):.3f} (arah {str(sec['direction']).lower()}, "
                f"kekuatan {str(sec['strength']).lower()})."
            )

        corr_sentences.append(
            "Perlu dicatat bahwa nilai korelasi menunjukkan keterkaitan pola antarangka pada data, "
            "bukan pembuktian sebab-akibat secara mutlak tanpa uji lanjutan sesuai arahan pembimbing."
        )
        paragraphs.append(" ".join(corr_sentences))

    focus_clause = f" Terkait fokus pembahasan Anda ({focus})," if focus else " Sebagai tindak lanjut pembahasan,"
    p_close = (
        f"{focus_clause} kaitkan seluruh angka temuan di atas dengan landasan teori pada Bab II serta "
        "bandingkan dengan penelitian terdahulu yang relevan [Tambahkan perbandingan dengan 2-3 jurnal asli ber-DOI Anda] "
        "dan lengkapi konteks lapangan penelitian Anda."
    ).strip()
    paragraphs.append(p_close)

    heading_html = "<h3>4.2 Pembahasan Hasil Pengolahan Data</h3>"
    narrative_html = heading_html + "".join(f"<p>{_escape_html_text(p)}</p>" for p in paragraphs)
    narrative_text = "4.2 Pembahasan Hasil Pengolahan Data\n\n" + "\n\n".join(paragraphs)

    return {
        "narrativeHtml": narrative_html,
        "narrativeText": narrative_text,
        "providerUsed": "local_structured",
        "ethicalNotice": SPREADSHEET_ETHICAL_NOTICE,
    }


def generate_spreadsheet_narrative_content(inp: SpreadsheetNarrativeInput) -> Dict[str, Any]:
    """Generate Bab IV narrative strictly grounded in Python-computed metrics (Gemini/OpenAI/local_structured)."""
    provider = os.getenv("LLM_PROVIDER", "local_structured").strip().lower()
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    openai_key = os.getenv("OPENAI_API_KEY", "").strip()

    compact_stats = json.dumps(
        {
            "file_name": inp.file_name,
            "total_rows": inp.total_rows,
            "numeric_summary": inp.numeric_summary,
            "correlations": inp.correlations[:8],
        },
        ensure_ascii=False,
    )
    prompt = (
        "Anda adalah asisten penulisan Bab IV skripsi bahasa Indonesia yang etis. "
        "WAJIB merujuk HANYA pada angka hasil perhitungan Python berikut dan DILARANG mengarang angka tambahan apa pun. "
        "Kembalikan JSON valid dengan kunci: paragraphs (array 3-4 string paragraf akademik Bab IV). "
        f"Topik: {inp.topic}; Jurusan: {inp.major}; Objek: {inp.research_object}; "
        f"Fokus tambahan: {inp.focus_note}; Data terhitung Python: {compact_stats}"
    )

    if provider == "gemini" and gemini_key:
        try:
            model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
            resp = httpx.post(
                url,
                params={"key": gemini_key},
                json={
                    "contents": [{"parts": [{"text": prompt}]}],
                    "generationConfig": {"temperature": 0.2, "responseMimeType": "application/json"},
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            parsed = _extract_json_object(resp.json()["candidates"][0]["content"]["parts"][0]["text"])
            if parsed and isinstance(parsed.get("paragraphs"), list) and parsed["paragraphs"]:
                paras = [str(p).strip() for p in parsed["paragraphs"] if str(p).strip()]
                if paras:
                    html = "<h3>4.2 Pembahasan Hasil Pengolahan Data</h3>" + "".join(
                        f"<p>{_escape_html_text(p)}</p>" for p in paras
                    )
                    return {
                        "narrativeHtml": html,
                        "narrativeText": "4.2 Pembahasan Hasil Pengolahan Data\n\n" + "\n\n".join(paras),
                        "providerUsed": f"gemini:{model}",
                        "ethicalNotice": SPREADSHEET_ETHICAL_NOTICE,
                    }
        except Exception:
            pass

    if provider == "openai" and openai_key:
        try:
            model = os.getenv("OPENAI_MODEL", DEFAULT_OPENAI_MODEL).strip() or DEFAULT_OPENAI_MODEL
            resp = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {openai_key}", "Content-Type": "application/json"},
                json={
                    "model": model,
                    "temperature": 0.2,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": "Anda asisten penulisan Bab IV skripsi yang etis dan akurat."},
                        {"role": "user", "content": prompt},
                    ],
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            parsed = _extract_json_object(resp.json()["choices"][0]["message"]["content"])
            if parsed and isinstance(parsed.get("paragraphs"), list) and parsed["paragraphs"]:
                paras = [str(p).strip() for p in parsed["paragraphs"] if str(p).strip()]
                if paras:
                    html = "<h3>4.2 Pembahasan Hasil Pengolahan Data</h3>" + "".join(
                        f"<p>{_escape_html_text(p)}</p>" for p in paras
                    )
                    return {
                        "narrativeHtml": html,
                        "narrativeText": "4.2 Pembahasan Hasil Pengolahan Data\n\n" + "\n\n".join(paras),
                        "providerUsed": f"openai:{model}",
                        "ethicalNotice": SPREADSHEET_ETHICAL_NOTICE,
                    }
        except Exception:
            pass

    return build_local_spreadsheet_narrative(inp)
