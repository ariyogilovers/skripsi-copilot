"""Deterministic python-docx academic formatter supporting 10 Indonesian campuses + custom mode."""

from __future__ import annotations

import io
import re
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any, List, Optional, Tuple

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

from app.schemas.models import CampusProfile, CampusProfilesConfig, MarginConfig, ProjectDetailResponse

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


def _set_run_font_styled(
    run,
    font_name: str,
    size_pt: int,
    bold: bool = False,
    italic: bool = False,
    underline: bool = False,
) -> None:
    _set_run_font(run, font_name, size_pt, bold=bold)
    run.italic = italic
    run.underline = underline


def _set_table_borders(table) -> None:
    tbl_pr = table._tbl.tblPr
    for existing in tbl_pr.findall(qn("w:tblBorders")):
        tbl_pr.remove(existing)
    borders = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "4")
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), "CBD5E1")
        borders.append(el)
    tbl_pr.append(borders)


def _shade_table_cell(cell, fill_hex: str = "F1F5F9") -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    for existing in tc_pr.findall(qn("w:shd")):
        tc_pr.remove(existing)
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill_hex)
    tc_pr.append(shd)


class _TiptapHtmlBlockParser(HTMLParser):
    """Lightweight stdlib HTML parser converting Tiptap HTML (h1/h2/h3/p/ul/ol/li/table) into structured blocks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.blocks: List[dict[str, Any]] = []
        self._block_tag: Optional[str] = None
        self._runs: List[Tuple[str, bool, bool, bool]] = []
        self._bold_depth = 0
        self._italic_depth = 0
        self._underline_depth = 0
        self._list_stack: List[str] = []
        self._ol_counters: List[int] = []
        self._in_table = False
        self._table_rows: List[Tuple[bool, List[str]]] = []
        self._current_row_cells: List[str] = []
        self._current_row_is_header = False
        self._in_cell = False
        self._cell_buf: List[str] = []

    def _flush_block(self) -> None:
        if self._block_tag is None:
            return
        merged_text = "".join(t for t, _, _, _ in self._runs).strip()
        if merged_text:
            self.blocks.append(
                {
                    "kind": self._block_tag,
                    "runs": list(self._runs),
                    "list_type": self._list_stack[-1] if self._list_stack else None,
                    "list_index": self._ol_counters[-1] if (self._list_stack and self._list_stack[-1] == "ol" and self._ol_counters) else None,
                }
            )
        self._block_tag = None
        self._runs = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        if t == "table":
            self._flush_block()
            self._in_table = True
            self._table_rows = []
            return
        if self._in_table:
            if t == "tr":
                self._current_row_cells = []
                self._current_row_is_header = False
            elif t in ("th", "td"):
                self._in_cell = True
                self._cell_buf = []
                if t == "th":
                    self._current_row_is_header = True
            return

        if t in ("ul", "ol"):
            self._flush_block()
            self._list_stack.append(t)
            if t == "ol":
                self._ol_counters.append(0)
        elif t == "li":
            self._flush_block()
            if self._list_stack and self._list_stack[-1] == "ol" and self._ol_counters:
                self._ol_counters[-1] += 1
            self._block_tag = "li"
            self._runs = []
        elif t in ("h1", "h2", "h3", "p", "blockquote"):
            if self._block_tag != "li":
                self._flush_block()
                self._block_tag = t
                self._runs = []
        elif t in ("strong", "b"):
            self._bold_depth += 1
        elif t in ("em", "i"):
            self._italic_depth += 1
        elif t == "u":
            self._underline_depth += 1
        elif t == "br":
            if self._block_tag is not None:
                self._runs.append(("\n", self._bold_depth > 0, self._italic_depth > 0, self._underline_depth > 0))

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "table" and self._in_table:
            if self._table_rows:
                self.blocks.append({"kind": "table", "rows": list(self._table_rows)})
            self._in_table = False
            self._table_rows = []
            return
        if self._in_table:
            if t in ("th", "td") and self._in_cell:
                cell_text = re.sub(r"\s+", " ", "".join(self._cell_buf)).strip()
                self._current_row_cells.append(cell_text)
                self._in_cell = False
                self._cell_buf = []
            elif t == "tr":
                if self._current_row_cells:
                    self._table_rows.append((self._current_row_is_header, list(self._current_row_cells)))
                self._current_row_cells = []
            return

        if t in ("strong", "b"):
            self._bold_depth = max(0, self._bold_depth - 1)
        elif t in ("em", "i"):
            self._italic_depth = max(0, self._italic_depth - 1)
        elif t == "u":
            self._underline_depth = max(0, self._underline_depth - 1)
        elif t in ("h1", "h2", "h3", "p", "blockquote"):
            if self._block_tag == t:
                self._flush_block()
        elif t == "li":
            if self._block_tag == "li":
                self._flush_block()
        elif t in ("ul", "ol"):
            self._flush_block()
            if self._list_stack:
                popped = self._list_stack.pop()
                if popped == "ol" and self._ol_counters:
                    self._ol_counters.pop()

    def handle_data(self, data: str) -> None:
        if not data:
            return
        if self._in_table:
            if self._in_cell:
                self._cell_buf.append(data)
            return
        if self._block_tag is None:
            if data.strip():
                self._block_tag = "p"
                self._runs = [(data, self._bold_depth > 0, self._italic_depth > 0, self._underline_depth > 0)]
            return
        self._runs.append((data, self._bold_depth > 0, self._italic_depth > 0, self._underline_depth > 0))


def _render_tiptap_html_into_doc(
    out_doc: Document,
    content_html: str,
    content_text: str,
    profile: CampusProfile,
    chapter_code: str,
    chapter_title: str,
) -> int:
    """Render Tiptap HTML blocks (or plain text fallback) into python-docx paragraphs & tables."""
    rendered_count = 0
    if content_html and content_html.strip():
        parser = _TiptapHtmlBlockParser()
        parser.feed(content_html)
        parser.close()
        parser._flush_block()
        blocks = parser.blocks
    else:
        blocks = []
        for raw_p in re.split(r"\n\s*\n+", (content_text or "").strip()):
            cleaned = raw_p.strip()
            if cleaned:
                blocks.append({"kind": "p", "runs": [(cleaned, False, False, False)]})

    expected_ch_upper = f"{chapter_code} {chapter_title}".strip().upper()
    first_block = True

    for block in blocks:
        kind = block["kind"]
        if kind == "table":
            rows = block["rows"]
            if not rows:
                continue
            max_cols = max(len(cells) for _, cells in rows)
            if max_cols <= 0:
                continue
            tbl = out_doc.add_table(rows=len(rows), cols=max_cols)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            _set_table_borders(tbl)
            table_font_pt = max(9, profile.fontSizePt - 1)
            for r_idx, (is_hdr, cells) in enumerate(rows):
                row_obj = tbl.rows[r_idx]
                for c_idx in range(max_cols):
                    cell_text = cells[c_idx] if c_idx < len(cells) else ""
                    cell = row_obj.cells[c_idx]
                    p = cell.paragraphs[0]
                    p.alignment = WD_ALIGN_PARAGRAPH.CENTER if (is_hdr or c_idx > 0) else WD_ALIGN_PARAGRAPH.LEFT
                    p.paragraph_format.line_spacing = 1.15
                    p.paragraph_format.space_before = Pt(2)
                    p.paragraph_format.space_after = Pt(2)
                    run = p.add_run(cell_text)
                    _set_run_font_styled(run, profile.fontName, table_font_pt, bold=is_hdr)
                    if is_hdr:
                        _shade_table_cell(cell, "F1F5F9")
            spacer = out_doc.add_paragraph()
            spacer.paragraph_format.space_before = Pt(0)
            spacer.paragraph_format.space_after = Pt(4)
            rendered_count += 1
            first_block = False
            continue

        runs: List[Tuple[str, bool, bool, bool]] = block.get("runs", [])
        plain_joined = re.sub(r"\s+", " ", "".join(t for t, _, _, _ in runs)).strip()
        if not plain_joined:
            continue

        # Avoid duplicating the exact BAB X chapter heading if student typed it inside Tiptap
        if first_block and kind in ("h1", "h2") and (
            plain_joined.upper() == expected_ch_upper
            or plain_joined.upper() == chapter_code.strip().upper()
        ):
            first_block = False
            continue
        first_block = False

        if kind in ("h1", "h2"):
            h2 = out_doc.add_heading("", level=2)
            h2.alignment = WD_ALIGN_PARAGRAPH.LEFT
            h2.paragraph_format.line_spacing = profile.lineSpacing
            h2.paragraph_format.first_line_indent = Cm(0)
            h2.paragraph_format.space_before = Pt(10)
            h2.paragraph_format.space_after = Pt(6)
            run = h2.add_run(plain_joined)
            _set_run_font_styled(run, profile.fontName, profile.fontSizePt, bold=True)
            rendered_count += 1
        elif kind == "h3":
            h3 = out_doc.add_heading("", level=3)
            h3.alignment = WD_ALIGN_PARAGRAPH.LEFT
            h3.paragraph_format.line_spacing = profile.lineSpacing
            h3.paragraph_format.first_line_indent = Cm(0)
            h3.paragraph_format.space_before = Pt(8)
            h3.paragraph_format.space_after = Pt(4)
            run = h3.add_run(plain_joined)
            _set_run_font_styled(run, profile.fontName, profile.fontSizePt, bold=True)
            rendered_count += 1
        elif kind == "li":
            p = out_doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.line_spacing = profile.lineSpacing
            p.paragraph_format.left_indent = Cm(1.0)
            p.paragraph_format.first_line_indent = Cm(-0.4)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(4)
            prefix = (
                f"{block['list_index']}. "
                if block.get("list_type") == "ol" and block.get("list_index")
                else "• "
            )
            p_run = p.add_run(prefix)
            _set_run_font_styled(p_run, profile.fontName, profile.fontSizePt, bold=False)
            for text_part, is_b, is_i, is_u in runs:
                cleaned_part = re.sub(r"\s+", " ", text_part)
                if not cleaned_part:
                    continue
                r = p.add_run(cleaned_part)
                _set_run_font_styled(r, profile.fontName, profile.fontSizePt, bold=is_b, italic=is_i, underline=is_u)
            rendered_count += 1
        else:
            p = out_doc.add_paragraph()
            p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p.paragraph_format.line_spacing = profile.lineSpacing
            p.paragraph_format.first_line_indent = Cm(profile.firstLineIndentCm)
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(6)
            for text_part, is_b, is_i, is_u in runs:
                cleaned_part = re.sub(r"[ \t\r\f\v]+", " ", text_part)
                if not cleaned_part:
                    continue
                r = p.add_run(cleaned_part)
                _set_run_font_styled(r, profile.fontName, profile.fontSizePt, bold=is_b, italic=is_i, underline=is_u)
            rendered_count += 1

    return rendered_count


def _format_reference_line(ref, citation_style: str) -> str:
    style_upper = (citation_style or "APA7").strip().upper()
    if style_upper == "IEEE" and ref.citationIeee:
        return ref.citationIeee
    if style_upper == "HARVARD" and ref.citationHarvard:
        return ref.citationHarvard
    if ref.citationApa7:
        return ref.citationApa7
    authors_str = ", ".join(ref.authors) if ref.authors else "Penulis"
    year_str = str(ref.year) if ref.year else "n.d."
    journal_str = f" {ref.journalName}." if ref.journalName else ""
    return f"{authors_str} ({year_str}). {ref.title}.{journal_str} {ref.doiUrl}".strip()


def build_studio_project_docx(
    project: ProjectDetailResponse,
    profile: CampusProfile,
) -> FormattedDocxResult:
    """Assemble full Studio project (Cover, Kata Pengantar, TOC, BAB I-V, Daftar Pustaka) using H2 Campus Engine."""
    out_doc = Document()
    _enable_update_fields_on_open(out_doc)

    # Configure base styles matching H2 Campus Engine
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

    h3_style = out_doc.styles["Heading 3"]
    _configure_style_font(h3_style, profile.fontName, profile.fontSizePt, bold=True)
    h3_style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
    h3_style.paragraph_format.line_spacing = profile.lineSpacing
    h3_style.paragraph_format.space_before = Pt(8)
    h3_style.paragraph_format.space_after = Pt(4)

    # --- SECTION 1: Front Matter (Roman page numbers: i, ii, iii) ---
    front_section = out_doc.sections[0]
    _apply_section_geometry(front_section, profile)
    _configure_front_matter_numbering(front_section, profile)

    # 1. Halaman Judul / Sampul (Cover) menggunakan data nyata frontMatter
    fm = project.frontMatter
    work_label = (
        "TESIS"
        if project.degreeLevel.upper() == "S2"
        else ("KARYA TULIS ILMIAH" if project.degreeLevel.upper() == "KTI" else "SKRIPSI")
    )
    p_cover_label = out_doc.add_paragraph()
    p_cover_label.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cover_label.paragraph_format.space_before = Pt(20)
    p_cover_label.paragraph_format.space_after = Pt(16)
    _set_run_font(p_cover_label.add_run(work_label), profile.fontName, profile.headingSizePt, bold=True)

    p_cover_title = out_doc.add_paragraph()
    p_cover_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cover_title.paragraph_format.line_spacing = profile.lineSpacing
    p_cover_title.paragraph_format.space_after = Pt(22)
    _set_run_font(p_cover_title.add_run(project.title.upper()), profile.fontName, profile.headingSizePt, bold=True)

    p_purpose = out_doc.add_paragraph()
    p_purpose.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_purpose.paragraph_format.space_after = Pt(24)
    _set_run_font(
        p_purpose.add_run(
            f"Diajukan untuk Memenuhi Sebagian Persyaratan Memperoleh Gelar Akademik Jenjang {project.degreeLevel}"
        ),
        profile.fontName,
        profile.fontSizePt,
        bold=False,
    )

    author_display = (fm.authorName or "").strip() or "[Nama Lengkap Mahasiswa]"
    student_id_display = (fm.studentId or "").strip() or "[Isi NIM Anda]"

    p_author = out_doc.add_paragraph()
    p_author.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_author.paragraph_format.line_spacing = 1.35
    p_author.paragraph_format.space_after = Pt(22)
    _set_run_font(
        p_author.add_run(f"Disusun oleh:\n{author_display}\nNIM: {student_id_display}"),
        profile.fontName,
        profile.fontSizePt,
        bold=True,
    )

    advisor1_display = (fm.advisor1 or "").strip()
    advisor2_display = (fm.advisor2 or "").strip()
    if advisor1_display or advisor2_display:
        advisor_lines = ["Dosen Pembimbing:"]
        if advisor1_display:
            advisor_lines.append(
                f"Pembimbing I: {advisor1_display}" if advisor2_display else advisor1_display
            )
        if advisor2_display:
            advisor_lines.append(f"Pembimbing II: {advisor2_display}")
        p_advisor = out_doc.add_paragraph()
        p_advisor.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_advisor.paragraph_format.line_spacing = 1.3
        p_advisor.paragraph_format.space_after = Pt(22)
        _set_run_font(
            p_advisor.add_run("\n".join(advisor_lines)),
            profile.fontName,
            profile.fontSizePt,
            bold=False,
        )

    p_campus = out_doc.add_paragraph()
    p_campus.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_campus.paragraph_format.line_spacing = 1.35
    p_campus.paragraph_format.space_before = Pt(28)
    institution_lines: List[str] = []
    if project.major and project.major.strip():
        institution_lines.append(f"PROGRAM STUDI {project.major.strip().upper()}")
    if fm.faculty and fm.faculty.strip():
        institution_lines.append(fm.faculty.strip().upper())
    university_display = (fm.university or "").strip() or profile.campusName
    institution_lines.append(university_display.upper())
    if fm.city and fm.city.strip():
        institution_lines.append(fm.city.strip().upper())
    year_display = (fm.year or "").strip() or "2026"
    institution_lines.append(year_display)
    _set_run_font(
        p_campus.add_run("\n".join(institution_lines)),
        profile.fontName,
        profile.fontSizePt,
        bold=True,
    )

    out_doc.add_page_break()

    # 2. Kata Pengantar (Heading 1 agar masuk TOC otomatis + HTML hasil suntingan mahasiswa)
    kp_title = out_doc.add_heading("", level=1)
    kp_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    kp_title.paragraph_format.line_spacing = profile.lineSpacing
    kp_title.paragraph_format.space_before = Pt(0)
    kp_title.paragraph_format.space_after = Pt(12)
    _set_run_font(kp_title.add_run("KATA PENGANTAR"), profile.fontName, profile.headingSizePt, bold=True)

    kp_rendered = _render_tiptap_html_into_doc(
        out_doc=out_doc,
        content_html=fm.kataPengantarHtml or "",
        content_text="",
        profile=profile,
        chapter_code="KATA PENGANTAR",
        chapter_title="",
    )
    if kp_rendered == 0:
        kp_fallback = out_doc.add_paragraph()
        kp_fallback.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        kp_fallback.paragraph_format.line_spacing = profile.lineSpacing
        kp_fallback.paragraph_format.first_line_indent = Cm(profile.firstLineIndentCm)
        _set_run_font(
            kp_fallback.add_run(
                f'Puji syukur penulis panjatkan ke hadirat Tuhan Yang Maha Esa atas tersusunnya naskah {work_label.title()} '
                f'berjudul "{project.title}" pada Program Studi {project.major or "[Program Studi]"}. '
                "Naskah ini disusun sebagai bentuk tanggung jawab akademik dan karya orisinal penulis."
            ),
            profile.fontName,
            profile.fontSizePt,
        )

    # Tanda tangan Kata Pengantar (Kota, Tahun & Nama Penulis)
    city_clean = (fm.city or "").strip()
    sign_date_line = f"{city_clean}, {year_display}" if city_clean else year_display
    p_kp_sign = out_doc.add_paragraph()
    p_kp_sign.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p_kp_sign.paragraph_format.line_spacing = 1.25
    p_kp_sign.paragraph_format.space_before = Pt(16)
    _set_run_font(
        p_kp_sign.add_run(f"{sign_date_line}\nPenulis,\n\n\n{author_display}"),
        profile.fontName,
        profile.fontSizePt,
        bold=False,
    )

    out_doc.add_page_break()

    # 3. Daftar Isi (TOC Field + updateFields)
    toc_title = out_doc.add_paragraph()
    toc_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    toc_title.paragraph_format.line_spacing = profile.lineSpacing
    toc_title.paragraph_format.space_after = Pt(12)
    _set_run_font(toc_title.add_run("DAFTAR ISI"), profile.fontName, profile.headingSizePt, bold=True)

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

    total_blocks = 0
    chapters_sorted = sorted(project.chapters, key=lambda c: c.chapterNumber)
    for idx, ch in enumerate(chapters_sorted):
        if idx > 0:
            out_doc.add_page_break()

        chapter_heading_title = (
            "PENUTUP"
            if ch.chapterNumber == 5 and not (ch.title or "").strip()
            else (ch.title or "").strip()
        )
        h1 = out_doc.add_heading("", level=1)
        h1.alignment = WD_ALIGN_PARAGRAPH.CENTER
        h1.paragraph_format.line_spacing = profile.lineSpacing
        h1.paragraph_format.space_before = Pt(0)
        h1.paragraph_format.space_after = Pt(12)
        _set_run_font(
            h1.add_run(f"{ch.chapterCode} {chapter_heading_title}".upper()),
            profile.fontName,
            profile.headingSizePt,
            bold=True,
        )

        rendered = _render_tiptap_html_into_doc(
            out_doc=out_doc,
            content_html=ch.contentHtml,
            content_text=ch.contentText,
            profile=profile,
            chapter_code=ch.chapterCode,
            chapter_title=ch.title,
        )
        total_blocks += rendered

        if rendered == 0:
            if ch.outline.subchapters:
                for sub in ch.outline.subchapters:
                    h2 = out_doc.add_heading("", level=2)
                    h2.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    h2.paragraph_format.line_spacing = profile.lineSpacing
                    _set_run_font(h2.add_run(f"{sub.code} {sub.title}"), profile.fontName, profile.fontSizePt, bold=True)
                    p_sub = out_doc.add_paragraph()
                    p_sub.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                    p_sub.paragraph_format.line_spacing = profile.lineSpacing
                    p_sub.paragraph_format.first_line_indent = Cm(profile.firstLineIndentCm)
                    _set_run_font(
                        p_sub.add_run(f"[Lengkapi uraian subbab ini: {sub.guidance}]"),
                        profile.fontName,
                        profile.fontSizePt,
                    )
                    total_blocks += 1
            else:
                p_empty = out_doc.add_paragraph()
                p_empty.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                p_empty.paragraph_format.line_spacing = profile.lineSpacing
                p_empty.paragraph_format.first_line_indent = Cm(profile.firstLineIndentCm)
                _set_run_font(
                    p_empty.add_run("[Isi bab ini belum ditulis — lengkapi draf Anda di Skripsi Studio.]"),
                    profile.fontName,
                    profile.fontSizePt,
                )
                total_blocks += 1

    # --- DAFTAR PUSTAKA ---
    out_doc.add_page_break()
    dp_heading = out_doc.add_heading("", level=1)
    dp_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    dp_heading.paragraph_format.line_spacing = profile.lineSpacing
    dp_heading.paragraph_format.space_before = Pt(0)
    dp_heading.paragraph_format.space_after = Pt(12)
    _set_run_font(dp_heading.add_run("DAFTAR PUSTAKA"), profile.fontName, profile.headingSizePt, bold=True)

    if project.references:
        style_upper = project.citationStyle.upper()
        formatted_refs = [_format_reference_line(ref, style_upper) for ref in project.references]
        if style_upper != "IEEE":
            formatted_refs.sort(key=lambda s: s.lower())

        for ref_idx, ref_line in enumerate(formatted_refs, start=1):
            p_ref = out_doc.add_paragraph()
            p_ref.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            p_ref.paragraph_format.line_spacing = 1.15
            p_ref.paragraph_format.space_after = Pt(6)
            if style_upper == "IEEE":
                p_ref.paragraph_format.left_indent = Cm(0.8)
                p_ref.paragraph_format.first_line_indent = Cm(-0.8)
                line_text = ref_line if ref_line.startswith("[") else f"[{ref_idx}] {ref_line}"
            else:
                p_ref.paragraph_format.left_indent = Cm(1.27)
                p_ref.paragraph_format.first_line_indent = Cm(-1.27)
                line_text = ref_line
            _set_run_font(p_ref.add_run(line_text), profile.fontName, profile.fontSizePt)
            total_blocks += 1
    else:
        p_no_ref = out_doc.add_paragraph()
        p_no_ref.alignment = WD_ALIGN_PARAGRAPH.LEFT
        _set_run_font(
            p_no_ref.add_run(
                "[Belum ada referensi tersimpan. Tambahkan jurnal ber-DOI asli melalui tab Jurnal Asli di Skripsi Studio.]"
            ),
            profile.fontName,
            profile.fontSizePt,
        )

    buf = io.BytesIO()
    out_doc.save(buf)
    output_bytes = buf.getvalue()

    safe_title = re.sub(r"[^A-Za-z0-9_-]+", "_", project.title[:48]).strip("_") or "skripsi_studio"
    out_filename = f"{safe_title}_utuh_{profile.code.lower()}.docx"

    return FormattedDocxResult(
        content=output_bytes,
        campus_code=profile.code,
        campus_name=profile.campusName,
        output_filename=out_filename,
        chapter_count=len(chapters_sorted),
        paragraph_count=total_blocks,
    )
