"""
Synthetic Medical Report PDF Generator (Stage 2).

Generates 6 realistic-looking but completely FAKE medical report PDFs in the
samples/ folder for testing PDF text extraction, lab value parsing, and
plain-language explanation later in the project.

Library used: ReportLab (reportlab.platypus)
- ReportLab builds PDFs programmatically with real embedded text (not images),
  so pdfplumber can extract every word and number cleanly.

Reports created:
1. 01_cbc_report.pdf              - Complete Blood Count (Classic Grid Table layout)
2. 02_lipid_profile.pdf           - Lipid Profile (Minimalist Borderless layout)
3. 03_thyroid_panel.pdf           - Thyroid Panel (Compact Clinic Slip, swapped columns)
4. 04_combined_metabolic_sugar.pdf- Combined Blood Sugar & Metabolic Panel (Multi-Section)
5. 05_radiology_chest_xray.pdf    - Radiology-Style Text Report (Chest X-Ray)
6. 06_discharge_summary.pdf       - Hospital Discharge-Summary-Style Text Report

Run this script anytime from the project root to regenerate all 6 PDFs:
    python samples/generate_samples.py
"""

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

# Output folder is the same directory where this script lives (samples/)
SAMPLES_DIR = Path(__file__).resolve().parent


# ---------------------------------------------------------------------------
# Shared page header & footer callback (adds "SYNTHETIC SAMPLE" to every page)
# ---------------------------------------------------------------------------
def draw_synthetic_header_footer(canvas, doc):
    """Draw a clear SYNTHETIC SAMPLE banner at the top and footer at the bottom."""
    canvas.saveState()
    page_width, page_height = letter

    # Top red/amber warning banner
    banner_height = 24
    canvas.setFillColor(colors.HexColor("#B91C1C"))
    canvas.rect(0, page_height - banner_height, page_width, banner_height, stroke=0, fill=1)
    canvas.setFillColor(colors.white)
    canvas.setFont("Helvetica-Bold", 9.5)
    canvas.drawCentredString(
        page_width / 2,
        page_height - 16,
        "SYNTHETIC SAMPLE  |  FAKE PATIENT DATA FOR SOFTWARE TESTING ONLY",
    )

    # Bottom footer line and disclaimer
    canvas.setStrokeColor(colors.HexColor("#CBD5E1"))
    canvas.setLineWidth(0.75)
    canvas.line(0.6 * inch, 0.55 * inch, page_width - 0.6 * inch, 0.55 * inch)

    canvas.setFillColor(colors.HexColor("#64748B"))
    canvas.setFont("Helvetica", 8)
    canvas.drawString(
        0.6 * inch,
        0.38 * inch,
        "SYNTHETIC SAMPLE - Not a real medical report. Do not use for medical decisions.",
    )
    canvas.drawRightString(
        page_width - 0.6 * inch,
        0.38 * inch,
        f"Page {doc.page}",
    )
    canvas.restoreState()


def build_doc(filename: str) -> SimpleDocTemplate:
    """Create a standard Letter-size PDF document with margins for the banner/footer."""
    output_path = SAMPLES_DIR / filename
    return SimpleDocTemplate(
        str(output_path),
        pagesize=letter,
        leftMargin=0.6 * inch,
        rightMargin=0.6 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )


# ---------------------------------------------------------------------------
# Report 1: CBC - Classic Hospital Grid Table Layout
# ---------------------------------------------------------------------------
def create_cbc_report():
    """
    Layout 1: Classic Hospital Grid Table.
    Columns: Test Name | Result | Units | Reference Range | Flag
    """
    doc = build_doc("01_cbc_report.pdf")
    styles = getSampleStyleSheet()
    story = []

    # Lab Header
    title_style = ParagraphStyle(
        "LabTitle1",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=16,
        textColor=colors.HexColor("#1E3A5F"),
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "LabSub1",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#475569"),
        spaceAfter=10,
    )
    section_style = ParagraphStyle(
        "Sec1",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        textColor=colors.HexColor("#1E3A5F"),
        spaceBefore=12,
        spaceAfter=6,
    )

    story.append(Paragraph("APEX DIAGNOSTIC CENTER (SYNTHETIC LAB)", title_style))
    story.append(
        Paragraph(
            "100 Example Avenue, Test City, TC 00001 | Phone: (555) 010-1001 | CLIA ID: 00SYN0001",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#1E3A5F")))
    story.append(Spacer(1, 8))

    # Boxed 2-column Patient Demographics
    patient_info = [
        ["Patient Name:", "Aarav Sharma", "Patient ID:", "SYN-1001"],
        ["Age / Sex:", "34 Years / Male", "Sample Collected:", "2026-11-10 08:15"],
        ["Referring Physician:", "Dr. Jordan Blake, MD", "Report Date:", "2026-11-10 14:30"],
        ["Sample Type:", "Whole Blood (EDTA)", "Report Status:", "Final (SYNTHETIC SAMPLE)"],
    ]
    patient_table = Table(patient_info, colWidths=[1.35 * inch, 2.05 * inch, 1.35 * inch, 2.55 * inch])
    patient_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#94A3B8")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F8FAFC")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTNAME", (3, 0), (3, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#1E293B")),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(patient_table)

    # Lab Results Table
    story.append(Paragraph("HEMATOLOGY - COMPLETE BLOOD COUNT (CBC)", section_style))

    cbc_rows = [
        ["Test Name", "Result", "Units", "Reference Range", "Flag"],
        ["Hemoglobin (Hb)", "11.2", "g/dL", "13.5 - 17.5", "L"],
        ["Red Blood Cell Count (RBC)", "4.10", "million/uL", "4.32 - 5.72", "L"],
        ["Hematocrit (Hct)", "34.5", "%", "38.3 - 48.6", "L"],
        ["MCV (Mean Corpuscular Volume)", "76.0", "fL", "80.0 - 100.0", "L"],
        ["White Blood Cell Count (WBC)", "12.8", "10^3/uL", "4.5 - 11.0", "H"],
        ["Platelet Count", "245", "10^3/uL", "150 - 400", ""],
    ]
    results_table = Table(
        cbc_rows,
        colWidths=[2.55 * inch, 0.9 * inch, 1.15 * inch, 1.85 * inch, 0.85 * inch],
    )
    results_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E3A5F")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
                ("ALIGN", (1, 0), (1, -1), "RIGHT"),
                ("ALIGN", (4, 0), (4, -1), "CENTER"),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                # Highlight abnormal flags in bold dark red
                ("FONTNAME", (4, 1), (4, 5), "Helvetica-Bold"),
                ("TEXTCOLOR", (4, 1), (4, 5), colors.HexColor("#B91C1C")),
            ]
        )
    )
    story.append(results_table)
    story.append(Spacer(1, 14))

    note_style = ParagraphStyle(
        "Note1",
        parent=styles["Normal"],
        fontSize=8.5,
        textColor=colors.HexColor("#475569"),
        leading=12,
    )
    story.append(
        Paragraph(
            "<b>Lab Notes:</b> Reference ranges shown are standard adult male intervals "
            "(MedlinePlus / Mayo Clinic general guidelines). Flag key: L = Low, H = High. "
            "Please review all findings with your healthcare provider.",
            note_style,
        )
    )
    story.append(Spacer(1, 18))
    story.append(
        Paragraph(
            "<b>Reviewed By:</b> Dr. Morgan Ellis, MD (Pathology) &nbsp;&nbsp;|&nbsp;&nbsp; "
            "Electronically Verified (SYNTHETIC SAMPLE)",
            note_style,
        )
    )

    doc.build(story, onFirstPage=draw_synthetic_header_footer, onLaterPages=draw_synthetic_header_footer)


