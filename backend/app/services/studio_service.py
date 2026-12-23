"""Skripsi Studio project, chapter, outline, and reference persistence service."""

from __future__ import annotations

import html as html_lib
import io
import json
import re
import uuid
from pathlib import Path

from docx import Document as DocxDocument
from typing import Any, Dict, List, Optional, Tuple

from app.db import get_connection, utc_now_iso
from app.schemas.models import (
    BrandConfig,
    CampusProfilesConfig,
    ChapterCopilotRequest,
    ChapterCopilotResponse,
    ChapterImportDocxResponse,
    ChapterOutlineData,
    ChapterReviseRequest,
    ChapterReviseResponse,
    ChapterUpdateRequest,
    ChapterUpdateResponse,
    FrontMatterData,
    MethodologyRecommendation,
    OutlineGenerateRequest,
    OutlineGenerateResponse,
    OutlineMeta,
    ProjectChapterResponse,
    ProjectCreateRequest,
    ProjectDetailResponse,
    ProjectReferenceCreateRequest,
    ProjectReferenceResponse,
    ProjectSummaryResponse,
    ProjectUpdateRequest,
    ReferenceDeleteResponse,
    ReferenceSaveResponse,
    RevisionBlock,
    SpreadsheetAnalyzeResponse,
)
from app.services.credit_service import DebitReceipt, consume_user_credits, get_feature_rule
from app.services.docx_formatter import (
    FormattedDocxResult,
    InvalidProfileError,
    build_studio_project_docx,
    resolve_format_profile,
)
from app.services.journal_service import normalize_doi
from app.services.llm_adapter import (
    STUDIO_ETHICS_REMINDER,
    OutlineInput,
    ChapterCopilotInput,
    RevisionInput,
    generate_chapter_copilot_content,
    generate_outline_content,
    generate_revision_content,
)
from app.services.spreadsheet_service import (
    SpreadsheetValidationError,
    compute_deterministic_analysis,
    generate_bab4_narrative_from_stats,
    load_and_validate_spreadsheet,
)

DEFAULT_CHAPTERS: Tuple[Tuple[int, str, str], ...] = (
    (1, "BAB I", "PENDAHULUAN"),
    (2, "BAB II", "TINJAUAN PUSTAKA"),
    (3, "BAB III", "METODE PENELITIAN"),
    (4, "BAB IV", "HASIL DAN PEMBAHASAN"),
    (5, "BAB V", "PENUTUP"),
)

CAMPUS_DEFAULT_METADATA: Dict[str, Tuple[str, str]] = {
    "ui": ("Universitas Indonesia", "Depok"),
    "ugm": ("Universitas Gadjah Mada", "Yogyakarta"),
    "itb": ("Institut Teknologi Bandung", "Bandung"),
    "ipb": ("IPB University", "Bogor"),
    "unair": ("Universitas Airlangga", "Surabaya"),
    "undip": ("Universitas Diponegoro", "Semarang"),
    "ub": ("Universitas Brawijaya", "Malang"),
    "unpad": ("Universitas Padjadjaran", "Bandung"),
    "its": ("Institut Teknologi Sepuluh Nopember", "Surabaya"),
    "ut": ("Universitas Terbuka", "Tangerang Selatan"),
}

DEFAULT_FRONT_MATTER_YEAR = "2026"

VALID_DEGREE_LEVELS = {"D3", "D4", "S1", "S2", "S3", "KTI"}
VALID_CITATION_STYLES = {"APA7", "IEEE", "HARVARD", "CHICAGO"}
VALID_PROJECT_STATUSES = {"draft", "formatting", "revising", "ready_defense", "completed"}
VALID_CHAPTER_STATUSES = {"not_started", "outlined", "drafting", "revised", "completed"}

CHAPTER_STATUS_WEIGHT: Dict[str, int] = {
    "not_started": 0,
    "outlined": 25,
    "drafting": 55,
    "revised": 80,
    "completed": 100,
}


class StudioError(Exception):
    """Base error for Studio project operations."""


class ProjectNotFoundError(StudioError):
    """Raised when a project is missing or does not belong to the user."""


class StudioValidationError(StudioError):
    """Raised on invalid student input for Studio operations."""


def _strip_html(html: str) -> str:
    no_tags = re.sub(r"<[^>]+>", " ", html or "")
    return re.sub(r"\s+", " ", no_tags).strip()


def count_words(text: str) -> int:
    tokens = re.findall(r"[A-Za-z0-9\u00C0-\u024F]+(?:[-'][A-Za-z0-9\u00C0-\u024F]+)*", text or "")
    return len(tokens)


def _safe_json_loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return default


def _compute_progress(chapter_statuses: List[str]) -> Tuple[int, int, int]:
    if not chapter_statuses:
        return 0, 0, 0
    total_score = sum(CHAPTER_STATUS_WEIGHT.get(st, 0) for st in chapter_statuses)
    progress_percent = round(total_score / len(chapter_statuses))
    outlined_count = sum(1 for st in chapter_statuses if st != "not_started")
    completed_count = sum(1 for st in chapter_statuses if st == "completed")
    return int(progress_percent), int(outlined_count), int(completed_count)


