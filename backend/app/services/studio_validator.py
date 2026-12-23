"""Deterministic Skripsi readiness & quality validator (0 credits, NPP-validator pattern)."""

from __future__ import annotations

import re
from pathlib import Path
from typing import List, Set, Tuple

from app.db import get_connection
from app.schemas.models import (
    CampusProfilesConfig,
    ChapterWordStat,
    GapMarkerItem,
    ProjectDetailResponse,
    ProjectValidationResponse,
    StageValidationItem,
    ValidationCheckItem,
)
from app.services.studio_service import get_project_detail

# Honest anti-hallucination gap marker patterns
GAP_MARKER_REGEX = re.compile(
    r"\[(?:"
    r"PERLU_DATA_LAPANGAN|"
    r"PERLU_SITASI|"
    r"BELUM_TERSEDIA|"
    r"PERLU_NAMA_LOKASI|"
    r"PERLU_DATA|"
    r"PERLU\s+DATA\s+LAPANGAN|"
    r"PERLU\s+SITASI|"
    r"Lengkapi\s+dengan[^\]]+|"
    r"Tambahkan\s+[^\]]+|"
    r"Kaitkan\s+dengan[^\]]+"
    r")\]",
    flags=re.IGNORECASE,
)

# Parenthetical author-year citation matcher, e.g. (Santoso, 2024) or (Widodo & Putri, 2023)
IN_TEXT_CITATION_REGEX = re.compile(
    r"\(([A-Z][A-Za-zÀ-ÖØ-öø-ÿ\-']+(?:\s+(?:et\s+al\.|dkk\.|&\s+[A-Z][A-Za-zÀ-ÖØ-öø-ÿ\-']+))?),\s*((?:19|20)\d{2}[a-z]?)\)"
)

MIN_ADEQUATE_WORDS_PER_CHAPTER = 40

STATUS_LABEL_MAP = {
    "complete": "Selesai",
    "in_progress": "Sedang Dikerjakan",
    "attention": "Perlu Perhatian",
    "pending": "Belum Mulai",
}


def _strip_html(raw_html: str) -> str:
    text = re.sub(r"<[^>]+>", " ", raw_html or "")
    return re.sub(r"\s+", " ", text).strip()


def _gap_suggestion_for_marker(marker: str) -> str:
    upper = marker.upper()
    if "SITASI" in upper or "JURNAL" in upper or "KAITKAN" in upper:
        return "Buka Tahap 2 (Bank Pustaka) atau sisipkan kutipan jurnal asli untuk mengganti penanda ini."
    if "DATA" in upper or "OBSERVASI" in upper or "LAPANGAN" in upper:
        return "Isi dengan fakta observasi, hasil wawancara, atau hasil olah data asli penelitian Anda."
    if "LOKASI" in upper:
        return "Tuliskan nama lokasi atau objek penelitian aktual Anda."
    return "Lengkapi bagian bertanda ini dengan data atau penjelasan asli dari penelitian Anda sebelum cetak final."


def extract_gap_markers_from_chapters(project: ProjectDetailResponse) -> List[GapMarkerItem]:
    """Scan all chapters for honest gap markers that still need author completion."""
    markers: List[GapMarkerItem] = []
    seen: Set[Tuple[int, str, str]] = set()

    for ch in project.chapters:
        text = ch.contentText.strip() if ch.contentText.strip() else _strip_html(ch.contentHtml)
        if not text:
            continue
        for match in GAP_MARKER_REGEX.finditer(text):
            raw_marker = match.group(0).strip()
            start = max(0, match.start() - 45)
            end = min(len(text), match.end() + 45)
            excerpt = text[start:end].strip()
            if start > 0:
                excerpt = "..." + excerpt
            if end < len(text):
                excerpt = excerpt + "..."
            dedup_key = (ch.chapterNumber, raw_marker.lower(), excerpt[:40])
            if dedup_key in seen:
                continue
            seen.add(dedup_key)
            markers.append(
                GapMarkerItem(
                    chapterNumber=ch.chapterNumber,
                    chapterCode=ch.chapterCode,
                    marker=raw_marker,
                    excerpt=excerpt,
                    suggestion=_gap_suggestion_for_marker(raw_marker),
                )
            )
    return markers


