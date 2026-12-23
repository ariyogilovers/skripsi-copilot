"""Deterministic spreadsheet (.csv / .xlsx) parser, statistical calculator, and Bab IV draft generator."""

from __future__ import annotations

import csv
import html as html_lib
import io
import math
import re
import statistics
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import openpyxl

from app.services.llm_adapter import (
    SPREADSHEET_ETHICAL_NOTICE,
    SpreadsheetNarrativeInput,
    generate_spreadsheet_narrative_content,
)

MAX_SPREADSHEET_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MIN_DATA_ROWS = 3
MAX_PREVIEW_ROWS = 10
DISCRETE_MAX_UNIQUE = 7

SAMPLES_DIR = Path(__file__).resolve().parent.parent / "data" / "samples"

SAMPLE_DATASETS: Dict[str, Dict[str, str]] = {
    "umkm_qris": {
        "file_name": "sample_kuesioner_umkm_qris.csv",
        "label": "[CONTOH UJI SIMULASI] Kuesioner UMKM & Kemudahan QRIS (30 Responden)",
    },
    "burnout_mahasiswa": {
        "file_name": "sample_kuesioner_burnout_mahasiswa.csv",
        "label": "[CONTOH UJI SIMULASI] Kuesioner Kelelahan Akademik & Kecemasan Skripsi (30 Responden)",
    },
}

NUMERIC_STRING_RE = re.compile(r"^[+-]?(?:\d+(?:\.\d+)?|\.\d+)$")
COMMA_DECIMAL_RE = re.compile(r"^[+-]?\d+,\d+$")


class SpreadsheetValidationError(Exception):
    """Raised when uploaded spreadsheet fails pre-credit validation (0 credits debited)."""


@dataclass(frozen=True)
class ParsedSpreadsheet:
    file_name: str
    mime_type: str
    file_size_bytes: int
    headers: List[str]
    rows: List[List[Any]]
    is_sample: bool = False
    sample_label: str = ""