def build_default_kata_pengantar_html(
    *,
    title: str,
    degree_level: str,
    major: str,
    faculty: str = "",
    university: str = "",
    advisor1: str = "",
    advisor2: str = "",
) -> str:
    """Generate a polite Indonesian academic Kata Pengantar template in Tiptap HTML."""
    deg = (degree_level or "S1").strip().upper()
    work_label = "tesis" if deg == "S2" else ("karya tulis ilmiah" if deg == "KTI" else "skripsi")
    safe_title = html_lib.escape((title or "Judul Penelitian").strip())
    safe_major = html_lib.escape((major or "Program Studi Terkait").strip())
    safe_faculty = html_lib.escape((faculty or "").strip())
    safe_univ = html_lib.escape((university or "Universitas").strip())

    faculty_clause = f", {safe_faculty}" if safe_faculty else ""
    univ_clause = f", {safe_univ}" if safe_univ else ""

    adv1 = html_lib.escape((advisor1 or "").strip())
    adv2 = html_lib.escape((advisor2 or "").strip())
    if adv1 and adv2:
        advisor_line = (
            f"{adv1} selaku Dosen Pembimbing I dan {adv2} selaku Dosen Pembimbing II "
            "yang telah meluangkan waktu, memberikan arahan, serta masukan konstruktif selama proses penyusunan."
        )
    elif adv1:
        advisor_line = (
            f"{adv1} selaku Dosen Pembimbing yang telah meluangkan waktu, memberikan bimbingan, "
            "serta masukan berharga sejak penyusunan rancangan hingga penyelesaian naskah ini."
        )
    else:
        advisor_line = (
            "Bapak/Ibu Dosen Pembimbing yang telah meluangkan waktu, memberikan arahan, "
            "serta masukan berharga selama proses penyusunan naskah ini."
        )

    return (
        f"<p>Puji syukur penulis panjatkan ke hadirat Tuhan Yang Maha Esa atas segala rahmat dan karunia-Nya "
        f"sehingga penulis dapat menyelesaikan penyusunan {work_label} yang berjudul "
        f"&ldquo;{safe_title}&rdquo; pada Program Studi {safe_major}{faculty_clause}{univ_clause}. "
        f"Naskah ini disusun sebagai salah satu syarat akademik jenjang {html_lib.escape(deg)} dan merupakan "
        f"karya orisinal yang disusun dengan penuh tanggung jawab ilmiah.</p>"
        f"<p>Penyusunan {work_label} ini tidak terlepas dari bantuan, bimbingan, dan dukungan dari berbagai pihak. "
        f"Pada kesempatan ini, penulis menyampaikan ucapan terima kasih yang tulus kepada:</p>"
        f"<ol>"
        f"<li>{advisor_line}</li>"
        f"<li>Pimpinan fakultas, ketua program studi, serta seluruh dosen dan staf pengajar "
        f"{safe_univ} atas ilmu dan dukungan akademik yang diberikan.</li>"
        f"<li>Orang tua, keluarga, sahabat, serta seluruh responden dan pihak terkait yang telah "
        f"membantu kelancaran pengumpulan data penelitian.</li>"
        f"</ol>"
        f"<p>Penulis menyadari bahwa naskah ini masih memiliki keterbatasan. Oleh karena itu, kritik dan saran "
        f"yang membangun sangat diharapkan demi penyempurnaan karya ilmiah ini. Semoga {work_label} ini dapat "
        f"memberikan manfaat bagi pengembangan keilmuan maupun praktik di lapangan.</p>"
    )


def _parse_front_matter(
    raw_json: str | None,
    *,
    title: str,
    degree_level: str,
    major: str,
    campus_code: str,
) -> FrontMatterData:
    parsed = _safe_json_loads(raw_json, {})
    if not isinstance(parsed, dict):
        parsed = {}
    fm_raw = parsed.get("frontMatter")
    if not isinstance(fm_raw, dict):
        fm_raw = {}

    default_univ, default_city = CAMPUS_DEFAULT_METADATA.get(
        (campus_code or "").strip().lower(),
        ("", ""),
    )

    author_name = str(fm_raw.get("authorName") or "").strip()
    student_id = str(fm_raw.get("studentId") or "").strip()
    faculty = str(fm_raw.get("faculty") or "").strip()
    university = str(fm_raw.get("university") or "").strip() or default_univ
    city = str(fm_raw.get("city") or "").strip() or default_city
    year = str(fm_raw.get("year") or "").strip() or DEFAULT_FRONT_MATTER_YEAR
    advisor1 = str(fm_raw.get("advisor1") or "").strip()
    advisor2 = str(fm_raw.get("advisor2") or "").strip()
    kata_pengantar_html = str(fm_raw.get("kataPengantarHtml") or "").strip()
    if not kata_pengantar_html:
        kata_pengantar_html = build_default_kata_pengantar_html(
            title=title,
            degree_level=degree_level,
            major=major,
            faculty=faculty,
            university=university,
            advisor1=advisor1,
            advisor2=advisor2,
        )

    return FrontMatterData(
        authorName=author_name,
        studentId=student_id,
        faculty=faculty,
        university=university,
        city=city,
        year=year,
        advisor1=advisor1,
        advisor2=advisor2,
        kataPengantarHtml=kata_pengantar_html,
    )


def _parse_outline_meta(raw_json: str | None) -> OutlineMeta:
    parsed = _safe_json_loads(raw_json, {})
    if not isinstance(parsed, dict):
        parsed = {}
    method_raw = parsed.get("methodologyRecommendation")
    method_obj = (
        MethodologyRecommendation.model_validate(method_raw)
        if isinstance(method_raw, dict) and any(method_raw.values())
        else None
    )
    return OutlineMeta(
        titleOptions=[str(t) for t in parsed.get("titleOptions", []) if str(t).strip()],
        problemStatements=[str(p) for p in parsed.get("problemStatements", []) if str(p).strip()],
        researchObjectives=[str(o) for o in parsed.get("researchObjectives", []) if str(o).strip()],
        methodologyRecommendation=method_obj,
        providerUsed=str(parsed.get("providerUsed", "")),
        ethicsReminder=str(parsed.get("ethicsReminder", "")),
        generatedAt=parsed.get("generatedAt"),
    )


def _row_to_chapter(row: Any) -> ProjectChapterResponse:
    outline_raw = _safe_json_loads(row["outline_json"], {})
    if not isinstance(outline_raw, dict):
        outline_raw = {}
    outline_obj = ChapterOutlineData.model_validate(outline_raw)
    ai_notes = _safe_json_loads(row["ai_notes_json"], [])
    if not isinstance(ai_notes, list):
        ai_notes = []
    return ProjectChapterResponse(
        id=str(row["id"]),
        projectId=str(row["project_id"]),
        chapterNumber=int(row["chapter_number"]),
        chapterCode=str(row["chapter_code"]),
        title=str(row["title"]),
        outline=outline_obj,
        contentHtml=str(row["content_html"] or ""),
        contentText=str(row["content_text"] or ""),
        wordCount=int(row["word_count"] or 0),
        status=str(row["status"]),
        aiNotes=ai_notes,
        updatedAt=str(row["updated_at"]),
        createdAt=str(row["created_at"]),
    )