# ---------------------------------------------------------------------------
# Report 2: Lipid Profile - Minimalist Borderless Layout (Value+Unit Combined)
# ---------------------------------------------------------------------------
def create_lipid_profile():
    """
    Layout 2: Minimalist Modern Borderless Table.
    Columns: Parameter | Observed Value | Reference Interval
    (Value and unit appear together in one cell; no Flag column; < and > ranges.)
    """
    doc = build_doc("02_lipid_profile.pdf")
    styles = getSampleStyleSheet()
    story = []

    # Accent-bar letterhead
    header_table = Table(
        [
            [
                "",
                Paragraph(
                    "<b>CLEARVIEW HEALTH LABS</b><br/>"
                    "<font size='9' color='#475569'>Preventive &amp; Metabolic Diagnostics "
                    "(Synthetic Lab) | Report Type: SYNTHETIC SAMPLE</font>",
                    ParagraphStyle("H2", parent=styles["Normal"], fontSize=14, leading=16, textColor=colors.HexColor("#0F766E")),
                ),
            ]
        ],
        colWidths=[0.12 * inch, 7.18 * inch],
    )
    header_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, 0), colors.HexColor("#0F766E")),
                ("LEFTPADDING", (1, 0), (1, 0), 10),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(header_table)
    story.append(Spacer(1, 12))

    # Inline metadata strip (no outer grid box)
    meta_style = ParagraphStyle("Meta2", parent=styles["Normal"], fontSize=9.5, leading=14, textColor=colors.HexColor("#1E293B"))
    story.append(
        Paragraph(
            "<b>Patient:</b> Maya Patel &nbsp;&nbsp;|&nbsp;&nbsp; "
            "<b>Sex/Age:</b> Female, 48 Yrs &nbsp;&nbsp;|&nbsp;&nbsp; "
            "<b>ID:</b> SYN-1002<br/>"
            "<b>Ordered By:</b> Dr. Priya Menon, MD &nbsp;&nbsp;|&nbsp;&nbsp; "
            "<b>Specimen:</b> Fasting Serum (12 hr fast) &nbsp;&nbsp;|&nbsp;&nbsp; "
            "<b>Date:</b> 2026-11-14",
            meta_style,
        )
    )
    story.append(Spacer(1, 8))
    story.append(HRFlowable(width="100%", thickness=1, color=colors.HexColor("#0F766E")))
    story.append(Spacer(1, 10))

    story.append(
        Paragraph(
            "LIPID PROFILE (FASTING)",
            ParagraphStyle(
                "Sec2",
                parent=styles["Heading2"],
                fontName="Helvetica-Bold",
                fontSize=12,
                textColor=colors.HexColor("#0F766E"),
                spaceAfter=8,
            ),
        )
    )

    # Borderless horizontal-rule-only table, value + unit combined
    lipid_rows = [
        ["Parameter", "Observed Value", "Reference Interval"],
        ["Total Cholesterol", "242 mg/dL", "< 200 mg/dL"],
        ["LDL Cholesterol", "174 mg/dL", "< 100 mg/dL"],
        ["HDL Cholesterol", "42 mg/dL", "> 50 mg/dL"],
        ["Triglycerides", "130 mg/dL", "< 150 mg/dL"],
        ["Non-HDL Cholesterol", "200 mg/dL", "< 130 mg/dL"],
    ]
    lipid_table = Table(lipid_rows, colWidths=[3.1 * inch, 2.0 * inch, 2.2 * inch])
    lipid_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#0F766E")),
                ("LINEBELOW", (0, 0), (-1, 0), 1.5, colors.HexColor("#0F766E")),
                ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 10),
                ("LINEBELOW", (0, 1), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                ("TOPPADDING", (0, 0), (-1, -1), 8),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(lipid_table)
    story.append(Spacer(1, 16))

    guide_style = ParagraphStyle("Guide2", parent=styles["Normal"], fontSize=8.5, leading=13, textColor=colors.HexColor("#475569"))
    story.append(
        Paragraph(
            "<b>Reference Guidelines (Adult Female, AHA / MedlinePlus):</b><br/>"
            "- Total Cholesterol: Desirable &lt; 200 mg/dL; Borderline High 200-239 mg/dL; High &gt;= 240 mg/dL.<br/>"
            "- LDL Cholesterol: Optimal &lt; 100 mg/dL; Near Optimal 100-129 mg/dL; Borderline High 130-159 mg/dL; High 160-189 mg/dL.<br/>"
            "- HDL Cholesterol: Adult female desirable threshold &gt; 50 mg/dL (&gt;= 60 mg/dL protective).<br/>"
            "- Triglycerides: Desirable &lt; 150 mg/dL.<br/>"
            "- Non-HDL Cholesterol (Total minus HDL): Desirable &lt; 130 mg/dL.",
            guide_style,
        )
    )
    story.append(Spacer(1, 14))
    story.append(
        Paragraph(
            "<i>Verified by Lab Director: Dr. Daniel Cho, PhD (SYNTHETIC SAMPLE)</i>",
            guide_style,
        )
    )

    doc.build(story, onFirstPage=draw_synthetic_header_footer, onLaterPages=draw_synthetic_header_footer)


# ---------------------------------------------------------------------------
# Report 3: Thyroid Panel - Compact Clinic Slip (Swapped Column Order)
# ---------------------------------------------------------------------------
def create_thyroid_panel():
    """
    Layout 3: Compact Diagnostic Slip with Swapped Column Order.
    Columns: Investigation | Biological Ref. Interval | Unit | Patient Value
    Includes assay method notes under test names.
    """
    doc = build_doc("03_thyroid_panel.pdf")
    styles = getSampleStyleSheet()
    story = []

    header_style = ParagraphStyle(
        "Title3",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=15,
        textColor=colors.HexColor("#4C1D95"),
        alignment=1,  # Centered
        spaceAfter=2,
    )
    sub_style = ParagraphStyle(
        "Sub3",
        parent=styles["Normal"],
        fontSize=9,
        textColor=colors.HexColor("#6B7280"),
        alignment=1,
        spaceAfter=10,
    )

    story.append(Paragraph("NORTHSTAR CLINICAL DIAGNOSTICS (SYNTHETIC LAB)", header_style))
    story.append(Paragraph("Endocrinology &amp; Immunoassay Division | SYNTHETIC SAMPLE REPORT", sub_style))

    # Compact 3-column metadata box
    meta_rows = [
        ["Name: Elena Vance", "Age/Gender: 39 Y / Female", "Patient ID: SYN-1003"],
        ["Accession #: NS-2026-8841", "Collected: 18-Nov-2026 09:05", "Reported: 18-Nov-2026 15:20"],
        ["Ref. Doctor: Dr. Laura Kim", "Sample: Serum", "Status: Authorized"],
    ]
    meta_table = Table(meta_rows, colWidths=[2.45 * inch, 2.55 * inch, 2.30 * inch])
    meta_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#4C1D95")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#DDD6FE")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F5F3FF")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 14))

    story.append(
        Paragraph(
            "THYROID FUNCTION TEST PANEL",
            ParagraphStyle(
                "Sec3",
                parent=styles["Heading2"],
                fontName="Helvetica-Bold",
                fontSize=11.5,
                textColor=colors.HexColor("#4C1D95"),
                spaceAfter=6,
            ),
        )
    )

    # Swapped column order: Patient Value is the LAST column
    test_cell_style = ParagraphStyle("TC3", parent=styles["Normal"], fontSize=9.5, leading=12)
    thyroid_rows = [
        ["Investigation", "Biological Ref. Interval", "Unit", "Patient Value"],
        [
            Paragraph("<b>TSH (Thyroid Stimulating Hormone)</b><br/><font size='7.5' color='#64748B'>Method: Chemiluminescence (CLIA)</font>", test_cell_style),
            "0.40 - 4.50",
            "uIU/mL",
            "8.40",
        ],
        [
            Paragraph("<b>Free T4 (FT4)</b><br/><font size='7.5' color='#64748B'>Method: Competitive CLIA</font>", test_cell_style),
            "0.80 - 1.80",
            "ng/dL",
            "0.62",
        ],
        [
            Paragraph("<b>Free T3 (FT3)</b><br/><font size='7.5' color='#64748B'>Method: Competitive CLIA</font>", test_cell_style),
            "2.00 - 4.40",
            "pg/mL",
            "2.85",
        ],
        [
            Paragraph("<b>Total T4 (Thyroxine)</b><br/><font size='7.5' color='#64748B'>Method: Immunoassay</font>", test_cell_style),
            "5.0 - 12.0",
            "mcg/dL",
            "4.1",
        ],
        [
            Paragraph("<b>Total T3 (Triiodothyronine)</b><br/><font size='7.5' color='#64748B'>Method: Immunoassay</font>", test_cell_style),
            "78 - 180",
            "ng/dL",
            "112",
        ],
    ]

    thyroid_table = Table(
        thyroid_rows,
        colWidths=[3.15 * inch, 1.75 * inch, 1.15 * inch, 1.25 * inch],
    )
    thyroid_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EDE9FE")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#4C1D95")),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("LINEABOVE", (0, 0), (-1, 0), 1, colors.HexColor("#4C1D95")),
                ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#4C1D95")),
                ("LINEBELOW", (0, 1), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("FONTNAME", (1, 1), (2, -1), "Helvetica"),
                ("FONTNAME", (3, 1), (3, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9.5),
                ("ALIGN", (1, 0), (3, -1), "CENTER"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    story.append(thyroid_table)
    story.append(Spacer(1, 16))

    note_style = ParagraphStyle("Note3", parent=styles["Normal"], fontSize=8.5, leading=12.5, textColor=colors.HexColor("#475569"))
    story.append(
        Paragraph(
            "<b>Clinical Assay Note:</b> Reference intervals reflect standard non-pregnant adult ranges "
            "(American Thyroid Association / MedlinePlus). High-dose biotin supplements may interfere "
            "with certain thyroid immunoassays. Discuss results with your physician.",
            note_style,
        )
    )
    story.append(Spacer(1, 14))
    story.append(Paragraph("Authorized Signatory: Dr. R. Subramanian, MD (SYNTHETIC SAMPLE)", note_style))

    doc.build(story, onFirstPage=draw_synthetic_header_footer, onLaterPages=draw_synthetic_header_footer)


# ---------------------------------------------------------------------------
# Report 4: Combined Blood Sugar & Metabolic Panel (Multi-Section Grouped)
# ---------------------------------------------------------------------------
def create_combined_metabolic_sugar():
    """
    Layout 4: Multi-Section Grouped Panel Report.
    Sections: Blood Sugar / Diabetes, Kidney Function, Liver Function, Electrolytes.
    Columns: Test | Value | Unit | Normal Range | Interpretation
    Uses "to" range syntax (e.g., "70 to 99") and includes Critical High values.
    """
    doc = build_doc("04_combined_metabolic_sugar.pdf")
    styles = getSampleStyleSheet()
    story = []

    story.append(
        Paragraph(
            "METROCARE PATHOLOGY &amp; BIOCHEMISTRY (SYNTHETIC LAB)",
            ParagraphStyle(
                "Title4",
                parent=styles["Heading1"],
                fontName="Helvetica-Bold",
                fontSize=15,
                textColor=colors.HexColor("#065F46"),
                spaceAfter=2,
            ),
        )
    )
    story.append(
        Paragraph(
            "Comprehensive Blood Sugar &amp; Metabolic Health Panel | SYNTHETIC SAMPLE",
            ParagraphStyle("Sub4", parent=styles["Normal"], fontSize=9.5, textColor=colors.HexColor("#334155"), spaceAfter=10),
        )
    )

    # Patient header table
    pat_data = [
        ["Patient Name: David Chen", "Patient ID: SYN-1004", "Age / Sex: 56 Y / Male"],
        ["Collection Date: 2026-11-22 07:40", "Fasting Status: Fasting (10 hrs)", "Physician: Dr. Sarah Al-Mansoor, MD"],
    ]
    pat_table = Table(pat_data, colWidths=[2.4 * inch, 2.2 * inch, 2.7 * inch])
    pat_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#ECFDF5")),
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#065F46")),
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(pat_table)
    story.append(Spacer(1, 12))

    # Multi-section grouped table
    grouped_rows = [
        ["Test", "Value", "Unit", "Normal Range", "Interpretation"],
        # Section 1
        ["BLOOD SUGAR / DIABETES PANEL", "", "", "", ""],
        ["Fasting Blood Glucose", "428", "mg/dL", "70 to 99", "Critical High"],
        ["HbA1c (Glycated Hemoglobin)", "8.6", "%", "< 5.7", "High"],
        # Section 2
        ["KIDNEY FUNCTION PANEL", "", "", "", ""],
        ["Serum Creatinine", "1.0", "mg/dL", "0.7 to 1.2", "Normal"],
        ["Blood Urea Nitrogen (BUN)", "16", "mg/dL", "6 to 20", "Normal"],
        # Section 3
        ["LIVER FUNCTION PANEL", "", "", "", ""],
        ["ALT (Alanine Aminotransferase)", "58", "U/L", "4 to 36", "High"],
        ["AST (Aspartate Aminotransferase)", "29", "U/L", "8 to 33", "Normal"],
        # Section 4
        ["ELECTROLYTES", "", "", "", ""],
        ["Serum Sodium", "138", "mEq/L", "135 to 145", "Normal"],
        ["Serum Potassium", "6.3", "mEq/L", "3.5 to 5.0", "Critical High"],
    ]

    section_row_indices = [1, 4, 7, 10]
    critical_row_indices = [2, 12]
    high_row_indices = [3, 8]

    style_cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#065F46")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
        ("ALIGN", (1, 0), (1, -1), "RIGHT"),
        ("ALIGN", (4, 0), (4, -1), "CENTER"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 6),
        ("RIGHTPADDING", (0, 0), (-1, -1), 6),
    ]

    for idx in section_row_indices:
        style_cmds.extend(
            [
                ("SPAN", (0, idx), (-1, idx)),
                ("BACKGROUND", (0, idx), (-1, idx), colors.HexColor("#D1FAE5")),
                ("TEXTCOLOR", (0, idx), (-1, idx), colors.HexColor("#065F46")),
                ("FONTNAME", (0, idx), (-1, idx), "Helvetica-Bold"),
            ]
        )

    for idx in critical_row_indices:
        style_cmds.extend(
            [
                ("BACKGROUND", (0, idx), (-1, idx), colors.HexColor("#FEE2E2")),
                ("TEXTCOLOR", (4, idx), (4, idx), colors.HexColor("#991B1B")),
                ("FONTNAME", (4, idx), (4, idx), "Helvetica-Bold"),
                ("FONTNAME", (1, idx), (1, idx), "Helvetica-Bold"),
            ]
        )

    for idx in high_row_indices:
        style_cmds.extend(
            [
                ("TEXTCOLOR", (4, idx), (4, idx), colors.HexColor("#B45309")),
                ("FONTNAME", (4, idx), (4, idx), "Helvetica-Bold"),
            ]
        )

    panel_table = Table(
        grouped_rows,
        colWidths=[2.55 * inch, 0.85 * inch, 0.9 * inch, 1.55 * inch, 1.45 * inch],
    )
    panel_table.setStyle(TableStyle(style_cmds))
    story.append(panel_table)
    story.append(Spacer(1, 12))

    # Critical value callout box
    alert_box = Table(
        [
            [
                Paragraph(
                    "<b>CRITICAL VALUE ALERT (SYNTHETIC SAMPLE):</b> Fasting Blood Glucose (428 mg/dL; "
                    "critical threshold &gt; 400 mg/dL) and Serum Potassium (6.3 mEq/L; critical threshold "
                    "&gt; 6.0 mEq/L) exceed standard laboratory critical limits. In a real clinical setting, "
                    "critical results require immediate physician notification and urgent medical evaluation.",
                    ParagraphStyle("Alert4", parent=styles["Normal"], fontSize=8.5, leading=12, textColor=colors.HexColor("#991B1B")),
                )
            ]
        ],
        colWidths=[7.3 * inch],
    )
    alert_box.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#FEF2F2")),
                ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#DC2626")),
                ("TOPPADDING", (0, 0), (-1, -1), 7),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
            ]
        )
    )
    story.append(alert_box)
    story.append(Spacer(1, 10))
    story.append(
        Paragraph(
            "Reference ranges sourced from ADA / MedlinePlus adult male standards. "
            "Report Verified By: Dr. Owen Grant, MD (Clinical Biochemistry - SYNTHETIC SAMPLE)",
            ParagraphStyle("Foot4", parent=styles["Normal"], fontSize=8, textColor=colors.HexColor("#475569")),
        )
    )

    doc.build(story, onFirstPage=draw_synthetic_header_footer, onLaterPages=draw_synthetic_header_footer)


