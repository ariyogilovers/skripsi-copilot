"""Deterministic python-docx academic formatter supporting 10 Indonesian campuses + custom mode."""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from typing import List, Optional, Tuple

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.schemas.models import CampusProfile, CampusProfilesConfig, MarginConfig

MAX_DOCX_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB

CHAPTER_HEADING_RE = re.compile(
    r"^\s*BAB\s+(?:[IVXLCDM]+|\d+)\b.*$",
    re.IGNORECASE,
)
SUBHEADING_RE = re.compile(r"^\s*\d+\.\d+(?:\.\d+)?\s+\S.*$")
FRONT_SECTION_HEADING_RE = re.compile(
    r"^\s*(ABSTRAK|ABSTRACT|KATA\s+PENGANTAR|LEMBAR\s+PENGESAHAN|DAFTAR\s+ISI|DAFTAR\s+TABEL|DAFTAR\s+GAMBAR)\s*$",
    re.IGNORECASE,
)


class FormatterError(Exception):
    """Base error for DOCX formatting operations."""


class InvalidDocxError(FormatterError):
    """Raised when uploaded file is missing, oversized, non-.docx, or corrupted."""


class InvalidProfileError(FormatterError):
    """Raised when campus code or custom formatting parameters are invalid."""


@dataclass(frozen=True)
class FormattedDocxResult:
    content: bytes
    campus_code: str
    campus_name: str
    output_filename: str
    chapter_count: int
    paragraph_count: int


def resolve_format_profile(
    config: CampusProfilesConfig,
    campus_code: str,
    margin_top_cm: Optional[float] = None,
    margin_left_cm: Optional[float] = None,
    margin_bottom_cm: Optional[float] = None,
    margin_right_cm: Optional[float] = None,
    font_name: Optional[str] = None,
    font_size_pt: Optional[int] = None,
    line_spacing: Optional[float] = None,
) -> CampusProfile:
    normalized = (campus_code or "").strip().lower()
    if normalized == "custom":
        defaults = config.customModeDefaults
        constraints = config.customConstraints

        top = defaults.marginsCm.top if margin_top_cm is None else float(margin_top_cm)
        left = defaults.marginsCm.left if margin_left_cm is None else float(margin_left_cm)
        bottom = defaults.marginsCm.bottom if margin_bottom_cm is None else float(margin_bottom_cm)
        right = defaults.marginsCm.right if margin_right_cm is None else float(margin_right_cm)
        for label, val in (("atas", top), ("kiri", left), ("bawah", bottom), ("kanan", right)):
            if not (constraints.marginMinCm <= val <= constraints.marginMaxCm):
                raise InvalidProfileError(
                    f"Margin {label} harus berada di antara {constraints.marginMinCm} cm hingga {constraints.marginMaxCm} cm."
                )

        chosen_font = (font_name or defaults.fontName).strip()
        if chosen_font not in constraints.allowedFonts:
            allowed_str = ", ".join(constraints.allowedFonts)
            raise InvalidProfileError(
                f"Jenis huruf '{chosen_font}' belum didukung. Pilih salah satu: {allowed_str}."
            )

        chosen_size = defaults.fontSizePt if font_size_pt is None else int(font_size_pt)
        if not (constraints.fontSizeMinPt <= chosen_size <= constraints.fontSizeMaxPt):
            raise InvalidProfileError(
                f"Ukuran huruf harus antara {constraints.fontSizeMinPt} pt sampai {constraints.fontSizeMaxPt} pt."
            )

        chosen_spacing = defaults.lineSpacing if line_spacing is None else float(line_spacing)
        if not (constraints.lineSpacingMin <= chosen_spacing <= constraints.lineSpacingMax):
            raise InvalidProfileError(
                f"Spasi baris harus antara {constraints.lineSpacingMin} sampai {constraints.lineSpacingMax}."
            )

        return CampusProfile(
            code="custom",
            campusName="Pengaturan Format Bebas (Custom)",
            shortName="Custom",
            degreeLevel="S1",
            paperSize=defaults.paperSize,
            paperWidthCm=defaults.paperWidthCm,
            paperHeightCm=defaults.paperHeightCm,
            marginsCm=MarginConfig(top=top, left=left, bottom=bottom, right=right),
            fontName=chosen_font,
            fontSizePt=chosen_size,
            headingSizePt=min(16, chosen_size + 2),
            lineSpacing=chosen_spacing,
            firstLineIndentCm=defaults.firstLineIndentCm,
            frontMatterPageNumber=defaults.frontMatterPageNumber,
            bodyPageNumber=defaults.bodyPageNumber,
            guidelineNote=(
                f"Format bebas: A4, margin {left:g}-{top:g}-{right:g}-{bottom:g} cm, "
                f"{chosen_font} {chosen_size} pt, spasi {chosen_spacing:g}."
            ),
        )

    for campus in config.campuses:
        if campus.code.lower() == normalized:
            return campus

    raise InvalidProfileError(
        f"Kode pedoman kampus '{campus_code}' tidak ditemukan. Pilih salah satu dari 10 kampus atau mode 'custom'."
    )