def _row_to_reference(row: Any) -> ProjectReferenceResponse:
    authors = _safe_json_loads(row["authors_json"], [])
    if not isinstance(authors, list):
        authors = []
    return ProjectReferenceResponse(
        id=str(row["id"]),
        projectId=str(row["project_id"]),
        doi=str(row["doi"]),
        doiUrl=str(row["doi_url"]),
        title=str(row["title"]),
        authors=[str(a) for a in authors],
        year=int(row["year"]) if row["year"] is not None else None,
        journalName=str(row["journal_name"] or ""),
        citationApa7=str(row["citation_apa7"] or ""),
        citationIeee=str(row["citation_ieee"] or ""),
        citationHarvard=str(row["citation_harvard"] or ""),
        inTextApa7=str(row["in_text_apa7"] or ""),
        createdAt=str(row["created_at"]),
    )


def _resolve_campus_profile_id(conn: Any, campus_code: str) -> Optional[str]:
    slug = (campus_code or "").strip().lower()
    if not slug:
        return None
    row = conn.execute("SELECT id FROM campus_profiles WHERE slug = ?", (slug,)).fetchone()
    return str(row["id"]) if row is not None else None


def _normalize_citation_style(raw_style: str) -> str:
    cleaned = (raw_style or "APA7").strip().upper().replace(" ", "").replace("-", "")
    if cleaned not in VALID_CITATION_STYLES:
        raise StudioValidationError("Gaya daftar pustaka tidak dikenal. Pilih APA7, IEEE, Harvard, atau Chicago.")
    return cleaned


def _normalize_degree_level(raw_degree: str) -> str:
    cleaned = (raw_degree or "S1").strip().upper()
    if cleaned not in VALID_DEGREE_LEVELS:
        raise StudioValidationError("Jenjang pendidikan tidak dikenal. Pilih S1, S2, atau KTI.")
    return cleaned


def list_projects(db_path: Path, user_id: str) -> List[ProjectSummaryResponse]:
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT * FROM projects
            WHERE user_id = ?
            ORDER BY updated_at DESC, created_at DESC
            """,
            (user_id,),
        ).fetchall()

        summaries: List[ProjectSummaryResponse] = []
        for row in rows:
            project_id = str(row["id"])
            ch_rows = conn.execute(
                "SELECT status, word_count FROM project_chapters WHERE project_id = ? ORDER BY chapter_number ASC",
                (project_id,),
            ).fetchall()
            ref_count = int(
                conn.execute(
                    "SELECT COUNT(*) FROM project_references WHERE project_id = ?",
                    (project_id,),
                ).fetchone()[0]
            )
            statuses = [str(c["status"]) for c in ch_rows]
            progress_pct, outlined_count, completed_count = _compute_progress(statuses)
            total_words = sum(int(c["word_count"] or 0) for c in ch_rows)
            outline_meta = _parse_outline_meta(row["outline_meta_json"])
            summaries.append(
                ProjectSummaryResponse(
                    id=project_id,
                    userId=str(row["user_id"]),
                    title=str(row["title"]),
                    topic=str(row["topic"] or ""),
                    major=str(row["major"] or ""),
                    researchObject=str(row["research_object"] or ""),
                    degreeLevel=str(row["degree_level"]),
                    campusCode=str(row["campus_code"] or "ui"),
                    citationStyle=str(row["citation_style"]),
                    status=str(row["status"]),
                    wordCount=total_words,
                    progressPercent=progress_pct,
                    outlinedChapters=outlined_count,
                    completedChapters=completed_count,
                    referenceCount=ref_count,
                    hasOutline=len(outline_meta.titleOptions) > 0,
                    createdAt=str(row["created_at"]),
                    updatedAt=str(row["updated_at"]),
                )
            )
    return summaries


def get_project_detail(db_path: Path, user_id: str, project_id: str) -> ProjectDetailResponse:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM projects WHERE id = ? AND user_id = ?",
            (project_id, user_id),
        ).fetchone()
        if row is None:
            raise ProjectNotFoundError("Proyek skripsi tidak ditemukan.")

        ch_rows = conn.execute(
            "SELECT * FROM project_chapters WHERE project_id = ? ORDER BY chapter_number ASC",
            (project_id,),
        ).fetchall()
        ref_rows = conn.execute(
            "SELECT * FROM project_references WHERE project_id = ? ORDER BY created_at DESC",
            (project_id,),
        ).fetchall()

    chapters = [_row_to_chapter(r) for r in ch_rows]
    references = [_row_to_reference(r) for r in ref_rows]
    progress_pct, outlined_count, completed_count = _compute_progress([c.status for c in chapters])
    total_words = sum(c.wordCount for c in chapters)
    outline_meta = _parse_outline_meta(row["outline_meta_json"])
    front_matter = _parse_front_matter(
        row["outline_meta_json"],
        title=str(row["title"]),
        degree_level=str(row["degree_level"]),
        major=str(row["major"] or ""),
        campus_code=str(row["campus_code"] or "ui"),
    )

    return ProjectDetailResponse(
        id=str(row["id"]),
        userId=str(row["user_id"]),
        title=str(row["title"]),
        topic=str(row["topic"] or ""),
        major=str(row["major"] or ""),
        researchObject=str(row["research_object"] or ""),
        degreeLevel=str(row["degree_level"]),
        campusCode=str(row["campus_code"] or "ui"),
        citationStyle=str(row["citation_style"]),
        status=str(row["status"]),
        wordCount=total_words,
        progressPercent=progress_pct,
        outlinedChapters=outlined_count,
        completedChapters=completed_count,
        referenceCount=len(references),
        hasOutline=len(outline_meta.titleOptions) > 0,
        createdAt=str(row["created_at"]),
        updatedAt=str(row["updated_at"]),
        outlineMeta=outline_meta,
        frontMatter=front_matter,
        chapters=chapters,
        references=references,
    )


def create_project(
    db_path: Path,
    user_id: str,
    payload: ProjectCreateRequest,
) -> ProjectDetailResponse:
    topic = (payload.topic or "").strip()
    major = (payload.major or "").strip()
    research_object = (payload.researchObject or "").strip()

    if not topic:
        raise StudioValidationError("Isi topik atau ide penelitian Anda terlebih dahulu ya.")
    if not major:
        raise StudioValidationError("Isi jurusan atau program studi Anda terlebih dahulu ya.")

    degree_level = _normalize_degree_level(payload.degreeLevel)
    citation_style = _normalize_citation_style(payload.citationStyle)
    campus_code = (payload.campusCode or "ui").strip().lower() or "ui"

    raw_title = (payload.title or "").strip()
    if raw_title:
        title = raw_title
    elif research_object:
        title = f"Rancangan {degree_level}: {topic} pada {research_object}"
    else:
        title = f"Rancangan {degree_level}: {topic}"

    now = utc_now_iso()
    project_id = str(uuid.uuid4())

    with get_connection(db_path) as conn:
        campus_profile_id = _resolve_campus_profile_id(conn, campus_code)
        conn.execute(
            """
            INSERT INTO projects (
                id, user_id, title, topic, major, research_object,
                degree_level, campus_code, campus_profile_id, citation_style,
                status, word_count, outline_meta_json, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', 0, '{}', ?, ?)
            """,
            (
                project_id,
                user_id,
                title,
                topic,
                major,
                research_object,
                degree_level,
                campus_code,
                campus_profile_id,
                citation_style,
                now,
                now,
            ),
        )
        for ch_num, ch_code, ch_title in DEFAULT_CHAPTERS:
            conn.execute(
                """
                INSERT INTO project_chapters (
                    id, project_id, chapter_number, chapter_code, title,
                    outline_json, content_html, content_text, word_count,
                    status, ai_notes_json, updated_at, created_at
                )
                VALUES (?, ?, ?, ?, ?, '{}', '', '', 0, 'not_started', '[]', ?, ?)
                """,
                (str(uuid.uuid4()), project_id, ch_num, ch_code, ch_title, now, now),
            )
        conn.commit()

    return get_project_detail(db_path, user_id, project_id)


def update_project(
    db_path: Path,
    user_id: str,
    project_id: str,
    payload: ProjectUpdateRequest,
) -> ProjectDetailResponse:
    existing = get_project_detail(db_path, user_id, project_id)

    title = existing.title
    if payload.title is not None:
        cleaned_title = payload.title.strip()
        if not cleaned_title:
            raise StudioValidationError("Judul proyek tidak boleh kosong.")
        title = cleaned_title

    topic = existing.topic if payload.topic is None else payload.topic.strip()
    major = existing.major if payload.major is None else payload.major.strip()
    research_object = (
        existing.researchObject if payload.researchObject is None else payload.researchObject.strip()
    )
    degree_level = (
        existing.degreeLevel
        if payload.degreeLevel is None
        else _normalize_degree_level(payload.degreeLevel)
    )
    citation_style = (
        existing.citationStyle
        if payload.citationStyle is None
        else _normalize_citation_style(payload.citationStyle)
    )
    campus_code = (
        existing.campusCode
        if payload.campusCode is None
        else ((payload.campusCode or "ui").strip().lower() or "ui")
    )
    status = existing.status
    if payload.status is not None:
        cleaned_status = payload.status.strip().lower()
        if cleaned_status not in VALID_PROJECT_STATUSES:
            raise StudioValidationError("Status proyek tidak dikenal.")
        status = cleaned_status

    now = utc_now_iso()
    with get_connection(db_path) as conn:
        campus_profile_id = _resolve_campus_profile_id(conn, campus_code)
        raw_meta_row = conn.execute(
            "SELECT outline_meta_json FROM projects WHERE id = ? AND user_id = ?",
            (project_id, user_id),
        ).fetchone()
        raw_meta = _safe_json_loads(raw_meta_row["outline_meta_json"] if raw_meta_row else None, {})
        if not isinstance(raw_meta, dict):
            raw_meta = {}

        if payload.frontMatter is not None:
            fm_existing = raw_meta.get("frontMatter")
            if not isinstance(fm_existing, dict):
                fm_existing = {}
            fm_updates = payload.frontMatter.model_dump(exclude_none=True)
            for fm_key, fm_val in fm_updates.items():
                fm_existing[fm_key] = str(fm_val).strip()
            raw_meta["frontMatter"] = fm_existing

        conn.execute(
            """
            UPDATE projects
            SET title = ?, topic = ?, major = ?, research_object = ?,
                degree_level = ?, campus_code = ?, campus_profile_id = ?,
                citation_style = ?, status = ?, outline_meta_json = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                title,
                topic,
                major,
                research_object,
                degree_level,
                campus_code,
                campus_profile_id,
                citation_style,
                status,
                json.dumps(raw_meta, ensure_ascii=False),
                now,
                project_id,
                user_id,
            ),
        )
        conn.commit()

    return get_project_detail(db_path, user_id, project_id)