def _humanize_column_name(col: str) -> str:
    cleaned = re.sub(r"[_\-]+", " ", (col or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return "Kolom"
    words = cleaned.split(" ")
    acronyms = {"qris", "umkm", "sd", "ipk", "nim", "id", "roi", "kpi", "sus"}
    return " ".join(w.upper() if w.lower() in acronyms else w.capitalize() for w in words)


def _parse_numeric_cell(value: Any) -> Optional[float]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        fval = float(value)
        return fval if math.isfinite(fval) else None
    text = str(value).strip()
    if not text:
        return None
    if NUMERIC_STRING_RE.match(text):
        fval = float(text)
        return fval if math.isfinite(fval) else None
    if COMMA_DECIMAL_RE.match(text):
        fval = float(text.replace(",", "."))
        return fval if math.isfinite(fval) else None
    return None


def _stringify_cell(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        if value.is_integer():
            return str(int(value))
        return f"{value:.4f}".rstrip("0").rstrip(".")
    return str(value).strip()


def _format_discrete_value(val: float) -> str:
    if float(val).is_integer():
        return str(int(val))
    return f"{val:.2f}".rstrip("0").rstrip(".")


def _normalize_headers(raw_headers: List[Any]) -> List[str]:
    headers: List[str] = []
    seen: Dict[str, int] = {}
    for idx, cell in enumerate(raw_headers, start=1):
        base = _stringify_cell(cell) or f"Kolom_{idx}"
        count = seen.get(base, 0)
        seen[base] = count + 1
        headers.append(base if count == 0 else f"{base}_{count + 1}")
    return headers


def _parse_csv_bytes(raw_bytes: bytes) -> Tuple[List[str], List[List[Any]]]:
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw_bytes.decode("latin-1")

    sample_chunk = text[:4096]
    delimiter = ","
    try:
        dialect = csv.Sniffer().sniff(sample_chunk, delimiters=",;\t")
        delimiter = dialect.delimiter
    except csv.Error:
        first_line = text.splitlines()[0] if text.splitlines() else ""
        if first_line.count(";") > first_line.count(","):
            delimiter = ";"

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    non_empty_rows = [row for row in reader if any(str(cell).strip() for cell in row)]
    if not non_empty_rows:
        raise SpreadsheetValidationError(
            "File CSV yang Anda unggah masih kosong. Pastikan baris pertama berisi nama kolom dan diikuti minimal 3 baris data. "
            "Kredit Anda tidak terpotong."
        )

    headers = _normalize_headers(non_empty_rows[0])
    width = len(headers)
    data_rows: List[List[Any]] = []
    for row in non_empty_rows[1:]:
        padded = list(row[:width]) + [""] * max(0, width - len(row))
        data_rows.append(padded)
    return headers, data_rows


def _parse_xlsx_bytes(raw_bytes: bytes) -> Tuple[List[str], List[List[Any]]]:
    try:
        wb = openpyxl.load_workbook(io.BytesIO(raw_bytes), read_only=True, data_only=True)
    except Exception as exc:
        raise SpreadsheetValidationError(
            "File Excel (.xlsx) ini tidak bisa dibaca atau rusak. Simpan ulang file sebagai .xlsx di Microsoft Excel "
            "atau Google Sheets tanpa kata sandi, lalu unggah kembali. Kredit Anda tidak terpotong."
        ) from exc

    try:
        ws = wb.active
        if ws is None:
            raise SpreadsheetValidationError(
                "Lembar kerja Excel tidak ditemukan pada file ini. Kredit Anda tidak terpotong."
            )
        raw_rows: List[List[Any]] = []
        for row in ws.iter_rows(values_only=True):
            row_list = list(row)
            if any(cell is not None and str(cell).strip() != "" for cell in row_list):
                raw_rows.append(row_list)
    finally:
        wb.close()

    if not raw_rows:
        raise SpreadsheetValidationError(
            "File Excel (.xlsx) yang Anda unggah masih kosong. Pastikan baris pertama berisi nama kolom dan diikuti minimal 3 baris data. "
            "Kredit Anda tidak terpotong."
        )

    # Trim trailing all-empty columns from header
    header_raw = list(raw_rows[0])
    while header_raw and (header_raw[-1] is None or str(header_raw[-1]).strip() == ""):
        header_raw.pop()
    if not header_raw:
        raise SpreadsheetValidationError(
            "Baris nama kolom pada file Excel masih kosong. Kredit Anda tidak terpotong."
        )

    headers = _normalize_headers(header_raw)
    width = len(headers)
    data_rows: List[List[Any]] = []
    for row in raw_rows[1:]:
        padded = list(row[:width]) + [None] * max(0, width - len(row))
        if any(cell is not None and str(cell).strip() != "" for cell in padded):
            data_rows.append(padded)
    return headers, data_rows


def load_and_validate_spreadsheet(
    file_name: Optional[str] = None,
    raw_bytes: Optional[bytes] = None,
    sample_name: Optional[str] = None,
) -> ParsedSpreadsheet:
    """Validate file type/size/rows BEFORE any credit deduction."""
    cleaned_sample = (sample_name or "").strip().lower()
    if cleaned_sample:
        sample_info = SAMPLE_DATASETS.get(cleaned_sample)
        if not sample_info:
            raise SpreadsheetValidationError(
                "Pilihan data simulasi tidak ditemukan. Pilih 'umkm_qris' atau 'burnout_mahasiswa'. "
                "Kredit Anda tidak terpotong."
            )
        sample_path = SAMPLES_DIR / sample_info["file_name"]
        if not sample_path.exists():
            raise SpreadsheetValidationError(
                "File data simulasi lokal belum tersedia di server. Kredit Anda tidak terpotong."
            )
        sample_bytes = sample_path.read_bytes()
        headers, rows = _parse_csv_bytes(sample_bytes)
        return ParsedSpreadsheet(
            file_name=sample_info["file_name"],
            mime_type="text/csv",
            file_size_bytes=len(sample_bytes),
            headers=headers,
            rows=rows,
            is_sample=True,
            sample_label=sample_info["label"],
        )

    clean_name = (file_name or "").strip()
    lower_name = clean_name.lower()
    if not clean_name or not (lower_name.endswith(".csv") or lower_name.endswith(".xlsx")):
        raise SpreadsheetValidationError(
            "Format file data belum sesuai. Fitur Tab Data khusus membaca file spreadsheet berakhiran .xlsx "
            "(Microsoft Excel) atau .csv (bisa diekspor dari Google Sheets). Kredit Anda tidak terpotong."
        )

    if not raw_bytes:
        raise SpreadsheetValidationError(
            "File spreadsheet yang dipilih kosong. Silakan unggah file .xlsx atau .csv yang berisi tabel data Anda. "
            "Kredit Anda tidak terpotong."
        )

    if len(raw_bytes) > MAX_SPREADSHEET_SIZE_BYTES:
        raise SpreadsheetValidationError(
            "Ukuran file melebihi batas 5 MB. Salin hanya tabel data bersih ke file Excel/CSV baru, "
            "lalu unggah kembali. Kredit Anda tidak terpotong."
        )

    if lower_name.endswith(".csv"):
        headers, rows = _parse_csv_bytes(raw_bytes)
        mime_type = "text/csv"
    else:
        headers, rows = _parse_xlsx_bytes(raw_bytes)
        mime_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    if len(rows) < MIN_DATA_ROWS:
        raise SpreadsheetValidationError(
            "Jumlah baris data masih terlalu sedikit. File Anda saat ini baru berisi kurang dari 3 baris data responden, "
            "sehingga ukuran sebaran dan hubungan antarvariabel belum bisa dihitung dengan akurat. "
            "Lengkapi minimal 3 baris data lalu coba kembali. Kredit Anda tidak terpotong."
        )

    return ParsedSpreadsheet(
        file_name=clean_name,
        mime_type=mime_type,
        file_size_bytes=len(raw_bytes),
        headers=headers,
        rows=rows,
        is_sample=False,
        sample_label="",
    )


def classify_correlation_strength(r_value: float) -> str:
    abs_r = abs(r_value)
    if abs_r < 0.20:
        return "Sangat Lemah"
    if abs_r < 0.40:
        return "Lemah"
    if abs_r < 0.60:
        return "Sedang"
    if abs_r < 0.80:
        return "Kuat"
    return "Sangat Kuat"


def classify_correlation_direction(r_value: float) -> str:
    if r_value > 1e-9:
        return "Positif"
    if r_value < -1e-9:
        return "Negatif"
    return "Netral"


def _compute_pearson_r(xs: List[float], ys: List[float]) -> float:
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    num = sum((x - mx) * (y - my) for x, y in zip(xs, ys))
    den_x = sum((x - mx) ** 2 for x in xs)
    den_y = sum((y - my) ** 2 for y in ys)
    if den_x <= 0.0 or den_y <= 0.0:
        return 0.0
    r_val = num / math.sqrt(den_x * den_y)
    return max(-1.0, min(1.0, r_val))


def compute_deterministic_analysis(parsed: ParsedSpreadsheet) -> Dict[str, Any]:
    """Compute 100% deterministic descriptive statistics, frequency distributions, and Pearson r."""
    if len(parsed.rows) < MIN_DATA_ROWS:
        raise SpreadsheetValidationError(
            "Jumlah baris data masih terlalu sedikit (minimal 3 baris data responden). Kredit Anda tidak terpotong."
        )

    numeric_columns: List[str] = []
    column_numeric_rows: Dict[str, List[Optional[float]]] = {}
    numeric_summary: List[Dict[str, Any]] = []

    for col_idx, col_name in enumerate(parsed.headers):
        non_empty_count = 0
        parsed_per_row: List[Optional[float]] = []
        valid_vals: List[float] = []

        for row in parsed.rows:
            cell = row[col_idx] if col_idx < len(row) else None
            if cell is not None and str(cell).strip() != "":
                non_empty_count += 1
            num = _parse_numeric_cell(cell)
            parsed_per_row.append(num)
            if num is not None:
                valid_vals.append(num)

        if len(valid_vals) >= MIN_DATA_ROWS and non_empty_count > 0 and (len(valid_vals) / non_empty_count) >= 0.6:
            numeric_columns.append(col_name)
            column_numeric_rows[col_name] = parsed_per_row

            n_val = len(valid_vals)
            mean_val = round(statistics.fmean(valid_vals), 6)
            sd_val = round(statistics.stdev(valid_vals), 6) if n_val >= 2 else 0.0
            min_val = round(min(valid_vals), 6)
            max_val = round(max(valid_vals), 6)
            med_val = round(statistics.median(valid_vals), 6)

            unique_vals = sorted(set(valid_vals))
            is_discrete = len(unique_vals) <= DISCRETE_MAX_UNIQUE
            freq_dist: List[Dict[str, Any]] = []
            if is_discrete:
                for uval in unique_vals:
                    cnt = sum(1 for v in valid_vals if v == uval)
                    freq_dist.append(
                        {
                            "value": _format_discrete_value(uval),
                            "numeric_value": round(uval, 6),
                            "count": cnt,
                            "percent": round((cnt / n_val) * 100.0, 2),
                        }
                    )

            numeric_summary.append(
                {
                    "column": col_name,
                    "label": _humanize_column_name(col_name),
                    "n": n_val,
                    "mean": mean_val,
                    "std_dev": sd_val,
                    "min": min_val,
                    "max": max_val,
                    "median": med_val,
                    "is_discrete": is_discrete,
                    "frequency_distribution": freq_dist,
                }
            )

    if not numeric_summary:
        raise SpreadsheetValidationError(
            "Belum ada kolom angka yang bisa dihitung. Kami tidak menemukan kolom berisi angka pada file yang Anda unggah, "
            'atau sel angkanya masih kosong/bercampur teks seperti "Rp" atau "orang". '
            "Pastikan nilai ditulis murni dalam bentuk angka lalu unggah lagi. Kredit Anda tidak terpotong."
        )

    # Pairwise Pearson correlations
    correlations: List[Dict[str, Any]] = []
    for i in range(len(numeric_columns)):
        for j in range(i + 1, len(numeric_columns)):
            col_x = numeric_columns[i]
            col_y = numeric_columns[j]
            xs: List[float] = []
            ys: List[float] = []
            for vx, vy in zip(column_numeric_rows[col_x], column_numeric_rows[col_y]):
                if vx is not None and vy is not None:
                    xs.append(vx)
                    ys.append(vy)
            if len(xs) < MIN_DATA_ROWS:
                continue
            r_raw = _compute_pearson_r(xs, ys)
            r_rounded = round(r_raw, 6)
            strength = classify_correlation_strength(r_raw)
            direction = classify_correlation_direction(r_raw)
            x_label = _humanize_column_name(col_x)
            y_label = _humanize_column_name(col_y)

            if direction == "Positif":
                interp = (
                    f"Hubungan searah ({strength.lower()}): saat {x_label} meningkat, "
                    f"{y_label} cenderung ikut meningkat."
                )
            elif direction == "Negatif":
                interp = (
                    f"Hubungan berlawanan arah ({strength.lower()}): saat {x_label} meningkat, "
                    f"{y_label} cenderung menurun."
                )
            else:
                interp = f"Tidak terlihat arah keterkaitan linier yang jelas antara {x_label} dan {y_label}."

            correlations.append(
                {
                    "var_x": col_x,
                    "var_y": col_y,
                    "var_x_label": x_label,
                    "var_y_label": y_label,
                    "n": len(xs),
                    "r": r_rounded,
                    "direction": direction,
                    "strength": strength,
                    "interpretation": interp,
                }
            )

    # Preview rows (max 10)
    preview_rows: List[Dict[str, str]] = []
    for row in parsed.rows[:MAX_PREVIEW_ROWS]:
        record: Dict[str, str] = {}
        for idx, h in enumerate(parsed.headers):
            record[h] = _stringify_cell(row[idx] if idx < len(row) else None)
        preview_rows.append(record)

    table_html = build_statistics_tables_html(numeric_summary, correlations)

    return {
        "file_name": parsed.file_name,
        "is_sample": parsed.is_sample,
        "sample_label": parsed.sample_label,
        "total_rows": len(parsed.rows),
        "columns": parsed.headers,
        "numeric_columns": numeric_columns,
        "preview_rows": preview_rows,
        "numeric_summary": numeric_summary,
        "correlations": correlations,
        "table_html": table_html,
    }


def build_statistics_tables_html(
    numeric_summary: List[Dict[str, Any]],
    correlations: List[Dict[str, Any]],
) -> str:
    """Build clean HTML tables for Bab IV ready for Tiptap editor and python-docx export."""
    desc_rows = []
    for item in numeric_summary:
        desc_rows.append(
            "<tr>"
            f"<td>{html_lib.escape(str(item['label']))}</td>"
            f"<td>{int(item['n'])}</td>"
            f"<td>{float(item['mean']):.2f}</td>"
            f"<td>{float(item['std_dev']):.2f}</td>"
            f"<td>{float(item['min']):.2f}</td>"
            f"<td>{float(item['max']):.2f}</td>"
            f"<td>{float(item['median']):.2f}</td>"
            "</tr>"
        )

    parts = [
        "<h3>Tabel 4.1 Ringkasan Statistik Deskriptif Data Penelitian</h3>",
        (
            "<table>"
            "<thead><tr>"
            "<th>Variabel</th>"
            "<th>n</th>"
            "<th>Rata-rata</th>"
            "<th>Simpangan Baku (SD)</th>"
            "<th>Minimum</th>"
            "<th>Maksimum</th>"
            "<th>Median</th>"
            "</tr></thead>"
            f"<tbody>{''.join(desc_rows)}</tbody>"
            "</table>"
        ),
    ]

    if correlations:
        corr_rows = []
        for c in correlations:
            corr_rows.append(
                "<tr>"
                f"<td>{html_lib.escape(str(c['var_x_label']))} vs {html_lib.escape(str(c['var_y_label']))}</td>"
                f"<td>{int(c['n'])}</td>"
                f"<td>{float(c['r']):.3f}</td>"
                f"<td>{html_lib.escape(str(c['direction']))}</td>"
                f"<td>{html_lib.escape(str(c['strength']))}</td>"
                "</tr>"
            )
        parts.append("<h3>Tabel 4.2 Ringkasan Korelasi Antarvariabel (Pearson r)</h3>")
        parts.append(
            (
                "<table>"
                "<thead><tr>"
                "<th>Pasangan Variabel</th>"
                "<th>n</th>"
                "<th>Korelasi (r)</th>"
                "<th>Arah Hubungan</th>"
                "<th>Kekuatan Hubungan</th>"
                "</tr></thead>"
                f"<tbody>{''.join(corr_rows)}</tbody>"
                "</table>"
            )
        )

    return "".join(parts)


def generate_bab4_narrative_from_stats(
    analysis: Dict[str, Any],
    topic: str,
    major: str,
    research_object: str,
    focus_note: str = "",
) -> Dict[str, str]:
    """Generate Bab IV narrative strictly grounded in computed statistics."""
    generated = generate_spreadsheet_narrative_content(
        SpreadsheetNarrativeInput(
            topic=topic,
            major=major,
            research_object=research_object,
            file_name=str(analysis["file_name"]),
            total_rows=int(analysis["total_rows"]),
            numeric_summary=list(analysis["numeric_summary"]),
            correlations=list(analysis["correlations"]),
            focus_note=focus_note,
            is_sample=bool(analysis["is_sample"]),
        )
    )
    return {
        "narrative_html": str(generated["narrativeHtml"]),
        "narrative_text": str(generated["narrativeText"]),
        "provider_used": str(generated["providerUsed"]),
        "ethical_notice": str(generated.get("ethicalNotice") or SPREADSHEET_ETHICAL_NOTICE),
    }