def validate_docx_upload(filename: str, content: bytes) -> None:
    if not filename or not filename.lower().endswith(".docx"):
        raise InvalidDocxError(
            "Format file belum didukung. Fitur Auto-Format saat ini menerima file Microsoft Word berakhiran .docx."
        )
    if not content:
        raise InvalidDocxError("File Word yang diunggah kosong. Silakan pilih file .docx yang berisi naskah.")
    if len(content) > MAX_DOCX_SIZE_BYTES:
        raise InvalidDocxError(
            "Ukuran file melebihi batas (maksimal 10 MB). Coba kompres gambar di Word terlebih dahulu atau unggah per bab."
        )
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            if "word/document.xml" not in archive.namelist():
                raise InvalidDocxError(
                    "File Word ini tidak valid atau rusak. Simpan ulang sebagai .docx di Microsoft Word lalu unggah kembali."
                )
    except zipfile.BadZipFile as exc:
        raise InvalidDocxError(
            "File Word ini tidak bisa dibaca. Pastikan file bukan .doc lama/PDF dan tidak dikunci kata sandi."
        ) from exc


def _set_run_font(run, font_name: str, size_pt: int, bold: bool = False) -> None:
    run.font.name = font_name
    run.font.size = Pt(size_pt)
    run.bold = bold
    run.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    r_pr = run._r.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    r_fonts.set(qn("w:ascii"), font_name)
    r_fonts.set(qn("w:hAnsi"), font_name)
    r_fonts.set(qn("w:cs"), font_name)
    r_fonts.set(qn("w:eastAsia"), font_name)


def _configure_style_font(style, font_name: str, size_pt: int, bold: bool = False) -> None:
    style.font.name = font_name
    style.font.size = Pt(size_pt)
    style.font.bold = bold
    style.font.color.rgb = RGBColor(0x00, 0x00, 0x00)
    r_pr = style.element.get_or_add_rPr()
    r_fonts = r_pr.find(qn("w:rFonts"))
    if r_fonts is None:
        r_fonts = OxmlElement("w:rFonts")
        r_pr.insert(0, r_fonts)
    r_fonts.set(qn("w:ascii"), font_name)
    r_fonts.set(qn("w:hAnsi"), font_name)
    r_fonts.set(qn("w:cs"), font_name)
    r_fonts.set(qn("w:eastAsia"), font_name)


def _apply_section_geometry(section, profile: CampusProfile) -> None:
    section.page_width = Cm(profile.paperWidthCm)
    section.page_height = Cm(profile.paperHeightCm)
    section.top_margin = Cm(profile.marginsCm.top)
    section.left_margin = Cm(profile.marginsCm.left)
    section.bottom_margin = Cm(profile.marginsCm.bottom)
    section.right_margin = Cm(profile.marginsCm.right)
    section.header_distance = Cm(1.25)
    section.footer_distance = Cm(1.25)


def _set_section_page_number_type(section, num_fmt: str, start: int = 1) -> None:
    sect_pr = section._sectPr
    for existing in sect_pr.findall(qn("w:pgNumType")):
        sect_pr.remove(existing)
    pg_num_type = OxmlElement("w:pgNumType")
    pg_num_type.set(qn("w:fmt"), num_fmt)
    pg_num_type.set(qn("w:start"), str(start))
    sect_pr.append(pg_num_type)


def _add_word_field(paragraph, instruction: str, font_name: str, size_pt: int, placeholder: str = "") -> None:
    run_begin = paragraph.add_run()
    _set_run_font(run_begin, font_name, size_pt)
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    run_begin._r.append(fld_begin)

    run_instr = paragraph.add_run()
    _set_run_font(run_instr, font_name, size_pt)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = f" {instruction} "
    run_instr._r.append(instr)

    run_sep = paragraph.add_run()
    _set_run_font(run_sep, font_name, size_pt)
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    run_sep._r.append(fld_sep)

    if placeholder:
        run_placeholder = paragraph.add_run(placeholder)
        _set_run_font(run_placeholder, font_name, size_pt)

    run_end = paragraph.add_run()
    _set_run_font(run_end, font_name, size_pt)
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    run_end._r.append(fld_end)