def generate_project_outline(
    db_path: Path,
    brand_config: BrandConfig,
    user_id: str,
    project_id: str,
    payload: OutlineGenerateRequest,
) -> OutlineGenerateResponse:
    project = get_project_detail(db_path, user_id, project_id)

    topic = (payload.topic if payload.topic is not None else project.topic).strip()
    major = (payload.major if payload.major is not None else project.major).strip()
    research_object = (
        payload.researchObject if payload.researchObject is not None else project.researchObject
    ).strip()
    degree_level = _normalize_degree_level(
        payload.degreeLevel if payload.degreeLevel is not None else project.degreeLevel
    )

    if not topic:
        raise StudioValidationError("Topik penelitian harus diisi agar kerangka Bab I-V dapat disusun.")

    rule = get_feature_rule(brand_config, "outline_generator")
    total_input_chars = len(topic) + len(major) + len(research_object)
    if total_input_chars > rule.maxInputChars:
        raise StudioValidationError(
            f"Teks masukan terlalu panjang (maksimal {rule.maxInputChars} karakter). "
            "Kredit Anda tidak terpotong."
        )

    receipt = consume_user_credits(
        db_path=db_path,
        brand_config=brand_config,
        user_id=user_id,
        feature_code="outline_generator",
        quantity=1,
        reference_id=project_id,
        description=f"Susun Judul & Outline Bab I-V - {topic[:60]}",
    )

    generated = generate_outline_content(
        OutlineInput(
            topic=topic,
            major=major,
            research_object=research_object,
            degree_level=degree_level,
        )
    )

    now = utc_now_iso()
    outline_meta_payload = {
        "titleOptions": generated.get("titleOptions", []),
        "problemStatements": generated.get("problemStatements", []),
        "researchObjectives": generated.get("researchObjectives", []),
        "methodologyRecommendation": generated.get("methodologyRecommendation", {}),
        "providerUsed": generated.get("providerUsed", "local_structured"),
        "ethicsReminder": generated.get("ethicsReminder", STUDIO_ETHICS_REMINDER),
        "generatedAt": now,
    }

    with get_connection(db_path) as conn:
        existing_meta_row = conn.execute(
            "SELECT outline_meta_json FROM projects WHERE id = ? AND user_id = ?",
            (project_id, user_id),
        ).fetchone()
        existing_raw_meta = _safe_json_loads(
            existing_meta_row["outline_meta_json"] if existing_meta_row else None, {}
        )
        if isinstance(existing_raw_meta, dict) and isinstance(existing_raw_meta.get("frontMatter"), dict):
            outline_meta_payload["frontMatter"] = existing_raw_meta["frontMatter"]

        conn.execute(
            """
            UPDATE projects
            SET topic = ?, major = ?, research_object = ?, degree_level = ?,
                outline_meta_json = ?, updated_at = ?
            WHERE id = ? AND user_id = ?
            """,
            (
                topic,
                major,
                research_object,
                degree_level,
                json.dumps(outline_meta_payload, ensure_ascii=False),
                now,
                project_id,
                user_id,
            ),
        )

        for ch in generated.get("chapters", []):
            ch_num = int(ch.get("chapterNumber", 0))
            if ch_num < 1 or ch_num > 5:
                continue
            outline_blob = json.dumps(
                {
                    "summary": ch.get("summary", ""),
                    "estimatedWords": int(ch.get("estimatedWords", 0)),
                    "subchapters": ch.get("subchapters", []),
                    "keyTips": ch.get("keyTips", []),
                },
                ensure_ascii=False,
            )
            ch_title = str(ch.get("title", "")).strip()
            existing_ch = conn.execute(
                "SELECT status, title FROM project_chapters WHERE project_id = ? AND chapter_number = ?",
                (project_id, ch_num),
            ).fetchone()
            if existing_ch is not None:
                next_status = (
                    "outlined" if str(existing_ch["status"]) == "not_started" else str(existing_ch["status"])
                )
                next_title = ch_title or str(existing_ch["title"])
                conn.execute(
                    """
                    UPDATE project_chapters
                    SET title = ?, outline_json = ?, status = ?, updated_at = ?
                    WHERE project_id = ? AND chapter_number = ?
                    """,
                    (next_title, outline_blob, next_status, now, project_id, ch_num),
                )
        conn.commit()

    updated_project = get_project_detail(db_path, user_id, project_id)
    return OutlineGenerateResponse(
        project=updated_project,
        creditsDebited=receipt.credits_debited,
        creditsRemaining=receipt.balance_after,
        providerUsed=str(outline_meta_payload["providerUsed"]),
        ethicsReminder=str(outline_meta_payload["ethicsReminder"]),
    )