def _build_reference_lookup_tokens(project: ProjectDetailResponse) -> List[Tuple[str, str]]:
    """Build searchable (author_text_lower, year_str) entries from saved Bank Pustaka."""
    entries: List[Tuple[str, str]] = []
    for ref in project.references:
        year_str = str(ref.year) if ref.year else ""
        combined_text = " ".join(
            [
                " ".join(ref.authors),
                ref.inTextApa7,
                ref.citationApa7,
                ref.citationHarvard,
                ref.citationIeee,
                ref.title,
            ]
        ).lower()
        entries.append((combined_text, year_str))
    return entries


def find_unmatched_citations(project: ProjectDetailResponse) -> List[str]:
    """Detect in-text author-year citations that have no matching entry in Bank Pustaka."""
    ref_entries = _build_reference_lookup_tokens(project)
    unmatched: List[str] = []
    seen: Set[str] = set()

    for ch in project.chapters:
        text = ch.contentText.strip() if ch.contentText.strip() else _strip_html(ch.contentHtml)
        if not text:
            continue
        for match in IN_TEXT_CITATION_REGEX.finditer(text):
            author_part = match.group(1).strip()
            year_part = match.group(2).strip()[:4]
            citation_label = f"({author_part}, {year_part})"
            if citation_label in seen:
                continue
            seen.add(citation_label)

            # First surname token
            first_surname = re.split(r"[\s,&]+", author_part)[0].lower()
            matched = False
            for combined_ref, ref_year in ref_entries:
                surname_hit = first_surname in combined_ref
                year_hit = (not ref_year) or (ref_year == year_part) or (year_part in combined_ref)
                if surname_hit and year_hit:
                    matched = True
                    break
            if not matched:
                unmatched.append(citation_label)

    return unmatched