# ---------------------------------------------------------------------------
# Report 5: Radiology-Style Text Report (Chest X-Ray)
# ---------------------------------------------------------------------------
def create_radiology_report():
    """
    Layout 5: Diagnostic Radiology Text Report (PA and Lateral Chest X-Ray).
    Uses structured prose sections: Clinical Indication, Technique, Comparison,
    Findings, and Impression.
    """
    doc = build_doc("05_radiology_chest_xray.pdf")
    styles = getSampleStyleSheet()
    story = []

    story.append(
        Paragraph(
            "SUMMIT IMAGING &amp; RADIOLOGY ASSOCIATES (SYNTHETIC FACILITY)",
            ParagraphStyle(
                "Title5",
                parent=styles["Heading1"],
                fontName="Helvetica-Bold",
                fontSize=14.5,
                textColor=colors.HexColor("#1E293B"),
                spaceAfter=2,
            ),
        )
    )
    story.append(
        Paragraph(
            "Department of Diagnostic Radiology | FINAL IMAGING REPORT (SYNTHETIC SAMPLE)",
            ParagraphStyle("Sub5", parent=styles["Normal"], fontSize=9.5, textColor=colors.HexColor("#475569"), spaceAfter=10),
        )
    )

    # Exam Metadata Table
    exam_meta = [
        ["Patient Name:", "Priya Nair", "Patient ID:", "SYN-1005"],
        ["Age / Sex:", "52 Years / Female", "Exam Date:", "2026-11-25"],
        ["Exam:", "Chest X-Ray, 2 Views (PA & Lateral)", "Accession #:", "RAD-SYN-5092"],
        ["Referring Physician:", "Dr. Samuel Ortiz, MD", "Status:", "Final (SYNTHETIC SAMPLE)"],
    ]
    meta_table = Table(exam_meta, colWidths=[1.35 * inch, 2.25 * inch, 1.15 * inch, 2.55 * inch])
    meta_table.setStyle(
        TableStyle(
            [
                ("LINEABOVE", (0, 0), (-1, 0), 1.2, colors.HexColor("#334155")),
                ("LINEBELOW", (0, -1), (-1, -1), 1.2, colors.HexColor("#334155")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTNAME", (3, 0), (3, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(meta_table)
    story.append(Spacer(1, 14))

    heading_style = ParagraphStyle(
        "RadHeading",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "RadBody",
        parent=styles["Normal"],
        fontSize=10,
        leading=14.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=6,
    )

    sections = [
        (
            "CLINICAL INDICATION",
            "Persistent productive cough for 10 days with mild right-sided pleuritic chest discomfort. "
            "Evaluate for pulmonary infiltrate or effusion.",
        ),
        (
            "TECHNIQUE",
            "Standard upright posterior-anterior (PA) and left lateral chest radiographs were obtained.",
        ),
        (
            "COMPARISON",
            "No prior chest radiographs are available in the system for comparison.",
        ),
        (
            "FINDINGS",
            "<b>Lungs and Pleura:</b> There is a small focal patchy airspace opacity in the right lower lobe, "
            "accompanied by mild bibasilar interstitial prominence. The left lung is otherwise well aerated. "
            "No pneumothorax is identified. The costophrenic angles are sharp without evidence of a large "
            "pleural effusion.<br/><br/>"
            "<b>Heart and Mediastinum:</b> The cardiomediastinal silhouette is normal in size and contour "
            "(no cardiomegaly). Mild atherosclerotic calcification is noted along the aortic knob. "
            "The hilar contours are symmetric and unremarkable.<br/><br/>"
            "<b>Osseous Structures and Soft Tissues:</b> Mild anterior osteophytic spurring is present along "
            "the mid-thoracic vertebral bodies, consistent with mild degenerative change. No acute displaced "
            "rib fracture is visualized. Visualized upper abdominal soft tissues are unremarkable.",
        ),
        (
            "IMPRESSION",
            "1. Small focal patchy airspace opacity in the right lower lobe; clinical correlation is "
            "recommended to evaluate for possible early lower respiratory infection versus atelectasis.<br/>"
            "2. No pneumothorax, large pleural effusion, or cardiomegaly.<br/>"
            "3. Mild thoracic spine degenerative changes and mild aortic knob calcification.<br/>"
            "4. Follow-up imaging may be considered by the ordering clinician to confirm resolution if clinically indicated.",
        ),
    ]

    for heading, body in sections:
        story.append(Paragraph(heading, heading_style))
        story.append(Paragraph(body, body_style))

    story.append(Spacer(1, 16))
    story.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#CBD5E1")))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>Interpreted &amp; Electronically Signed By:</b> Dr. Hannah Brooks, MD (Board-Certified Radiologist)<br/>"
            "Date Signed: 2026-11-25 16:05 | Report Identifier: SYNTHETIC SAMPLE",
            ParagraphStyle("Sig5", parent=styles["Normal"], fontSize=8.5, leading=12, textColor=colors.HexColor("#475569")),
        )
    )

    doc.build(story, onFirstPage=draw_synthetic_header_footer, onLaterPages=draw_synthetic_header_footer)


# ---------------------------------------------------------------------------
# Report 6: Discharge-Summary-Style Text Report
# ---------------------------------------------------------------------------
def create_discharge_summary():
    """
    Layout 6: Hospital Inpatient Discharge Summary Text Report.
    Structured narrative with admission details, hospital course, discharge
    condition, follow-up instructions, and warning signs to watch for.
    """
    doc = build_doc("06_discharge_summary.pdf")
    styles = getSampleStyleSheet()
    story = []

    story.append(
        Paragraph(
            "RIVERBEND GENERAL HOSPITAL (SYNTHETIC FACILITY)",
            ParagraphStyle(
                "Title6",
                parent=styles["Heading1"],
                fontName="Helvetica-Bold",
                fontSize=15,
                textColor=colors.HexColor("#1D4ED8"),
                spaceAfter=2,
            ),
        )
    )
    story.append(
        Paragraph(
            "INPATIENT DISCHARGE SUMMARY | SYNTHETIC SAMPLE",
            ParagraphStyle("Sub6", parent=styles["Normal"], fontSize=10, fontName="Helvetica-Bold", textColor=colors.HexColor("#475569"), spaceAfter=10),
        )
    )

    # Admission/Discharge Summary Grid
    adm_rows = [
        ["Patient Name:", "Robert Alvarez", "MRN / Patient ID:", "SYN-1006"],
        ["Age / Sex:", "61 Years / Male", "Ward / Service:", "General Internal Medicine"],
        ["Admission Date:", "2026-11-18", "Discharge Date:", "2026-11-21"],
        ["Attending Physician:", "Dr. Kavita Rao, MD", "Discharge Disposition:", "Home (Self-Care)"],
    ]
    adm_table = Table(adm_rows, colWidths=[1.4 * inch, 2.2 * inch, 1.5 * inch, 2.2 * inch])
    adm_table.setStyle(
        TableStyle(
            [
                ("BOX", (0, 0), (-1, -1), 0.75, colors.HexColor("#1D4ED8")),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#BFDBFE")),
                ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EFF6FF")),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
                ("FONTNAME", (3, 0), (3, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    story.append(adm_table)
    story.append(Spacer(1, 12))

    sec_style = ParagraphStyle(
        "Sec6",
        parent=styles["Heading3"],
        fontName="Helvetica-Bold",
        fontSize=10.5,
        textColor=colors.HexColor("#1E3A8A"),
        spaceBefore=8,
        spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "Body6",
        parent=styles["Normal"],
        fontSize=9.5,
        leading=14,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=5,
    )

    sections = [
        (
            "REASON FOR ADMISSION",
            "Admitted from the Emergency Department for evaluation and inpatient management of "
            "acute febrile lower respiratory tract illness accompanied by mild volume depletion "
            "(dehydration) and transient hyperglycemia.",
        ),
        (
            "BRIEF HOSPITAL COURSE",
            "On arrival, the patient was febrile (38.6 C), mildly tachycardic, and required brief "
            "low-flow supplemental oxygen (2 L/min via nasal cannula) to maintain peripheral oxygen "
            "saturation (SpO2) above 94%. Intravenous isotonic fluid rehydration and empiric inpatient "
            "medical therapy were initiated per hospital protocol. Over the next 48 hours, the patient's "
            "fever resolved, heart rate normalized, and he was successfully weaned off supplemental "
            "oxygen to room air. Capillary blood glucose readings stabilized with routine monitoring. "
            "By hospital day 3, he remained afebrile for more than 24 hours, hemodynamically stable, "
            "tolerating a regular oral diet, and ambulating independently without dyspnea.",
        ),
        (
            "KEY INVESTIGATIONS DURING ADMISSION",
            "- <b>Admission Chest Radiograph:</b> Mild left basilar airspace haziness; no pleural effusion.<br/>"
            "- <b>Laboratory Trend:</b> Initial elevated white blood cell count trended downward toward "
            "baseline prior to discharge; serum electrolytes and renal function remained within normal limits.<br/>"
            "- <b>Discharge Vital Signs:</b> Temperature 36.8 C, Blood Pressure 126/78 mmHg, "
            "Heart Rate 74 bpm, SpO2 97% on room air.",
        ),
        (
            "CONDITION AT DISCHARGE",
            "Clinically improved and stable. Afebrile, normotensive, breathing comfortably on room air, "
            "and able to resume light daily activities at home.",
        ),
        (
            "DISCHARGE PLAN &amp; FOLLOW-UP INSTRUCTIONS",
            "1. <b>Primary Care Follow-Up:</b> Schedule an outpatient follow-up appointment with your "
            "primary care physician within 5 to 7 days of discharge for repeat clinical evaluation and "
            "review of blood sugar logs.<br/>"
            "2. <b>Home Care &amp; Activity:</b> Maintain adequate oral hydration, prioritize rest, and "
            "gradually increase physical activity as tolerated. Follow the printed discharge medication "
            "reconciliation sheet provided separately by the hospital pharmacy.<br/>"
            "3. <b>When to Seek Urgent Medical Care:</b> Return to the Emergency Department or contact "
            "your doctor promptly if you experience worsening shortness of breath, chest pain, persistent "
            "or returning fever above 38.0 C, dizziness, confusion, or inability to keep fluids down.",
        ),
    ]

    for heading, text in sections:
        story.append(Paragraph(heading, sec_style))
        story.append(Paragraph(text, body_style))

    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=0.75, color=colors.HexColor("#CBD5E1")))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>Attending Physician Signature:</b> Dr. Kavita Rao, MD (Internal Medicine)<br/>"
            "Signed Electronically: 2026-11-21 11:15 | Document Type: SYNTHETIC SAMPLE",
            ParagraphStyle("Sig6", parent=styles["Normal"], fontSize=8.5, leading=12, textColor=colors.HexColor("#475569")),
        )
    )

    doc.build(story, onFirstPage=draw_synthetic_header_footer, onLaterPages=draw_synthetic_header_footer)


# ---------------------------------------------------------------------------
# Main entry point
# ---------------------------------------------------------------------------
def main():
    """Generate all 6 synthetic sample medical report PDFs."""
    generators = [
        ("01_cbc_report.pdf", create_cbc_report),
        ("02_lipid_profile.pdf", create_lipid_profile),
        ("03_thyroid_panel.pdf", create_thyroid_panel),
        ("04_combined_metabolic_sugar.pdf", create_combined_metabolic_sugar),
        ("05_radiology_chest_xray.pdf", create_radiology_report),
        ("06_discharge_summary.pdf", create_discharge_summary),
    ]

    for filename, generator_fn in generators:
        generator_fn()
        print(f"Created: {SAMPLES_DIR / filename}")


if __name__ == "__main__":
    main()