def update_chapter_content(
    db_path: Path,
    user_id: str,
    project_id: str,
    chapter_number: int,
    payload: ChapterUpdateRequest,
) -> ChapterUpdateResponse:
    if chapter_number < 1 or chapter_number > 5:
        raise StudioValidationError("Nomor bab harus di antara Bab 1 sampai Bab 5.")

    get_project_detail(db_path, user_id, project_id)

    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM project_chapters WHERE project_id = ? AND chapter_number = ?",
            (project_id, chapter_number),
        ).fetchone()
        if row is None:
            raise ProjectNotFoundError("Bab tidak ditemukan pada proyek ini.")

        next_title = str(row["title"])
        if payload.title is not None and payload.title.strip():
            next_title = payload.title.strip()

        next_html = str(row["content_html"]) if payload.contentHtml is None else payload.contentHtml
        if payload.contentText is not None:
            next_text = payload.contentText
        elif payload.contentHtml is not None:
            next_text = _strip_html(payload.contentHtml)
        else:
            next_text = str(row["content_text"])

        word_count = count_words(next_text if next_text.strip() else _strip_html(next_html))

        next_status = str(row["status"])
        if payload.status is not None:
            cleaned_status = payload.status.strip().lower()
            if cleaned_status not in VALID_CHAPTER_STATUSES:
                raise StudioValidationError("Status bab tidak dikenal.")
            next_status = cleaned_status
        elif word_count > 0 and next_status in {"not_started", "outlined"}:
            next_status = "drafting"

        now = utc_now_iso()
        conn.execute(
            """
            UPDATE project_chapters
            SET title = ?, content_html = ?, content_text = ?, word_count = ?, status = ?, updated_at = ?
            WHERE project_id = ? AND chapter_number = ?
            """,
            (next_title, next_html, next_text, word_count, next_status, now, project_id, chapter_number),
        )

        ch_rows = conn.execute(
            "SELECT status, word_count FROM project_chapters WHERE project_id = ? ORDER BY chapter_number ASC",
            (project_id,),
        ).fetchall()
        project_words = sum(int(c["word_count"] or 0) for c in ch_rows)
        progress_pct, _, _ = _compute_progress([str(c["status"]) for c in ch_rows])

        conn.execute(
            "UPDATE projects SET word_count = ?, updated_at = ? WHERE id = ?",
            (project_words, now, project_id),
        )
        conn.commit()

        updated_row = conn.execute(
            "SELECT * FROM project_chapters WHERE project_id = ? AND chapter_number = ?",
            (project_id, chapter_number),
        ).fetchone()

    return ChapterUpdateResponse(
        chapter=_row_to_chapter(updated_row),
        projectWordCount=project_words,
        progressPercent=progress_pct,
    )