def _get_project_document_flags(db_path: Path, project_id: str) -> Tuple[bool, bool]:
    """Check whether project already has spreadsheet dataset or exported .docx history."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT DISTINCT doc_type FROM documents WHERE project_id = ? AND status = 'ready'",
            (project_id,),
        ).fetchall()
    doc_types = {str(r["doc_type"]) for r in rows}
    return ("dataset_csv" in doc_types), ("formatted_docx" in doc_types)


def _readiness_label_for_score(score: int) -> str:
    if score >= 85:
        return "Siap Cetak"
    if score >= 65:
        return "Hampir Siap"
    if score >= 35:
        return "Perlu Dilengkapi"
    return "Belum Siap"


def _format_campus_display_name(campus_name: str, short_name: str) -> str:
    name = (campus_name or "").strip()
    short = (short_name or "").strip()
    if not short:
        return name
    if f"({short.lower()})" in name.lower():
        return name
    return f"{name} ({short})"


PLACEHOLDER_BRACKET_RE = re.compile(r"\[[^\]]{2,80}\]")


def _validate_front_matter(
    project: ProjectDetailResponse,
) -> Tuple[ValidationCheckItem, bool, List[str]]:
    """Check whether Cover (authorName, studentId) & Kata Pengantar are filled without placeholders."""
    fm = project.frontMatter
    author_val = (fm.authorName or "").strip()
    student_id_val = (fm.studentId or "").strip()
    kp_plain = _strip_html(fm.kataPengantarHtml or "")
    kp_words = len(re.findall(r"[A-Za-z0-9\u00C0-\u024F]+", kp_plain))

    has_author = bool(author_val) and not bool(PLACEHOLDER_BRACKET_RE.search(author_val))
    has_student_id = bool(student_id_val) and not bool(PLACEHOLDER_BRACKET_RE.search(student_id_val))
    has_kp_text = kp_words >= 15
    has_kp_placeholder = bool(PLACEHOLDER_BRACKET_RE.search(kp_plain))

    missing_fields: List[str] = []
    if not has_author:
        missing_fields.append("Nama Penulis (Cover)")
    if not has_student_id:
        missing_fields.append("NIM/NPM (Cover)")
    if not has_kp_text:
        missing_fields.append("Isi Kata Pengantar")
    elif has_kp_placeholder:
        missing_fields.append("Tanda placeholder [..] di Kata Pengantar")

    if not missing_fields:
        check = ValidationCheckItem(
            code="front_matter",
            title="Kelengkapan Cover (Sampul) & Kata Pengantar",
            status="pass",
            statusLabel="Lengkap",
            message=(
                f"Halaman Cover atas nama {author_val} (NIM {student_id_val}) dan Kata Pengantar "
                f"({kp_words} kata) sudah terisi rapi siap cetak."
            ),
            actionHint="Anda tetap bisa meninjau ulang Cover, Kata Pengantar, atau Daftar Isi di Tahap 4.",
            targetStage=4,
        )
        return check, True, []

    if not has_author and not has_student_id:
        check = ValidationCheckItem(
            code="front_matter",
            title="Kelengkapan Cover (Sampul) & Kata Pengantar",
            status="missing",
            statusLabel="Belum Lengkap",
            message=(
                "Nama Penulis dan NIM/NPM pada halaman Cover (Sampul) belum diisi (masih kosong/placeholder). "
                "Lengkapi agar halaman sampul dan tanda tangan Kata Pengantar pada file Word tidak kosong."
            ),
            actionHint="Buka Tahap 4 lalu pilih bagian Cover (Sampul) dan Kata Pengantar untuk melengkapinya (gratis).",
            targetStage=4,
        )
        return check, False, missing_fields

    check = ValidationCheckItem(
        code="front_matter",
        title="Kelengkapan Cover (Sampul) & Kata Pengantar",
        status="warn",
        statusLabel="Perlu Dicek",
        message="Bagian awal yang masih perlu dilengkapi sebelum cetak: " + ", ".join(missing_fields) + ".",
        actionHint="Buka Tahap 4 lalu pilih bagian Cover (Sampul) atau Kata Pengantar untuk menyempurnakannya (gratis).",
        targetStage=4,
    )
    return check, False, missing_fields


def validate_studio_project(
    db_path: Path,
    campus_config: CampusProfilesConfig,
    user_id: str,
    project_id: str,
) -> ProjectValidationResponse:
    """Run deterministic 5-point readiness & quality audit for a Studio project (0 credits)."""
    project = get_project_detail(db_path, user_id, project_id)
    has_spreadsheet_doc, has_exported_docx = _get_project_document_flags(db_path, project_id)

    checks: List[ValidationCheckItem] = []
    score = 0

    # --- 1. Identitas Proyek & Kerangka Bab I-V (max 20 poin) ---
    has_identity = bool(project.title.strip() and project.topic.strip() and project.major.strip())
    has_problems = len(project.outlineMeta.problemStatements) > 0
    chapters_with_outline = sum(
        1 for ch in project.chapters if len(ch.outline.subchapters) > 0 or bool(ch.outline.summary.strip())
    )
    has_full_outline = project.hasOutline and has_problems and chapters_with_outline >= 5

    if has_identity and has_full_outline:
        score += 20
        checks.append(
            ValidationCheckItem(
                code="identity_outline",
                title="Identitas Proyek & Kerangka Bab I–V",
                status="pass",
                statusLabel="Lengkap",
                message=(
                    f"Judul, topik, jurusan ({project.major}), {len(project.outlineMeta.problemStatements)} "
                    "rumusan masalah, dan peta 5 bab sudah tersusun rapi."
                ),
                actionHint="Anda tetap dapat menyunting judul atau kerangka kapan saja di Tahap 1.",
                targetStage=1,
            )
        )
    elif has_identity:
        score += 10
        checks.append(
            ValidationCheckItem(
                code="identity_outline",
                title="Identitas Proyek & Kerangka Bab I–V",
                status="warn",
                statusLabel="Perlu Dicek",
                message="Identitas dasar proyek sudah ada, tetapi kerangka Bab I–V dan rumusan masalah belum lengkap.",
                actionHint="Buka Tahap 1 lalu susun kerangka Bab I–V agar panduan subbab tiap bab siap dipakai.",
                targetStage=1,
            )
        )
    else:
        checks.append(
            ValidationCheckItem(
                code="identity_outline",
                title="Identitas Proyek & Kerangka Bab I–V",
                status="missing",
                statusLabel="Belum Lengkap",
                message="Judul, topik, atau jurusan proyek belum diisi lengkap.",
                actionHint="Lengkapi identitas penelitian Anda di Tahap 1 terlebih dahulu.",
                targetStage=1,
            )
        )

    # --- 2. Status Konten per Bab I-V (max 30 poin) ---
    chapter_stats: List[ChapterWordStat] = []
    adequate_chapters = 0
    short_chapters = 0
    empty_chapters: List[str] = []
    short_chapter_codes: List[str] = []

    for ch in project.chapters:
        wc = ch.wordCount
        if wc == 0:
            assessment = "empty"
            empty_chapters.append(ch.chapterCode)
        elif wc < MIN_ADEQUATE_WORDS_PER_CHAPTER:
            assessment = "short"
            short_chapters += 1
            short_chapter_codes.append(ch.chapterCode)
        else:
            assessment = "adequate"
            adequate_chapters += 1

        chapter_stats.append(
            ChapterWordStat(
                chapterNumber=ch.chapterNumber,
                chapterCode=ch.chapterCode,
                title=ch.title,
                wordCount=wc,
                status=ch.status,
                assessment=assessment,
            )
        )

    chapter_points = min(30, adequate_chapters * 6 + short_chapters * 3)
    score += chapter_points
    filled_chapters = adequate_chapters + short_chapters

    if adequate_chapters == 5:
        checks.append(
            ValidationCheckItem(
                code="chapters_content",
                title="Kelengkapan Isi Bab I sampai Bab V",
                status="pass",
                statusLabel="Lengkap",
                message=f"Seluruh 5 bab sudah terisi naskah dengan total {project.wordCount:,} kata.".replace(",", "."),
                actionHint="Tinjau keselarasan Rumusan Masalah di Bab I dengan Kesimpulan di Bab V.",
                targetStage=4,
            )
        )
    elif filled_chapters > 0:
        detail_parts = []
        if empty_chapters:
            detail_parts.append(f"masih kosong: {', '.join(empty_chapters)}")
        if short_chapter_codes:
            detail_parts.append(f"masih terlalu singkat: {', '.join(short_chapter_codes)}")
        checks.append(
            ValidationCheckItem(
                code="chapters_content",
                title="Kelengkapan Isi Bab I sampai Bab V",
                status="warn",
                statusLabel="Perlu Dicek",
                message=(
                    f"Baru {filled_chapters} dari 5 bab yang mulai terisi ({project.wordCount} kata); "
                    + "; ".join(detail_parts)
                    + "."
                ),
                actionHint="Buka Tahap 4 untuk melanjutkan penulisan bab yang masih kosong atau terlalu singkat.",
                targetStage=4,
            )
        )
    else:
        checks.append(
            ValidationCheckItem(
                code="chapters_content",
                title="Kelengkapan Isi Bab I sampai Bab V",
                status="missing",
                statusLabel="Belum Lengkap",
                message="Belum ada isi naskah yang ditulis di Bab I sampai Bab V.",
                actionHint="Buka Tahap 4 untuk mulai mengetik, impor file Word lama, atau pakai Bantu Tulis.",
                targetStage=4,
            )
        )

    # --- 3. Bank Pustaka & Kecocokan Sitasi (max 20 poin) ---
    ref_count = len(project.references)
    unmatched_citations = find_unmatched_citations(project)

    if ref_count >= 3 and not unmatched_citations:
        score += 20
        checks.append(
            ValidationCheckItem(
                code="references_citations",
                title="Bank Pustaka & Kecocokan Sitasi",
                status="pass",
                statusLabel="Lengkap",
                message=(
                    f"{ref_count} jurnal ilmiah asli sudah tersimpan di Daftar Pustaka dan seluruh kutipan "
                    "di naskah cocok dengan daftar referensi."
                ),
                actionHint="Pastikan Anda sudah membaca abstrak tiap jurnal sebelum bimbingan.",
                targetStage=2,
            )
        )
    elif ref_count > 0:
        ref_points = 14 if ref_count >= 3 else 10
        if unmatched_citations:
            ref_points = max(6, ref_points - 4)
        score += ref_points
        issues = []
        if ref_count < 3:
            issues.append(f"baru tersimpan {ref_count} jurnal asli (anjuran minimal 3 jurnal)")
        if unmatched_citations:
            issues.append(
                f"ada {len(unmatched_citations)} kutipan di naskah yang belum masuk Daftar Pustaka "
                f"({', '.join(unmatched_citations[:3])})"
            )
        checks.append(
            ValidationCheckItem(
                code="references_citations",
                title="Bank Pustaka & Kecocokan Sitasi",
                status="warn",
                statusLabel="Perlu Dicek",
                message="Perlu dilengkapi: " + "; ".join(issues) + ".",
                actionHint="Buka Tahap 2 untuk menambah jurnal ilmiah asli agar seluruh kutipan punya pasangan di Daftar Pustaka.",
                targetStage=2,
            )
        )
    else:
        msg = "Belum ada jurnal ilmiah asli tersimpan di Bank Pustaka proyek."
        if unmatched_citations:
            msg += f" Terdeteksi {len(unmatched_citations)} kutipan di naskah ({', '.join(unmatched_citations[:3])}) yang belum punya pasangan referensi."
        checks.append(
            ValidationCheckItem(
                code="references_citations",
                title="Bank Pustaka & Kecocokan Sitasi",
                status="missing",
                statusLabel="Belum Lengkap",
                message=msg,
                actionHint="Buka Tahap 2 untuk mencari dan menyimpan minimal 3 jurnal ilmiah asli.",
                targetStage=2,
            )
        )

    # --- 4. Data Bab IV & Penanda Celah Jujur (max 20 poin) ---
    gap_markers = extract_gap_markers_from_chapters(project)
    bab4 = next((c for c in project.chapters if c.chapterNumber == 4), None)
    bab4_has_table = bool(bab4 and "<table" in (bab4.contentHtml or "").lower())
    bab4_has_data_content = has_spreadsheet_doc or bab4_has_table or bool(
        bab4 and bab4.wordCount >= MIN_ADEQUATE_WORDS_PER_CHAPTER
    )

    if bab4_has_data_content and not gap_markers:
        score += 20
        data_note = (
            "Bab IV sudah memuat tabel/hasil olah data nyata"
            if (has_spreadsheet_doc or bab4_has_table)
            else "Bab IV sudah terisi pembahasan"
        )
        checks.append(
            ValidationCheckItem(
                code="data_and_gaps",
                title="Data Bab IV & Penanda Celah Jujur",
                status="pass",
                statusLabel="Lengkap",
                message=f"{data_note} dan tidak ada penanda celah [PERLU_DATA_LAPANGAN] atau [PERLU_SITASI] yang tertinggal.",
                actionHint="Periksa kembali kecocokan angka pada tabel dan kalimat pembahasan Bab IV.",
                targetStage=3,
            )
        )
    elif bab4_has_data_content or gap_markers:
        pts = 12 if bab4_has_data_content else 6
        if gap_markers:
            pts = max(4, pts - min(6, len(gap_markers) * 2))
        score += pts
        notes = []
        if not (has_spreadsheet_doc or bab4_has_table):
            notes.append("Bab IV belum memuat tabel atau hasil olah data spreadsheet")
        if gap_markers:
            notes.append(
                f"masih ada {len(gap_markers)} penanda celah jujur (seperti {gap_markers[0].marker}) yang perlu diisi data atau kutipan asli Anda"
            )
        checks.append(
            ValidationCheckItem(
                code="data_and_gaps",
                title="Data Bab IV & Penanda Celah Jujur",
                status="warn",
                statusLabel="Perlu Dicek",
                message="Perlu perhatian: " + "; ".join(notes) + ".",
                actionHint=(
                    "Lengkapi penanda celah di Tahap 4 atau olah file Excel/CSV penelitian Anda di Tahap 3."
                    if gap_markers
                    else "Buka Tahap 3 untuk mengolah file Excel/CSV atau lengkapi temuan Bab IV di Tahap 4."
                ),
                targetStage=4 if gap_markers else 3,
            )
        )
    else:
        checks.append(
            ValidationCheckItem(
                code="data_and_gaps",
                title="Data Bab IV & Penanda Celah Jujur",
                status="missing",
                statusLabel="Belum Lengkap",
                message="Bab IV belum memiliki hasil pengolahan data maupun tabel temuan penelitian.",
                actionHint="Buka Tahap 3 untuk mengunggah file Excel/CSV atau tulis hasil temuan kualitatif Anda di Bab IV.",
                targetStage=3,
            )
        )

    # --- 5. Kesiapan Cetak Word Rapi Kampus (max 10 poin) ---
    campus_match = next(
        (c for c in campus_config.campuses if c.code.lower() == (project.campusCode or "").lower()),
        None,
    )
    if campus_match and project.citationStyle in {"APA7", "IEEE", "HARVARD", "CHICAGO"}:
        score += 10
        campus_display = _format_campus_display_name(campus_match.campusName, campus_match.shortName)
        checks.append(
            ValidationCheckItem(
                code="export_readiness",
                title="Kesiapan Format Cetak Word Kampus",
                status="pass",
                statusLabel="Lengkap",
                message=(
                    f"Siap dirakit mengikuti pedoman {campus_display} "
                    f"dengan gaya daftar pustaka {project.citationStyle} (Cover, Kata Pengantar, Daftar Isi, Bab I–V Penutup, & Daftar Pustaka)."
                ),
                actionHint="Klik tombol Unduh Word Rapi Kampus (.docx) di Tahap 5 bila Anda sudah siap mencetak.",
                targetStage=5,
            )
        )
    else:
        score += 5
        checks.append(
            ValidationCheckItem(
                code="export_readiness",
                title="Kesiapan Format Cetak Word Kampus",
                status="warn",
                statusLabel="Perlu Dicek",
                message="Pedoman kampus khusus belum terdeteksi; dokumen akan memakai format standar akademik rapi.",
                actionHint="Anda bisa memilih pedoman kampus di Tahap 1 sebelum merakit Word final.",
                targetStage=1,
            )
        )

    score = max(0, min(100, score))
    readiness_label = _readiness_label_for_score(score)

    # --- Compute Automatic Status for the 5 NPP-Style Stages ---
    # Stage 1: Judul & Kerangka
    if has_identity and has_full_outline:
        st1_status = "complete"
        st1_metric = f"{len(project.outlineMeta.titleOptions)} opsi judul • Kerangka Bab I–V siap"
    elif has_identity:
        st1_status = "in_progress"
        st1_metric = "Identitas tersimpan • Kerangka belum disusun"
    else:
        st1_status = "pending"
        st1_metric = "Belum dilengkapi"

    # Stage 2: Bank Pustaka (Jurnal Asli)
    if ref_count >= 3 and not unmatched_citations:
        st2_status = "complete"
        st2_metric = f"{ref_count} jurnal asli terverifikasi"
    elif unmatched_citations:
        st2_status = "attention"
        st2_metric = f"{ref_count} jurnal • {len(unmatched_citations)} sitasi belum cocok"
    elif ref_count > 0:
        st2_status = "in_progress"
        st2_metric = f"{ref_count} jurnal asli (anjuran min. 3)"
    else:
        st2_status = "pending"
        st2_metric = "Belum ada jurnal tersimpan"

    # Stage 3: Data & Analisis Bab IV
    if has_spreadsheet_doc or bab4_has_table:
        st3_status = "complete"
        st3_metric = "Data/tabel Bab IV siap dibahas"
    elif bab4 and bab4.wordCount > 0:
        st3_status = "in_progress"
        st3_metric = f"Bab IV {bab4.wordCount} kata • Tanpa tabel data"
    else:
        st3_status = "pending"
        st3_metric = "Belum olah Excel/CSV (opsional)"

    # Stage 4: Susun & Tinjau Draf Bab I-V
    if adequate_chapters == 5 and not gap_markers:
        st4_status = "complete"
        st4_metric = f"5/5 bab terisi • {project.wordCount} kata"
    elif filled_chapters > 0 and (gap_markers or short_chapters > 0):
        st4_status = "attention"
        st4_metric = (
            f"{filled_chapters}/5 bab • {len(gap_markers)} celah perlu dicek"
            if gap_markers
            else f"{filled_chapters}/5 bab • {project.wordCount} kata"
        )
    elif filled_chapters > 0:
        st4_status = "in_progress"
        st4_metric = f"{filled_chapters}/5 bab • {project.wordCount} kata"
    else:
        st4_status = "pending"
        st4_metric = "0/5 bab ditulis"

    # Stage 5: Cek Mutu & Cetak Final
    if has_exported_docx and score >= 85:
        st5_status = "complete"
        st5_metric = f"Skor {score}/100 • Word final pernah dirakit"
    elif score >= 65 and not gap_markers:
        st5_status = "in_progress"
        st5_metric = f"Skor {score}/100 • {readiness_label}"
    elif filled_chapters > 0 or ref_count > 0:
        st5_status = "attention"
        st5_metric = f"Skor {score}/100 • {readiness_label}"
    else:
        st5_status = "pending"
        st5_metric = f"Skor {score}/100 • Belum siap cetak"

    stages = [
        StageValidationItem(
            stageNumber=1,
            stageKey="ide_judul",
            title="Judul & Kerangka",
            status=st1_status,
            statusLabel=STATUS_LABEL_MAP[st1_status],
            metric=st1_metric,
        ),
        StageValidationItem(
            stageNumber=2,
            stageKey="bank_pustaka",
            title="Bank Pustaka",
            status=st2_status,
            statusLabel=STATUS_LABEL_MAP[st2_status],
            metric=st2_metric,
        ),
        StageValidationItem(
            stageNumber=3,
            stageKey="data_bab4",
            title="Data & Analisis Bab IV",
            status=st3_status,
            statusLabel=STATUS_LABEL_MAP[st3_status],
            metric=st3_metric,
        ),
        StageValidationItem(
            stageNumber=4,
            stageKey="draf_bab",
            title="Susun & Tinjau Draf",
            status=st4_status,
            statusLabel=STATUS_LABEL_MAP[st4_status],
            metric=st4_metric,
        ),
        StageValidationItem(
            stageNumber=5,
            stageKey="review_cetak",
            title="Cek Mutu & Cetak Final",
            status=st5_status,
            statusLabel=STATUS_LABEL_MAP[st5_status],
            metric=st5_metric,
        ),
    ]

    passed_count = sum(1 for c in checks if c.status == "pass")
    if score >= 85:
        summary = (
            f"Naskah Anda dinilai {readiness_label} ({score}/100, {passed_count}/5 syarat mutu lengkap). "
            "Anda sudah bisa merakit dan mengunduh file Word rapi kampus (.docx)."
        )
    elif score >= 65:
        summary = (
            f"Naskah Anda {readiness_label} ({score}/100, {passed_count}/5 syarat mutu lengkap). "
            "Tinjau beberapa catatan perhatian di bawah agar dokumen makin mantap saat bimbingan atau cetak final."
        )
    else:
        summary = (
            f"Status kesiapan saat ini {readiness_label} ({score}/100, {passed_count}/5 syarat mutu lengkap). "
            "Ikuti tombol pintas per tahap di bawah untuk melengkapi kerangka, jurnal asli, atau isi bab yang masih kosong."
        )

    front_matter_check, front_matter_ready, front_matter_missing = _validate_front_matter(project)

    return ProjectValidationResponse(
        project_id=project.id,
        readiness_score=score,
        readiness_label=readiness_label,
        credits_debited=0,
        stages=stages,
        checks=checks,
        front_matter_check=front_matter_check,
        front_matter_ready=front_matter_ready,
        front_matter_missing_fields=front_matter_missing,
        gap_markers=gap_markers,
        chapter_stats=chapter_stats,
        unmatched_citations=unmatched_citations,
        has_spreadsheet_data=has_spreadsheet_doc or bab4_has_table,
        has_exported_docx=has_exported_docx,
        summary=summary,
    )
