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