def save_project_reference(
    db_path: Path,
    user_id: str,
    project_id: str,
    payload: ProjectReferenceCreateRequest,
) -> ReferenceSaveResponse:
    get_project_detail(db_path, user_id, project_id)

    doi = normalize_doi(payload.doi)
    if not doi:
        raise StudioValidationError("Format kode DOI tidak valid. Pastikan berasal dari jurnal asli.")
    title = (payload.title or "").strip()
    if not title:
        raise StudioValidationError("Judul artikel jurnal wajib diisi.")

    doi_url = (payload.doiUrl or f"https://doi.org/{doi}").strip()
    now = utc_now_iso()

    with get_connection(db_path) as conn:
        existing = conn.execute(
            "SELECT * FROM project_references WHERE project_id = ? AND doi = ?",
            (project_id, doi),
        ).fetchone()

        already_saved = existing is not None
        if not already_saved:
            ref_id = str(uuid.uuid4())
            conn.execute(
                """
                INSERT INTO project_references (
                    id, project_id, doi, doi_url, title, authors_json, year,
                    journal_name, citation_apa7, citation_ieee, citation_harvard,
                    in_text_apa7, created_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    ref_id,
                    project_id,
                    doi,
                    doi_url,
                    title,
                    json.dumps(payload.authors, ensure_ascii=False),
                    payload.year,
                    (payload.journalName or "").strip(),
                    (payload.citationApa7 or "").strip(),
                    (payload.citationIeee or "").strip(),
                    (payload.citationHarvard or "").strip(),
                    (payload.inTextApa7 or "").strip(),
                    now,
                ),
            )
            conn.execute(
                "UPDATE projects SET updated_at = ? WHERE id = ?",
                (now, project_id),
            )
            conn.commit()
            saved_row = conn.execute(
                "SELECT * FROM project_references WHERE id = ?",
                (ref_id,),
            ).fetchone()
        else:
            saved_row = existing

        total_refs = int(
            conn.execute(
                "SELECT COUNT(*) FROM project_references WHERE project_id = ?",
                (project_id,),
            ).fetchone()[0]
        )

    return ReferenceSaveResponse(
        reference=_row_to_reference(saved_row),
        alreadySaved=already_saved,
        totalReferences=total_refs,
    )


VALID_COPILOT_ACTIONS = {"draft_subchapter", "continue_paragraph", "sharpen_argument"}
VALID_REVISION_MODES = {"academic_polish", "answer_advisor", "concise_flow"}
MAX_IMPORT_DOCX_BYTES = 10 * 1024 * 1024  # 10 MB


def run_chapter_copilot(
    db_path: Path,
    brand_config: BrandConfig,
    user_id: str,
    project_id: str,
    chapter_number: int,
    payload: ChapterCopilotRequest,
) -> ChapterCopilotResponse:
    if chapter_number < 1 or chapter_number > 5:
        raise StudioValidationError("Nomor bab harus di antara Bab 1 sampai Bab 5. Kredit Anda tidak terpotong.")

    project = get_project_detail(db_path, user_id, project_id)
    chapter = next((c for c in project.chapters if c.chapterNumber == chapter_number), None)
    if chapter is None:
        raise ProjectNotFoundError("Bab tidak ditemukan pada proyek ini.")

    action = (payload.action or "draft_subchapter").strip().lower()
    if action not in VALID_COPILOT_ACTIONS:
        raise StudioValidationError(
            "Pilihan bantuan menulis tidak dikenal. Pilih Susun Draf Awal, Lanjutkan Paragraf, atau Pertajam Argumen. "
            "Kredit Anda tidak terpotong."
        )

    subchapter_title = (payload.subchapterTitle or "").strip() or f"{chapter.chapterCode} {chapter.title}"
    guidance_points = (payload.guidancePoints or "").strip()
    current_text = (
        payload.currentText if payload.currentText is not None else chapter.contentText
    ).strip()

    # Validasi kosong & panjang SEBELUM potong 6 kredit
    if not guidance_points and not current_text and not (payload.subchapterTitle or "").strip():
        raise StudioValidationError(
            "Tulis 1-2 poin utama atau pilih subbab terlebih dahulu ya. Kredit Anda tidak terpotong."
        )

    rule = get_feature_rule(brand_config, "chapter_copilot")
    total_chars = len(guidance_points) + len(current_text) + len(subchapter_title)
    if total_chars > rule.maxInputChars:
        raise StudioValidationError(
            f"Teks masukan saat ini {total_chars} karakter, melebihi batas {rule.maxInputChars} karakter per sesi. "
            "Pecah per subbab dulu ya. Tenang, kredit Anda tidak terpotong."
        )

    receipt = consume_user_credits(
        db_path=db_path,
        brand_config=brand_config,
        user_id=user_id,
        feature_code="chapter_copilot",
        quantity=1,
        reference_id=f"{project_id}:ch{chapter_number}",
        description=f"Asisten Draf {chapter.chapterCode} ({action})",
    )

    result = generate_chapter_copilot_content(
        ChapterCopilotInput(
            topic=project.topic,
            major=project.major,
            research_object=project.researchObject,
            degree_level=project.degreeLevel,
            chapter_number=chapter.chapterNumber,
            chapter_code=chapter.chapterCode,
            chapter_title=chapter.title,
            action=action,
            subchapter_title=subchapter_title,
            guidance_points=guidance_points,
            current_text=current_text,
        )
    )

    return ChapterCopilotResponse(
        chapterNumber=chapter.chapterNumber,
        action=action,
        subchapterTitle=subchapter_title,
        suggestedHtml=str(result["suggestedHtml"]),
        suggestedText=str(result["suggestedText"]),
        rationale=str(result["rationale"]),
        creditsDebited=receipt.credits_debited,
        creditsRemaining=receipt.balance_after,
        providerUsed=str(result["providerUsed"]),
        ethicsReminder=str(result["ethicsReminder"]),
    )


def run_chapter_revision(
    db_path: Path,
    brand_config: BrandConfig,
    user_id: str,
    project_id: str,
    chapter_number: int,
    payload: ChapterReviseRequest,
) -> ChapterReviseResponse:
    if chapter_number < 1 or chapter_number > 5:
        raise StudioValidationError("Nomor bab harus di antara Bab 1 sampai Bab 5. Kredit Anda tidak terpotong.")

    project = get_project_detail(db_path, user_id, project_id)
    chapter = next((c for c in project.chapters if c.chapterNumber == chapter_number), None)
    if chapter is None:
        raise ProjectNotFoundError("Bab tidak ditemukan pada proyek ini.")

    mode = (payload.mode or "answer_advisor").strip().lower()
    if mode not in VALID_REVISION_MODES:
        raise StudioValidationError(
            "Pilihan gaya revisi tidak dikenal. Pilih Jawab Catatan Dosen, Rapikan Bahasa Akademik, atau Ringkas & Pertajam Alur. "
            "Kredit Anda tidak terpotong."
        )

    source_text = (
        payload.sourceText if payload.sourceText is not None else chapter.contentText
    ).strip()
    advisor_notes = (payload.advisorNotes or "").strip()

    # Validasi ketat SEBELUM memotong 8 kredit (jaminan 0 kredit terpotong bila gagal!)
    if not source_text:
        raise StudioValidationError(
            "Kotak naskah masih kosong. Tempel paragraf yang ingin direvisi atau tulis isi bab terlebih dahulu sebelum memulai. "
            "Kredit Anda tidak terpotong."
        )

    if mode == "answer_advisor" and not advisor_notes:
        raise StudioValidationError(
            'Anda memilih fokus "Jawab Catatan Dosen", tapi kolom catatan pembimbing masih kosong. '
            'Tulis singkat masukan dosen Anda, atau pilih gaya "Rapikan Bahasa Akademik" bila hanya ingin memperbaiki bahasa. '
            "Kredit Anda tidak terpotong."
        )

    rule = get_feature_rule(brand_config, "revision_lab")
    total_chars = len(source_text) + len(advisor_notes)
    if total_chars > rule.maxInputChars:
        raise StudioValidationError(
            f"Teks yang Anda masukkan saat ini {total_chars} karakter, melebihi batas {rule.maxInputChars} karakter "
            "(sekitar 3-5 halaman) per sesi agar hasil revisi tetap teliti. Coba pecah naskah Anda per subbab dulu ya. "
            "Tenang, kredit Anda tidak terpotong."
        )

    receipt = consume_user_credits(
        db_path=db_path,
        brand_config=brand_config,
        user_id=user_id,
        feature_code="revision_lab",
        quantity=1,
        reference_id=f"{project_id}:rev:ch{chapter_number}",
        description=f"Lab Revisi Dosen {chapter.chapterCode} ({mode})",
    )

    generated = generate_revision_content(
        RevisionInput(
            topic=project.topic,
            major=project.major,
            chapter_code=chapter.chapterCode,
            source_text=source_text,
            advisor_notes=advisor_notes,
            mode=mode,
        )
    )

    blocks = [RevisionBlock.model_validate(b) for b in generated.get("blocks", [])]
    return ChapterReviseResponse(
        chapterNumber=chapter.chapterNumber,
        mode=mode,
        blocks=blocks,
        creditsDebited=receipt.credits_debited,
        creditsRemaining=receipt.balance_after,
        providerUsed=str(generated["providerUsed"]),
        ethicsReminder=str(generated["ethicsReminder"]),
    )


def import_docx_to_chapter(
    db_path: Path,
    user_id: str,
    project_id: str,
    chapter_number: int,
    file_name: str,
    raw_bytes: bytes,
) -> ChapterImportDocxResponse:
    if chapter_number < 1 or chapter_number > 5:
        raise StudioValidationError("Nomor bab harus di antara Bab 1 sampai Bab 5. Kredit Anda tidak terpotong.")

    # Verify ownership
    get_project_detail(db_path, user_id, project_id)

    clean_name = (file_name or "dokumen.docx").strip()
    if not clean_name.lower().endswith(".docx"):
        raise StudioValidationError(
            "Format file belum didukung. Pastikan file yang Anda unggah berakhiran .docx. Kredit Anda tidak terpotong."
        )
    if not raw_bytes:
        raise StudioValidationError(
            "File Word yang dipilih masih kosong. Pilih file .docx yang berisi teks naskah Anda. Kredit Anda tidak terpotong."
        )
    if len(raw_bytes) > MAX_IMPORT_DOCX_BYTES:
        raise StudioValidationError(
            "Ukuran file Word melebihi batas 10 MB. Coba kompres gambar atau pecah per bab dulu ya. Kredit Anda tidak terpotong."
        )

    try:
        document = DocxDocument(io.BytesIO(raw_bytes))
    except Exception as exc:
        raise StudioValidationError(
            "Maaf, isi teks dari file yang Anda unggah tidak bisa dibaca. Pastikan file berakhiran .docx, "
            "tidak dikunci kata sandi, dan berisi teks ketikan (bukan hasil pindaian foto). Kredit Anda tidak terpotong."
        ) from exc

    html_parts: List[str] = []
    text_parts: List[str] = []
    for para in document.paragraphs:
        text = re.sub(r"\s+", " ", (para.text or "").strip())
        if not text:
            continue
        style_name = ((para.style.name if para.style else "") or "").lower()
        escaped = html_lib.escape(text)
        if "heading 1" in style_name or re.match(r"^BAB\s+[IVX0-9]+\b", text, flags=re.IGNORECASE):
            html_parts.append(f"<h2>{escaped}</h2>")
        elif "heading 2" in style_name or "heading 3" in style_name or re.match(r"^\d+\.\d+\s+", text):
            html_parts.append(f"<h3>{escaped}</h3>")
        else:
            html_parts.append(f"<p>{escaped}</p>")
        text_parts.append(text)

    if not text_parts:
        raise StudioValidationError(
            "Maaf, isi teks dari file yang Anda unggah tidak ditemukan. Pastikan file .docx berisi teks ketikan "
            "(bukan hasil pindaian foto). Kredit Anda tidak terpotong."
        )

    combined_html = "".join(html_parts)
    combined_text = "\n\n".join(text_parts)

    updated = update_chapter_content(
        db_path=db_path,
        user_id=user_id,
        project_id=project_id,
        chapter_number=chapter_number,
        payload=ChapterUpdateRequest(
            contentHtml=combined_html,
            contentText=combined_text,
        ),
    )

    return ChapterImportDocxResponse(
        chapter=updated.chapter,
        projectWordCount=updated.projectWordCount,
        progressPercent=updated.progressPercent,
        importedParagraphs=len(text_parts),
        fileName=clean_name,
        creditsDebited=0,
    )


def delete_project_reference(
    db_path: Path,
    user_id: str,
    project_id: str,
    ref_id: str,
) -> ReferenceDeleteResponse:
    get_project_detail(db_path, user_id, project_id)
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "DELETE FROM project_references WHERE id = ? AND project_id = ?",
            (ref_id, project_id),
        )
        if cur.rowcount == 0:
            raise ProjectNotFoundError("Referensi tidak ditemukan pada Daftar Pustaka proyek ini.")
        conn.execute(
            "UPDATE projects SET updated_at = ? WHERE id = ?",
            (now, project_id),
        )
        conn.commit()
        total_refs = int(
            conn.execute(
                "SELECT COUNT(*) FROM project_references WHERE project_id = ?",
                (project_id,),
            ).fetchone()[0]
        )

    return ReferenceDeleteResponse(deletedId=ref_id, totalReferences=total_refs)


def analyze_project_spreadsheet(
    db_path: Path,
    brand_config: BrandConfig,
    user_id: str,
    project_id: str,
    file_name: Optional[str] = None,
    raw_bytes: Optional[bytes] = None,
    sample_name: Optional[str] = None,
    focus_note: str = "",
) -> SpreadsheetAnalyzeResponse:
    """Validate spreadsheet & compute deterministic stats BEFORE deducting 8 credits, then persist document history."""
    project = get_project_detail(db_path, user_id, project_id)

    # 1. Validasi ketat + hitung deterministik SEBELUM potong kredit (gagal = 0 kredit terpotong!)
    try:
        parsed = load_and_validate_spreadsheet(
            file_name=file_name,
            raw_bytes=raw_bytes,
            sample_name=sample_name,
        )
        analysis = compute_deterministic_analysis(parsed)
    except SpreadsheetValidationError as exc:
        raise StudioValidationError(str(exc)) from exc

    # 2. Potong 8 kredit atomik via CreditGuard
    receipt = consume_user_credits(
        db_path=db_path,
        brand_config=brand_config,
        user_id=user_id,
        feature_code="spreadsheet_analysis",
        quantity=1,
        reference_id=f"{project_id}:sheet",
        description=f"Analisis Data Spreadsheet Bab IV ({parsed.file_name})",
    )

    # 3. Susun saran narasi Bab IV yang 100% merujuk pada angka hasil hitung Python
    narrative = generate_bab4_narrative_from_stats(
        analysis=analysis,
        topic=project.topic,
        major=project.major,
        research_object=project.researchObject,
        focus_note=(focus_note or "").strip(),
    )

    # 4. Catat riwayat dokumen pada tabel documents (doc_type='dataset_csv')
    doc_id = str(uuid.uuid4())
    now = utc_now_iso()
    storage_ref = (
        f"sample://{parsed.file_name}"
        if parsed.is_sample
        else f"studio://{project_id}/spreadsheets/{doc_id}/{parsed.file_name}"
    )
    meta_blob = json.dumps(
        {
            "is_sample": parsed.is_sample,
            "sample_label": parsed.sample_label,
            "total_rows": analysis["total_rows"],
            "numeric_columns": analysis["numeric_columns"],
            "correlations_count": len(analysis["correlations"]),
            "provider_used": narrative["provider_used"],
        },
        ensure_ascii=False,
    )
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO documents (
                id, project_id, user_id, doc_type, file_name, storage_path,
                mime_type, file_size_bytes, status, metadata_json, created_at
            )
            VALUES (?, ?, ?, 'dataset_csv', ?, ?, ?, ?, 'ready', ?, ?)
            """,
            (
                doc_id,
                project_id,
                user_id,
                parsed.file_name,
                storage_ref,
                parsed.mime_type,
                parsed.file_size_bytes,
                meta_blob,
                now,
            ),
        )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
        conn.commit()

    return SpreadsheetAnalyzeResponse(
        document_id=doc_id,
        file_name=analysis["file_name"],
        is_sample=bool(analysis["is_sample"]),
        sample_label=str(analysis["sample_label"]),
        total_rows=int(analysis["total_rows"]),
        columns=list(analysis["columns"]),
        numeric_columns=list(analysis["numeric_columns"]),
        preview_rows=list(analysis["preview_rows"]),
        numeric_summary=analysis["numeric_summary"],
        correlations=analysis["correlations"],
        table_html=str(analysis["table_html"]),
        narrative_html=narrative["narrative_html"],
        narrative_text=narrative["narrative_text"],
        ethical_notice=narrative["ethical_notice"],
        provider_used=narrative["provider_used"],
        credits_debited=receipt.credits_debited,
        credits_remaining=receipt.balance_after,
    )