def _enable_update_fields_on_open(doc: Document) -> None:
    settings_el = doc.settings.element
    for existing in settings_el.findall(qn("w:updateFields")):
        settings_el.remove(existing)
    update_fields = OxmlElement("w:updateFields")
    update_fields.set(qn("w:val"), "true")
    settings_el.append(update_fields)


def _clear_header_footer(container) -> None:
    for paragraph in list(container.paragraphs):
        paragraph.text = ""


def _configure_front_matter_numbering(section, profile: CampusProfile) -> None:
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False
    section.different_first_page_header_footer = False
    _clear_header_footer(section.header)
    _clear_header_footer(section.footer)

    _set_section_page_number_type(section, profile.frontMatterPageNumber.format, start=1)
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _add_word_field(p, "PAGE", profile.fontName, max(10, profile.fontSizePt - 1))


def _configure_body_numbering(section, profile: CampusProfile) -> None:
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False
    _clear_header_footer(section.header)
    _clear_header_footer(section.footer)

    _set_section_page_number_type(section, profile.bodyPageNumber.format, start=1)
    num_size = max(10, profile.fontSizePt - 1)

    if profile.bodyPageNumber.position == "top_right":
        section.different_first_page_header_footer = True
        _clear_header_footer(section.first_page_header)
        _clear_header_footer(section.first_page_footer)

        p_first = section.first_page_footer.paragraphs[0]
        p_first.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _add_word_field(p_first, "PAGE", profile.fontName, num_size)

        p_hdr = section.header.paragraphs[0]
        p_hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        _add_word_field(p_hdr, "PAGE", profile.fontName, num_size)
    else:
        section.different_first_page_header_footer = False
        p_ftr = section.footer.paragraphs[0]
        p_ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _add_word_field(p_ftr, "PAGE", profile.fontName, num_size)


def _split_front_and_body_paragraphs(paragraphs: List[str]) -> Tuple[List[str], List[str]]:
    first_chapter_idx: Optional[int] = None
    for idx, text in enumerate(paragraphs):
        if CHAPTER_HEADING_RE.match(text):
            first_chapter_idx = idx
            break

    if first_chapter_idx is None:
        return [], paragraphs
    return paragraphs[:first_chapter_idx], paragraphs[first_chapter_idx:]


def _build_safe_output_filename(original_filename: str, campus_code: str) -> str:
    stem = original_filename.rsplit(".", 1)[0]
    cleaned = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "naskah"
    return f"{cleaned}_rapi_{campus_code.lower()}.docx"


