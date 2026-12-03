"""
UI helper functions and in-memory export generators (Stage 5).

This module supports Stage 5 UI polish without changing any parsing,
classification, or LLM explanation logic from earlier stages:
- Lists and loads synthetic sample PDFs from `samples/` into memory
- Splits classified lab rows so Critical and Abnormal values appear first
- Splits AI explanation Markdown into sections for expandable UI panels
- Generates downloadable Text (.txt) and PDF (.pdf) summaries in memory only
  (never writes uploaded or exported files to disk)
"""

import io
import re
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# Folder containing synthetic demo PDFs created in Stage 2
SAMPLES_DIR = Path(__file__).resolve().parent.parent / "samples"

# Friendly labels for the built-in synthetic sample PDFs
SAMPLE_REPORT_LABELS = {
    "04_combined_metabolic_sugar.pdf": "Combined Blood Sugar & Metabolic Panel (Lab — includes Critical values)",
    "01_cbc_report.pdf": "Complete Blood Count / CBC (Lab — Low & High values)",
    "02_lipid_profile.pdf": "Lipid Profile (Lab — Cholesterol & Triglycerides)",
    "03_thyroid_panel.pdf": "Thyroid Function Panel (Lab — TSH, T3, T4)",
    "05_radiology_chest_xray.pdf": "Chest X-Ray Report (Radiology — Text Report)",
    "06_discharge_summary.pdf": "Hospital Discharge Summary (Text Report)",
}

# Preferred demo order so the first option highlights Critical, High, and Normal values
PREFERRED_SAMPLE_ORDER = list(SAMPLE_REPORT_LABELS.keys())

# Status groups used only for UI presentation and sorting (never re-classifies values)
CRITICAL_STATUSES = ("Critical High", "Critical Low", "Critical")
ABNORMAL_STATUSES = ("High", "Low")

# Sort priority for the highlighted "Needs Attention" section (most urgent first)
STATUS_SORT_PRIORITY = {
    "Critical High": 0,
    "Critical Low": 1,
    "Critical": 2,
    "High": 3,
    "Low": 4,
    "Normal": 5,
    "Unknown": 6,
}

# Standard disclaimer text included in UI and exported summaries
DISCLAIMER_TEXT = (
    "DISCLAIMER: This tool is for informational and educational purposes only. "
    "It is NOT medical advice and does not diagnose conditions or recommend "
    "treatments or medicines. Always consult a qualified doctor about your medical report."
)


def format_numeric_value(val) -> str:
    """Format a numeric lab value cleanly for display (e.g., 245.0 -> '245', 11.2 -> '11.2')."""
    if val is None or pd.isna(val):
        return ""
    if isinstance(val, (int, float)):
        return f"{float(val):g}"
    return str(val).strip()


def get_available_sample_reports(samples_dir: Path = SAMPLES_DIR) -> list[dict[str, str]]:
    """
    Return a list of available synthetic sample PDFs from `samples/`.

    Each item is a dict with:
    - "filename": e.g., "04_combined_metabolic_sugar.pdf"
    - "label": friendly display name for the UI selector
    - "path": string path to the sample PDF on disk (read-only)
    """
    if not samples_dir.exists():
        return []

    pdf_files = {p.name: p for p in sorted(samples_dir.glob("*.pdf"))}
    ordered_names: list[str] = []

    # Put known demo samples in our preferred order first
    for name in PREFERRED_SAMPLE_ORDER:
        if name in pdf_files:
            ordered_names.append(name)

    # Include any extra sample PDFs in alphabetical order
    for name in sorted(pdf_files.keys()):
        if name not in ordered_names:
            ordered_names.append(name)

    results = []
    for name in ordered_names:
        friendly_label = SAMPLE_REPORT_LABELS.get(
            name,
            name.replace("_", " ").replace(".pdf", "").title(),
        )
        results.append(
            {
                "filename": name,
                "label": friendly_label,
                "path": str(pdf_files[name]),
            }
        )
    return results