def export_project_docx(
    db_path: Path,
    brand_config: BrandConfig,
    campus_config: CampusProfilesConfig,
    user_id: str,
    project_id: str,
    campus_code_override: Optional[str] = None,
) -> Tuple[FormattedDocxResult, DebitReceipt]:
    """Assemble full Studio project (Cover, Kata Pengantar, TOC, BAB I-V, Daftar Pustaka) and deduct 5 credits."""
    project = get_project_detail(db_path, user_id, project_id)

    target_campus = (campus_code_override or project.campusCode or "ui").strip().lower()
    try:
        profile = resolve_format_profile(config=campus_config, campus_code=target_campus)
    except InvalidProfileError as exc:
        if campus_code_override:
            raise StudioValidationError(str(exc)) from exc
        profile = resolve_format_profile(config=campus_config, campus_code="ui")

    # 1. Rakit dokumen Word utuh terlebih dahulu sebelum memotong kredit
    formatted = build_studio_project_docx(project=project, profile=profile)

    # 2. Potong 5 kredit atomik via CreditGuard
    receipt = consume_user_credits(
        db_path=db_path,
        brand_config=brand_config,
        user_id=user_id,
        feature_code="auto_format_docx",
        quantity=1,
        reference_id=f"{project_id}:export:{profile.code}",
        description=f"Ekspor 1-Klik Word Utuh Bab I-V ({profile.campusName})",
    )

    # 3. Simpan riwayat dokumen ekspor (doc_type='formatted_docx')
    doc_id = str(uuid.uuid4())
    now = utc_now_iso()
    meta_blob = json.dumps(
        {
            "campus_code": profile.code,
            "campus_name": profile.campusName,
            "chapter_count": formatted.chapter_count,
            "reference_count": len(project.references),
        },
        ensure_ascii=False,
    )
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO documents (
                id, project_id, user_id, doc_type, file_name, storage_path,
                mime_type, file_size_bytes, status, metadata_json, created_at
            )
            VALUES (?, ?, ?, 'formatted_docx', ?, ?, ?, ?, 'ready', ?, ?)
            """,
            (
                doc_id,
                project_id,
                user_id,
                formatted.output_filename,
                f"studio://{project_id}/exports/{doc_id}/{formatted.output_filename}",
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                len(formatted.content),
                meta_blob,
                now,
            ),
        )
        conn.execute("UPDATE projects SET updated_at = ? WHERE id = ?", (now, project_id))
        conn.commit()

    return formatted, receipt