def format_docx_bytes(
    source_bytes: bytes,
    original_filename: str,
    profile: CampusProfile,
) -> FormattedDocxResult:
    """Parse an uploaded .docx and output a cleanly formatted academic .docx."""
    validate_docx_upload(original_filename, source_bytes)

    try:
        src_doc = Document(io.BytesIO(source_bytes))
    except Exception as exc:
        raise InvalidDocxError(
            "File Word ini tidak bisa dibaca. Pastikan file tidak rusak atau terkunci kata sandi."
        ) from exc

    raw_paragraphs = [p.text.strip() for p in src_doc.paragraphs if p.text and p.text.strip()]
    if not raw_paragraphs:
        raise InvalidDocxError(
            "Naskah Word tidak memiliki teks yang dapat dirapikan. Tambahkan minimal satu paragraf lalu coba lagi."
        )

    front_paragraphs, body_paragraphs = _split_front_and_body_paragraphs(raw_paragraphs)

    out_doc = Document()
    _enable_update_fields_on_open(out_doc)

    # Configure base styles cleanly
    normal_style = out_doc.styles["Normal"]
    _configure_style_font(normal_style, profile.fontName, profile.fontSizePt, bold=False)
    normal_style.paragraph_format.line_spacing = profile.lineSpacing
    normal_style.paragraph_format.space_before = Pt(0)
    normal_style.paragraph_format.space_after = Pt(6)
    normal_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    h1_style = out_doc.styles["Heading 1"]
    _configure_style_font(h1_style, profile.fontName, profile.headingSizePt, bold=True)
    h1_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
    h1_style.paragraph_format.line_spacing = profile.lineSpacing
    h1_style.paragraph_format.space_before = Pt(0)
    h1_style.paragraph_format.space_after = Pt(12)

    h2_style = out_doc.styles["Heading 2"]
    _configure_style_font(h2_style, profile.fontName, profile.fontSizePt, bold=True)
    h2_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h2_style.paragraph_format.line_spacing = profile.lineSpacing
    h2_style.paragraph_format.space_before = Pt(10)
    h2_style.paragraph_format.space_after = Pt(6)

    # --- SECTION 1: Front Matter (Roman page numbers: i, ii, iii) ---
    front_section = out_doc.sections[0]
    _apply_section_geometry(front_section, profile)
    _configure_front_matter_numbering(front_section, profile)

    if front_paragraphs:
        for text in front_paragraphs:
            if FRONT_SECTION_HEADING_RE.match(text):
                p = out_doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                p.paragraph_format.line_spacing = profile.lineSpacing
                p.paragraph_format.space_after = Pt(12)
                run = p.add_run(text.upper())
                _set_run_font(run, profile.fontName, profile.headingSizePt, bold=True)
            else:
                p = out_doc.add_paragraph()
                p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                p.paragraph_format.line_spacing = profile.lineSpacing
                p.paragraph_format.first_line_indent = Cm(profile.firstLineIndentCm)
                p.paragraph_format.space_after = Pt(6)
                run = p.add_run(text)
                _set_run_font(run, profile.fontName, profile.fontSizePt, bold=False)
        out_doc.add_page_break()

    # Automatic Table of Contents page inside Front Matter section
    toc_title = out_doc.add_paragraph()
    toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_title.paragraph_format.line_spacing = profile.lineSpacing
    toc_title.paragraph_format.space_after = Pt(12)
    toc_title_run = toc_title.add_run("DAFTAR ISI")
    _set_run_font(toc_title_run, profile.fontName, profile.headingSizePt, bold=True)

    toc_field_para = out_doc.add_paragraph()
    toc_field_para.alignment = WD_ALIGN_PARAGRAPH.LEFT
    toc_field_para.paragraph_format.line_spacing = 1.15
    _add_word_field(
        toc_field_para,
        'TOC \\o "1-3" \\h \\z \\u',
        profile.fontName,
        profile.fontSizePt,
        placeholder="Klik kanan lalu pilih Update Field di Microsoft Word untuk memperbarui Daftar Isi otomatis.",
    )

    # --- SECTION 2: Main Body starting from BAB I (Arabic page numbers: 1, 2, 3) ---
    body_section = out_doc.add_section(WD_SECTION.NEW_PAGE)
    _apply_section_geometry(body_section, profile)
    _configure_body_numbering(body_section, profile)

    chapter_count = 0
    if not any(CHAPTER_HEADING_RE.match(line) for line in body_paragraphs):
        h = out_doc.add_heading("", level=1)
        h.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = h.add_run("BAB I PENDAHULUAN")
        _set_run_font(run, profile.fontName, profile.headingSizePt, bold=True)
        chapter_count = 1

    for text in body_paragraphs:
        if CHAPTER_HEADING_RE.match(text):
            if chapter_count > 0:
                out_doc.add_page_break()
            chapter_count += 1
            h = out_doc.add_heading("", level=1)
            h.alignment = WD_ALIGN_PARAGRAPH.CENTER
            h.paragraph_format.line_spacing = profile.lineSpacing
            h.paragraph_format.space_before = Pt(0)
            h.paragraph_format.space_after = Pt(12)
            run = h.add_run(text.upper())
            _set_run_font(run, profile.fontName, profile.headingSizePt, bold=True)
        elif SUBHEADING_RE.match(text):
            h2 = out_doc.add_heading("", level=2)
            h2.alignment = WD_ALIGN_PARAGRAPH.LEFT
            h2.paragraph_format.line_spacing = profile.lineSpacing
            h2.paragraph_format.first_line_indent = Cm(0)
            h2.paragraph_format.space_before = Pt(10)
            h2.paragraph_format.space_after = Pt(6)
            run = h2.add_run(text)
            _set_run_font(run, profile.fontName, profile.fontSizePt, bold=True)
        else:
            p = out_doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.line_spacing = profile.lineSpacing
            p.paragraph_format.first_line_indent = Cm(profile.firstLineIndentCm)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(6)
            run = p.add_run(text)
            _set_run_font(run, profile.fontName, profile.fontSizePt, bold=False)

    buf = io.BytesIO()
    out_doc.save(buf)
    output_bytes = buf.getvalue()

    return FormattedDocxResult(
        content=output_bytes,
        campus_code=profile.code,
        campus_name=profile.campusName,
        output_filename=_build_safe_output_filename(original_filename, profile.code),
        chapter_count=chapter_count,
        paragraph_count=len(raw_paragraphs),
    )