def load_sample_report_bytes(filename: str, samples_dir: Path = SAMPLES_DIR) -> bytes:
    """
    Read a synthetic sample PDF from `samples/` into memory as raw bytes.

    Only allows filenames directly inside `samples_dir` (prevents path traversal).
    """
    safe_name = Path(filename).name
    sample_path = (samples_dir / safe_name).resolve()
    if sample_path.parent != samples_dir.resolve() or not sample_path.is_file():
        raise FileNotFoundError(f"Sample report not found: {safe_name}")
    return sample_path.read_bytes()


def get_status_counts(classified_df: pd.DataFrame) -> dict[str, int]:
    """Count lab rows by status category for the summary metrics."""
    if classified_df is None or classified_df.empty or "status" not in classified_df.columns:
        return {
            "total": 0,
            "critical": 0,
            "high": 0,
            "low": 0,
            "normal": 0,
            "unknown": 0,
        }

    statuses = classified_df["status"].astype(str)
    return {
        "total": int(len(classified_df)),
        "critical": int(statuses.isin(CRITICAL_STATUSES).sum()),
        "high": int((statuses == "High").sum()),
        "low": int((statuses == "Low").sum()),
        "normal": int((statuses == "Normal").sum()),
        "unknown": int((statuses == "Unknown").sum()),
    }


def split_attention_and_normal(
    classified_df: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """
    Split a classified lab DataFrame into:
    1. `attention_df`: Critical values first, followed by High/Low abnormal values
    2. `other_df`: Normal and Unknown values

    Preserves the original row order within each priority tier and never
    modifies any classification value.
    """
    if classified_df is None or classified_df.empty:
        empty = pd.DataFrame(columns=["test_name", "value", "unit", "reference_range", "status"])
        return empty.copy(), empty.copy()

    df = classified_df.copy()
    attention_statuses = CRITICAL_STATUSES + ABNORMAL_STATUSES
    attention_mask = df["status"].isin(attention_statuses)

    attention_df = df[attention_mask].copy()
    other_df = df[~attention_mask].copy()

    if not attention_df.empty:
        # Stable sort: Critical High -> Critical Low -> Critical -> High -> Low
        attention_df["_priority"] = attention_df["status"].map(
            lambda s: STATUS_SORT_PRIORITY.get(str(s), 99)
        )
        attention_df = (
            attention_df.sort_values(by="_priority", kind="mergesort")
            .drop(columns=["_priority"])
            .reset_index(drop=True)
        )

    return attention_df, other_df.reset_index(drop=True)


def status_plain_note(status: str) -> str:
    """Return a short, non-diagnostic plain-text description for a status label."""
    notes = {
        "Critical High": "Critically above the reference range — prompt doctor review advised",
        "Critical Low": "Critically below the reference range — prompt doctor review advised",
        "Critical": "Marked critical — prompt doctor review advised",
        "High": "Above the printed reference range",
        "Low": "Below the printed reference range",
        "Normal": "Within the printed reference range",
        "Unknown": "Reference range not available for comparison",
    }
    return notes.get(str(status), "")


def split_explanation_sections(explanation_markdown: str) -> list[tuple[str, str]]:
    """
    Split an AI-generated Markdown explanation into `(heading, body)` pairs
    so each section can be rendered in its own expandable panel.

    Looks for Markdown level-2 headings (`## Heading`), with a fallback to
    level-3 headings (`### Heading`). If no headings are found, returns a
    single `("Plain-Language Explanation", text)` section.
    """
    text = (explanation_markdown or "").strip()
    if not text:
        return []

    heading_pattern = re.compile(r"(?m)^##\s+(.+?)\s*$")
    matches = list(heading_pattern.finditer(text))

    # Fallback to level-3 headings if level-2 headings are absent
    if not matches:
        heading_pattern = re.compile(r"(?m)^###\s+(.+?)\s*$")
        matches = list(heading_pattern.finditer(text))

    if not matches:
        return [("Plain-Language Explanation", text)]

    sections: list[tuple[str, str]] = []

    # Preserve any introductory text before the first heading
    preamble = text[: matches[0].start()].strip()
    if preamble:
        sections.append(("Overview", preamble))

    for idx, match in enumerate(matches):
        title = match.group(1).strip().strip("*").strip()
        body_start = match.end()
        body_end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        body = text[body_start:body_end].strip()
        if title:
            sections.append((title, body))

    return sections


def _clean_export_filename(report_name: str, extension: str) -> str:
    """Create a safe, readable download filename from a report name."""
    stem = Path(report_name or "medical_report").stem
    safe_stem = re.sub(r"[^A-Za-z0-9_-]+", "_", stem).strip("_") or "medical_report"
    return f"{safe_stem}_summary.{extension.lstrip('.')}"


def get_export_filename(report_name: str, extension: str) -> str:
    """Public helper returning a clean download filename like `01_cbc_report_summary.pdf`."""
    return _clean_export_filename(report_name, extension)


def build_text_export(
    report_name: str,
    classified_df: pd.DataFrame | None,
    is_lab_report: bool,
    report_type: str | None = None,
    explanation_text: str | None = None,
) -> str:
    """
    Build a plain-text (.txt) summary of the results table and explanation
    entirely in memory.

    Never writes any files to disk. Always includes text labels for every status.
    """
    lines: list[str] = [
        "MEDICAL REPORT EXPLAINER — RESULTS SUMMARY",
        "=" * 60,
        DISCLAIMER_TEXT,
        "=" * 60,
        f"Report: {report_name or 'Uploaded Medical Report'}",
    ]

    if is_lab_report and classified_df is not None and not classified_df.empty:
        counts = get_status_counts(classified_df)
        lines.append("Report Category: Structured Lab Report")
        lines.append(
            f"Summary Counts: Total={counts['total']} | Critical={counts['critical']} | "
            f"High={counts['high']} | Low={counts['low']} | Normal={counts['normal']}"
        )
        lines.append("")

        # 1. Critical and abnormal values first
        attention_df, _ = split_attention_and_normal(classified_df)
        lines.append("NEEDS ATTENTION (CRITICAL & ABNORMAL VALUES)")
        lines.append("-" * 60)
        if attention_df.empty:
            lines.append("All parsed lab values are within the printed reference range (Normal).")
        else:
            for _, row in attention_df.iterrows():
                val_str = format_numeric_value(row["value"])
                unit = str(row["unit"]).strip() if pd.notna(row["unit"]) else ""
                ref = str(row["reference_range"]).strip() if pd.notna(row["reference_range"]) else ""
                status = str(row["status"]).strip()
                value_display = f"{val_str} {unit}".strip()
                ref_display = ref if ref else "Not printed"
                lines.append(
                    f"[{status.upper()}] {row['test_name']}: {value_display} "
                    f"(Reference Range: {ref_display})"
                )
        lines.append("")

        # 2. Full results table
        lines.append("FULL LAB RESULTS TABLE")
        lines.append("-" * 60)
        headers = ["Test Name", "Value", "Unit", "Reference Range", "Status"]
        rows_str = []
        for _, row in classified_df.iterrows():
            rows_str.append(
                [
                    str(row["test_name"]),
                    format_numeric_value(row["value"]),
                    str(row["unit"]) if pd.notna(row["unit"]) else "",
                    str(row["reference_range"]) if pd.notna(row["reference_range"]) else "",
                    str(row["status"]),
                ]
            )

        col_widths = [
            max(len(headers[i]), *(len(r[i]) for r in rows_str))
            for i in range(len(headers))
        ]
        header_line = " | ".join(headers[i].ljust(col_widths[i]) for i in range(len(headers)))
        sep_line = "-+-".join("-" * col_widths[i] for i in range(len(headers)))
        lines.append(header_line)
        lines.append(sep_line)
        for r in rows_str:
            lines.append(" | ".join(r[i].ljust(col_widths[i]) for i in range(len(headers))))
        lines.append("")
    else:
        detected = report_type or "Medical Text Report"
        lines.append(f"Report Category: {detected} (No structured lab table found)")
        lines.append("")

    # 3. Plain-language explanation
    lines.append("PLAIN-LANGUAGE EXPLANATION (AI)")
    lines.append("-" * 60)
    if explanation_text and explanation_text.strip():
        lines.append(explanation_text.strip())
    else:
        lines.append(
            "No AI explanation was generated before downloading. "
            "You can click 'Generate Plain-Language Explanation' in the app and download again."
        )

    lines.append("")
    lines.append("=" * 60)
    lines.append(DISCLAIMER_TEXT)
    return "\n".join(lines) + "\n"


def _markdown_inline_to_reportlab(text: str) -> str:
    """
    Convert simple inline Markdown (**bold**) into safe ReportLab XML markup
    while escaping special characters like '<', '>', and '&'.
    """
    escaped = xml_escape(text)
    # Replace **bold** spans safely after XML escaping
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)


def _status_pdf_colors(status: str) -> tuple[colors.Color, colors.Color]:
    """Return (background_color, text_color) for a status cell in the exported PDF."""
    palette = {
        "Normal": (colors.HexColor("#DCFCE7"), colors.HexColor("#166534")),
        "Low": (colors.HexColor("#DBEAFE"), colors.HexColor("#1E40AF")),
        "High": (colors.HexColor("#FEF3C7"), colors.HexColor("#92400E")),
        "Critical Low": (colors.HexColor("#FEE2E2"), colors.HexColor("#991B1B")),
        "Critical High": (colors.HexColor("#FEE2E2"), colors.HexColor("#991B1B")),
        "Critical": (colors.HexColor("#FEE2E2"), colors.HexColor("#991B1B")),
        "Unknown": (colors.HexColor("#F1F5F9"), colors.HexColor("#334155")),
    }
    return palette.get(str(status), (colors.white, colors.black))


def build_pdf_export(
    report_name: str,
    classified_df: pd.DataFrame | None,
    is_lab_report: bool,
    report_type: str | None = None,
    explanation_text: str | None = None,
) -> bytes:
    """
    Generate a formatted PDF summary (results table + explanation) in memory only.

    Uses ReportLab writing directly into an `io.BytesIO` buffer — zero files
    are written to disk. Every status includes an explicit text label.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        leftMargin=0.65 * inch,
        rightMargin=0.65 * inch,
        topMargin=0.65 * inch,
        bottomMargin=0.65 * inch,
        title="Medical Report Explainer Summary",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontSize=16,
        textColor=colors.HexColor("#0F172A"),
        spaceAfter=6,
    )
    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    disclaimer_style = ParagraphStyle(
        "DisclaimerBox",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#92400E"),
        backColor=colors.HexColor("#FEF3C7"),
        borderColor=colors.HexColor("#F59E0B"),
        borderWidth=0.75,
        borderPadding=8,
        spaceAfter=12,
    )
    section_heading_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=10,
        spaceAfter=6,
    )
    sub_heading_style = ParagraphStyle(
        "SubHeading",
        parent=styles["Heading3"],
        fontSize=10.5,
        textColor=colors.HexColor("#1E293B"),
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "BodyTextClean",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=5,
    )
    bullet_style = ParagraphStyle(
        "BulletClean",
        parent=body_style,
        leftIndent=14,
        firstLineIndent=-8,
        spaceAfter=4,
    )
    cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontSize=8.5,
        leading=11,
        textColor=colors.HexColor("#0F172A"),
    )
    header_cell_style = ParagraphStyle(
        "TableHeaderCell",
        parent=cell_style,
        fontName="Helvetica-Bold",
        textColor=colors.white,
    )

    story = [
        Paragraph("Medical Report Explainer — Results Summary", title_style),
        Paragraph(f"Report: {xml_escape(report_name or 'Uploaded Medical Report')}", subtitle_style),
        Paragraph(xml_escape(DISCLAIMER_TEXT), disclaimer_style),
    ]

    if is_lab_report and classified_df is not None and not classified_df.empty:
        counts = get_status_counts(classified_df)
        story.append(
            Paragraph(
                f"<b>Summary Counts:</b> Total: {counts['total']} &nbsp;|&nbsp; "
                f"Critical: {counts['critical']} &nbsp;|&nbsp; "
                f"High: {counts['high']} &nbsp;|&nbsp; "
                f"Low: {counts['low']} &nbsp;|&nbsp; "
                f"Normal: {counts['normal']}",
                body_style,
            )
        )

        # 1. Highlighted Critical & Abnormal values first
        attention_df, _ = split_attention_and_normal(classified_df)
        story.append(Paragraph("Needs Attention (Critical & Abnormal Values)", section_heading_style))
        if attention_df.empty:
            story.append(
                Paragraph(
                    "All parsed lab values are within the printed reference range (Normal).",
                    body_style,
                )
            )
        else:
            for _, row in attention_df.iterrows():
                status = str(row["status"]).strip()
                val_str = format_numeric_value(row["value"])
                unit = str(row["unit"]).strip() if pd.notna(row["unit"]) else ""
                ref = str(row["reference_range"]).strip() if pd.notna(row["reference_range"]) else "Not printed"
                val_display = f"{val_str} {unit}".strip()
                story.append(
                    Paragraph(
                        f"• <b>[{xml_escape(status.upper())}]</b> {xml_escape(str(row['test_name']))}: "
                        f"<b>{xml_escape(val_display)}</b> (Reference Range: {xml_escape(ref)})",
                        bullet_style,
                    )
                )

        # 2. Full Lab Results Table
        story.append(Spacer(1, 6))
        story.append(Paragraph("Full Lab Results Table", section_heading_style))

        table_data = [
            [
                Paragraph("Test Name", header_cell_style),
                Paragraph("Value", header_cell_style),
                Paragraph("Unit", header_cell_style),
                Paragraph("Reference Range", header_cell_style),
                Paragraph("Status", header_cell_style),
            ]
        ]

        table_style_cmds = [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E293B")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]

        for row_idx, (_, row) in enumerate(classified_df.iterrows(), start=1):
            status = str(row["status"]).strip()
            bg_color, fg_color = _status_pdf_colors(status)
            status_cell_style = ParagraphStyle(
                f"StatusCell_{row_idx}",
                parent=cell_style,
                fontName="Helvetica-Bold",
                textColor=fg_color,
            )

            table_data.append(
                [
                    Paragraph(xml_escape(str(row["test_name"])), cell_style),
                    Paragraph(xml_escape(format_numeric_value(row["value"])), cell_style),
                    Paragraph(xml_escape(str(row["unit"]) if pd.notna(row["unit"]) else ""), cell_style),
                    Paragraph(
                        xml_escape(str(row["reference_range"]) if pd.notna(row["reference_range"]) else ""),
                        cell_style,
                    ),
                    Paragraph(xml_escape(status), status_cell_style),
                ]
            )
            if row_idx % 2 == 0:
                table_style_cmds.append(("BACKGROUND", (0, row_idx), (3, row_idx), colors.HexColor("#F8FAFC")))
            table_style_cmds.append(("BACKGROUND", (4, row_idx), (4, row_idx), bg_color))

        col_widths = [2.25 * inch, 0.75 * inch, 0.9 * inch, 1.85 * inch, 1.35 * inch]
        results_table = Table(table_data, colWidths=col_widths, repeatRows=1)
        results_table.setStyle(TableStyle(table_style_cmds))
        story.append(results_table)
    else:
        detected = report_type or "Medical Text Report"
        story.append(
            Paragraph(
                f"<b>Report Category:</b> {xml_escape(detected)} (No structured lab table found)",
                body_style,
            )
        )

    # 3. Plain-language explanation
    story.append(Spacer(1, 10))
    story.append(Paragraph("Plain-Language Explanation (AI)", section_heading_style))
    if explanation_text and explanation_text.strip():
        sections = split_explanation_sections(explanation_text)
        for sec_title, sec_body in sections:
            story.append(Paragraph(xml_escape(sec_title), sub_heading_style))
            for raw_line in sec_body.splitlines():
                line = raw_line.strip()
                if not line:
                    continue
                if line.startswith(("- ", "* ", "• ")):
                    clean_item = line[2:].strip()
                    story.append(Paragraph(f"• {_markdown_inline_to_reportlab(clean_item)}", bullet_style))
                else:
                    story.append(Paragraph(_markdown_inline_to_reportlab(line), body_style))
    else:
        story.append(
            Paragraph(
                "No AI explanation was generated before downloading. "
                "You can click 'Generate Plain-Language Explanation' in the app and download again.",
                body_style,
            )
        )

    doc.build(story)
    return buffer.getvalue()
