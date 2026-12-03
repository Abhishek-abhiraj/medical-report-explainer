"""
Medical Report Explainer - Main Streamlit App (Stage 5: UI Polish)

Stage 5 polishes the user interface without changing any parsing,
classification, or LLM explanation logic from earlier stages:
1. Short three-step flow at the top: Upload -> Analyze -> Results
2. "Try a sample report" button to demo any synthetic file in `samples/`
3. Critical and abnormal lab values shown first in a highlighted section,
   followed by the full color-coded results table
4. AI explanation sections rendered as expandable panels
5. Download buttons for both PDF and Text (.txt) summaries, generated in memory only
6. Clear, friendly messages when no lab values are found or a file cannot be read
7. Prominent medical disclaimer kept visible at the top
8. Clean responsive layout designed to work comfortably on phone screens
9. Never relies on color alone — every status and indicator includes a text label

Privacy: Uploaded files are processed in memory only and are never saved to disk.
"""

import hashlib
import html
import io

import pandas as pd
import streamlit as st

from modules.classifier import classify_lab_results
from modules.explainer import (
    DEFAULT_MODEL,
    ExplainerAPIError,
    ExplainerError,
    MissingAPIKeyError,
    detect_text_report_type,
    explain_lab_report,
    explain_text_report,
)
from modules.extraction import extract_text_from_pdf, parse_lab_report
from modules.ui_helpers import (
    CRITICAL_STATUSES,
    build_pdf_export,
    build_text_export,
    format_numeric_value,
    get_available_sample_reports,
    get_export_filename,
    get_status_counts,
    load_sample_report_bytes,
    split_attention_and_normal,
    split_explanation_sections,
    status_plain_note,
)

# High-contrast cell colors for the full lab results table (always paired with text labels)
STATUS_STYLES = {
    "Normal": "background-color: #DCFCE7; color: #166534; font-weight: 600;",
    "Low": "background-color: #DBEAFE; color: #1E40AF; font-weight: 600;",
    "High": "background-color: #FEF3C7; color: #92400E; font-weight: 600;",
    "Critical Low": "background-color: #FEE2E2; color: #991B1B; font-weight: 700;",
    "Critical High": "background-color: #FEE2E2; color: #991B1B; font-weight: 700;",
    "Critical": "background-color: #FEE2E2; color: #991B1B; font-weight: 700;",
    "Unknown": "background-color: #F1F5F9; color: #334155; font-weight: 600;",
}

# CSS class suffixes for status badges and attention cards
STATUS_CSS_KEY = {
    "Critical High": "critical",
    "Critical Low": "critical",
    "Critical": "critical",
    "High": "high",
    "Low": "low",
    "Normal": "normal",
    "Unknown": "unknown",
}


def inject_responsive_css() -> None:
    """Inject clean, mobile-friendly CSS styles with accessible contrast."""
    css = """
        <style>
        /* Keep container comfortable on both desktop and small phone screens */
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 860px;
        }

        /* Top disclaimer banner (always visible, explicit text heading + border) */
        .mre-disclaimer {
            background-color: #FFFBEB;
            border: 1.5px solid #D97706;
            border-left: 6px solid #B45309;
            border-radius: 10px;
            padding: 0.9rem 1rem;
            margin: 0.5rem 0 1rem 0;
            color: #78350F;
            font-size: 0.93rem;
            line-height: 1.45;
        }
        .mre-disclaimer-title {
            font-weight: 700;
            font-size: 0.82rem;
            letter-spacing: 0.04em;
            text-transform: uppercase;
            color: #92400E;
            margin-bottom: 0.25rem;
        }

        /* 3-step flow bar: Upload -> Analyze -> Results */
        .mre-stepper {
            display: grid;
            grid-template-columns: repeat(3, minmax(0, 1fr));
            gap: 0.6rem;
            margin: 0.4rem 0 1.25rem 0;
        }
        .mre-step {
            border-radius: 10px;
            padding: 0.65rem 0.75rem;
            border: 1.5px solid #CBD5E1;
            background-color: #F8FAFC;
            color: #334155;
        }
        .mre-step--current {
            border-color: #2563EB;
            background-color: #EFF6FF;
            color: #1E3A8A;
        }
        .mre-step--done {
            border-color: #16A34A;
            background-color: #F0FDF4;
            color: #14532D;
        }
        .mre-step--issue {
            border-color: #DC2626;
            background-color: #FEF2F2;
            color: #7F1D1D;
        }
        .mre-step-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 0.35rem;
            flex-wrap: wrap;
            margin-bottom: 0.2rem;
        }
        .mre-step-title {
            font-weight: 700;
            font-size: 0.92rem;
        }
        .mre-step-state {
            font-size: 0.72rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            padding: 0.12rem 0.45rem;
            border-radius: 999px;
            border: 1px solid currentColor;
        }
        .mre-step-desc {
            font-size: 0.8rem;
            opacity: 0.9;
            line-height: 1.3;
        }

        /* Active report badge strip */
        .mre-source-bar {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.5rem;
            background-color: #F8FAFC;
            border: 1px solid #CBD5E1;
            border-radius: 10px;
            padding: 0.65rem 0.9rem;
            margin: 0.5rem 0 1rem 0;
            color: #0F172A;
            font-size: 0.9rem;
        }
        .mre-source-tag {
            font-size: 0.75rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            padding: 0.18rem 0.55rem;
            border-radius: 999px;
            background-color: #E2E8F0;
            color: #1E293B;
        }

        /* Responsive summary metric grid (adapts cleanly on phone screens) */
        .mre-metrics {
            display: grid;
            grid-template-columns: repeat(5, minmax(0, 1fr));
            gap: 0.55rem;
            margin: 0.5rem 0 1rem 0;
        }
        .mre-metric-card {
            border-radius: 10px;
            padding: 0.65rem 0.55rem;
            border: 1.5px solid #CBD5E1;
            background-color: #FFFFFF;
            text-align: center;
            color: #0F172A;
        }
        .mre-metric-label {
            font-size: 0.76rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            margin-bottom: 0.2rem;
        }
        .mre-metric-value {
            font-size: 1.45rem;
            font-weight: 800;
            line-height: 1.1;
        }
        .mre-metric--critical { border-color: #DC2626; background-color: #FEF2F2; color: #991B1B; }
        .mre-metric--high     { border-color: #D97706; background-color: #FFFBEB; color: #92400E; }
        .mre-metric--low      { border-color: #2563EB; background-color: #EFF6FF; color: #1E40AF; }
        .mre-metric--normal   { border-color: #16A34A; background-color: #F0FDF4; color: #166534; }

        /* Highlighted "Needs Attention" container & cards */
        .mre-attention-box {
            background-color: #FFF7ED;
            border: 1.5px solid #FB923C;
            border-radius: 12px;
            padding: 0.9rem 1rem;
            margin: 0.6rem 0 1.25rem 0;
        }
        .mre-attention-box--critical {
            background-color: #FEF2F2;
            border-color: #EF4444;
        }
        .mre-attention-box--normal {
            background-color: #F0FDF4;
            border-color: #22C55E;
            color: #14532D;
        }
        .mre-attention-card {
            background-color: #FFFFFF;
            border: 1px solid #CBD5E1;
            border-left: 6px solid #64748B;
            border-radius: 9px;
            padding: 0.75rem 0.85rem;
            margin-top: 0.6rem;
            color: #0F172A;
        }
        .mre-attention-card--critical { border-left-color: #DC2626; }
        .mre-attention-card--high     { border-left-color: #D97706; }
        .mre-attention-card--low      { border-left-color: #2563EB; }

        .mre-card-header {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.4rem;
            margin-bottom: 0.35rem;
        }
        .mre-card-test {
            font-weight: 700;
            font-size: 0.98rem;
            color: #0F172A;
        }
        .mre-card-values {
            font-size: 0.92rem;
            color: #1E293B;
            margin-bottom: 0.2rem;
        }
        .mre-card-note {
            font-size: 0.82rem;
            color: #475569;
        }

        /* Accessible status pill badges (always include explicit text) */
        .mre-badge {
            display: inline-block;
            font-size: 0.74rem;
            font-weight: 700;
            letter-spacing: 0.03em;
            text-transform: uppercase;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            border: 1px solid transparent;
        }
        .mre-badge--critical { background-color: #FEE2E2; color: #991B1B; border-color: #FCA5A5; }
        .mre-badge--high     { background-color: #FEF3C7; color: #92400E; border-color: #FCD34D; }
        .mre-badge--low      { background-color: #DBEAFE; color: #1E40AF; border-color: #93C5FD; }
        .mre-badge--normal   { background-color: #DCFCE7; color: #166534; border-color: #86EFAC; }
        .mre-badge--unknown  { background-color: #F1F5F9; color: #334155; border-color: #CBD5E1; }

        /* Status legend strip above full table */
        .mre-legend {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            gap: 0.45rem;
            margin: 0.35rem 0 0.7rem 0;
            font-size: 0.82rem;
        }

        /* Friendly callout box for unreadable files / no lab values found */
        .mre-friendly-box {
            border-radius: 10px;
            padding: 0.95rem 1rem;
            margin: 0.6rem 0 1rem 0;
            border: 1.5px solid #93C5FD;
            background-color: #EFF6FF;
            color: #1E3A8A;
            line-height: 1.5;
        }
        .mre-friendly-box--error {
            border-color: #FCA5A5;
            background-color: #FEF2F2;
            color: #7F1D1D;
        }
        .mre-friendly-title {
            font-weight: 700;
            font-size: 0.88rem;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            margin-bottom: 0.3rem;
        }

        /* Phone screen adjustments (<= 640px) */
        @media (max-width: 640px) {
            .block-container {
                padding-top: 1rem;
                padding-left: 0.85rem;
                padding-right: 0.85rem;
            }
            .mre-stepper {
                grid-template-columns: 1fr;
                gap: 0.45rem;
            }
            .mre-metrics {
                grid-template-columns: repeat(2, minmax(0, 1fr));
            }
            .mre-metric-card:first-child {
                grid-column: span 2;
            }
            .mre-card-header {
                flex-direction: column;
                align-items: flex-start;
            }
        }
        </style>
        """
    clean_css = "\n".join(line.strip() for line in css.splitlines() if line.strip())
    st.markdown(clean_css, unsafe_allow_html=True)


def render_top_disclaimer() -> None:
    """Render the always-visible medical disclaimer banner at the top of the page."""
    disclaimer_html = "".join(
        [
            '<div class="mre-disclaimer" role="note" aria-label="Medical disclaimer">',
            '<div class="mre-disclaimer-title">Important Disclaimer — Not Medical Advice</div>',
            "This tool is for informational and educational purposes only. It is ",
            "<strong>not medical advice</strong> and does not diagnose conditions or recommend ",
            "treatments or medicines. Always consult a qualified doctor about your medical report. ",
            "Uploaded files are processed <strong>in memory only</strong> and are never stored.",
            "</div>",
        ]
    )
    st.markdown(disclaimer_html, unsafe_allow_html=True)


def render_three_step_flow(active_step: int, step2_issue: bool = False) -> None:
    """
    Render the short 3-step user flow: Upload -> Analyze -> Results.

    Uses both visual styling and explicit text state labels (Done / Current / Next / Issue)
    so it never relies on color alone.
    """
    steps = [
        (1, "Upload", "Choose a PDF or try a sample"),
        (2, "Analyze", "Extract text & check lab ranges"),
        (3, "Results", "Review findings, explanation & export"),
    ]

    cards_html = []
    for num, title, desc in steps:
        if num == 2 and step2_issue:
            css_state = "mre-step--issue"
            state_label = "Issue"
        elif num < active_step:
            css_state = "mre-step--done"
            state_label = "Done"
        elif num == active_step:
            css_state = "mre-step--current"
            state_label = "Current"
        else:
            css_state = ""
            state_label = "Next"

        step_classes = f"mre-step {css_state}".strip()
        cards_html.append(
            "".join(
                [
                    f'<div class="{step_classes}">',
                    '<div class="mre-step-top">',
                    f'<span class="mre-step-title">{num}. {html.escape(title)}</span>',
                    f'<span class="mre-step-state">{html.escape(state_label)}</span>',
                    "</div>",
                    f'<div class="mre-step-desc">{html.escape(desc)}</div>',
                    "</div>",
                ]
            )
        )

    stepper_html = "".join(
        [
            '<div class="mre-stepper" aria-label="Progress steps">',
            "".join(cards_html),
            "</div>",
        ]
    )
    st.markdown(stepper_html, unsafe_allow_html=True)


def style_status_cell(status: str) -> str:
    """Return CSS color styling for a single Status cell in the results table."""
    return STATUS_STYLES.get(str(status), "")


def build_styled_results_table(classified_df: pd.DataFrame):
    """
    Prepare a reader-friendly DataFrame with color-coded Status cells.
    Every cell keeps its explicit text label (Normal, Low, High, Critical Low, etc.).
    """
    display_df = classified_df.copy()
    display_df["value"] = display_df["value"].apply(format_numeric_value)
    display_df = display_df.rename(
        columns={
            "test_name": "Test Name",
            "value": "Value",
            "unit": "Unit",
            "reference_range": "Reference Range",
            "status": "Status",
        }
    )
    return display_df.style.map(style_status_cell, subset=["Status"])


def render_summary_metrics(counts: dict[str, int]) -> None:
    """Render responsive summary count cards with explicit text labels."""
    cards = [
        ("Total Tests", counts["total"], ""),
        ("Critical", counts["critical"], "mre-metric--critical" if counts["critical"] > 0 else ""),
        ("High", counts["high"], "mre-metric--high" if counts["high"] > 0 else ""),
        ("Low", counts["low"], "mre-metric--low" if counts["low"] > 0 else ""),
        ("Normal", counts["normal"], "mre-metric--normal" if counts["normal"] > 0 else ""),
    ]
    cards_html = []
    for label, value, css_cls in cards:
        card_classes = f"mre-metric-card {css_cls}".strip()
        cards_html.append(
            "".join(
                [
                    f'<div class="{card_classes}">',
                    f'<div class="mre-metric-label">{html.escape(label)}</div>',
                    f'<div class="mre-metric-value">{value}</div>',
                    "</div>",
                ]
            )
        )
    metrics_html = "".join(['<div class="mre-metrics">', "".join(cards_html), "</div>"])
    st.markdown(metrics_html, unsafe_allow_html=True)


def render_highlighted_attention_section(classified_df: pd.DataFrame, counts: dict[str, int]) -> None:
    """
    Show Critical and Abnormal (High / Low) lab values FIRST in a highlighted section.

    Critical values always appear before High/Low values. Every value shows an
    explicit text status badge (never color alone).
    """
    attention_df, _ = split_attention_and_normal(classified_df)

    st.subheader("Needs Attention First (Critical & Abnormal Values)")

    if counts["critical"] > 0:
        st.error(
            "**CRITICAL VALUES DETECTED:** One or more results are marked as **Critical**. "
            "Please contact a doctor or seek urgent medical review promptly."
        )

    if attention_df.empty:
        normal_html = "".join(
            [
                '<div class="mre-attention-box mre-attention-box--normal">',
                '<span class="mre-badge mre-badge--normal">ALL NORMAL</span>',
                '<div style="margin-top: 0.45rem;">',
                "All parsed lab values in this report fall within their printed reference ranges. ",
                "Still review the complete report with your doctor.",
                "</div>",
                "</div>",
            ]
        )
        st.markdown(normal_html, unsafe_allow_html=True)
        return

    box_modifier = "mre-attention-box--critical" if counts["critical"] > 0 else ""
    summary_line = (
        f"Showing <strong>{len(attention_df)}</strong> value(s) outside the normal range "
        "(Critical values listed first, followed by High and Low values):"
    )

    cards_html = []
    for _, row in attention_df.iterrows():
        status = str(row["status"]).strip()
        css_key = STATUS_CSS_KEY.get(status, "unknown")
        test_name = html.escape(str(row["test_name"]))
        val_str = format_numeric_value(row["value"])
        unit = str(row["unit"]).strip() if pd.notna(row["unit"]) else ""
        ref = str(row["reference_range"]).strip() if pd.notna(row["reference_range"]) else ""
        value_display = html.escape(f"{val_str} {unit}".strip())
        ref_display = html.escape(ref) if ref else "Not printed in report"
        note = html.escape(status_plain_note(status))

        cards_html.append(
            "".join(
                [
                    f'<div class="mre-attention-card mre-attention-card--{css_key}">',
                    '<div class="mre-card-header">',
                    f'<span class="mre-card-test">{test_name}</span>',
                    f'<span class="mre-badge mre-badge--{css_key}">{html.escape(status)}</span>',
                    "</div>",
                    '<div class="mre-card-values">',
                    f"<strong>Result:</strong> {value_display}",
                    "&nbsp;&bull;&nbsp;",
                    f"<strong>Reference Range:</strong> {ref_display}",
                    "</div>",
                    f'<div class="mre-card-note">{note}</div>',
                    "</div>",
                ]
            )
        )

    box_classes = f"mre-attention-box {box_modifier}".strip()
    attention_html = "".join(
        [
            f'<div class="{box_classes}">',
            f'<div style="font-size: 0.92rem; color: #1E293B;">{summary_line}</div>',
            "".join(cards_html),
            "</div>",
        ]
    )
    st.markdown(attention_html, unsafe_allow_html=True)


def render_status_legend() -> None:
    """Render an accessible status legend pairing colors with explicit text labels."""
    legend_html = "".join(
        [
            '<div class="mre-legend" aria-label="Status label legend">',
            "<span><strong>Status labels:</strong></span>",
            '<span class="mre-badge mre-badge--critical">Critical High / Critical Low</span>',
            '<span class="mre-badge mre-badge--high">High</span>',
            '<span class="mre-badge mre-badge--low">Low</span>',
            '<span class="mre-badge mre-badge--normal">Normal</span>',
            '<span class="mre-badge mre-badge--unknown">Unknown</span>',
            "</div>",
        ]
    )
    st.markdown(legend_html, unsafe_allow_html=True)


def render_explanation_section(
    file_fingerprint: str,
    is_lab_report: bool,
    classified_df: pd.DataFrame,
    extracted_text: str,
) -> str | None:
    """
    Render the AI plain-language explanation controls and expandable section panels.

    Uses the exact Stage 4 explanation logic without modification:
    - For lab reports: sends ONLY `classified_df` to `explain_lab_report()`
    - For text reports: sends `extracted_text` to `explain_text_report()`

    Returns the currently available explanation text (or None if not generated yet).
    """
    st.divider()
    st.subheader("Plain-Language Explanation (AI)")

    if is_lab_report:
        st.caption(
            f"Powered by Google Gemini (`{DEFAULT_MODEL}`). "
            "Only your parsed lab results table above is sent for explanation — "
            "raw PDF text is not sent."
        )
    else:
        report_type = detect_text_report_type(extracted_text)
        st.caption(
            f"Detected report type: **{report_type}**. "
            f"Powered by Google Gemini (`{DEFAULT_MODEL}`)."
        )

    # Clear any previous report's explanation when switching to a different file or sample
    if st.session_state.get("explained_file_id") != file_fingerprint:
        st.session_state["explained_file_id"] = file_fingerprint
        st.session_state["explanation_text"] = None

    if st.button(
        "Generate Plain-Language Explanation",
        type="primary",
        width="stretch",
        key="generate_explanation_btn",
    ):
        with st.spinner("Generating plain-language explanation with Gemini..."):
            try:
                if is_lab_report:
                    # Send ONLY the parsed/classified lab table, never the raw PDF text
                    explanation = explain_lab_report(classified_df)
                else:
                    # Send the extracted report text for radiology / discharge summaries
                    explanation = explain_text_report(extracted_text)
            except MissingAPIKeyError as key_error:
                st.session_state["explanation_text"] = None
                st.error(
                    f"**Missing API Key:** {key_error}\n\n"
                    "Copy `.env.example` to `.env`, set `GEMINI_API_KEY=...`, "
                    "and click the button again."
                )
            except (ExplainerAPIError, ExplainerError) as api_error:
                st.session_state["explanation_text"] = None
                st.error(f"**Could not generate explanation:** {api_error}")
            except Exception as unexpected_error:
                st.session_state["explanation_text"] = None
                st.error(
                    "An unexpected error occurred while generating the explanation. "
                    f"Please try again. ({unexpected_error})"
                )
            else:
                st.session_state["explanation_text"] = explanation

    explanation_text = st.session_state.get("explanation_text")
    if explanation_text:
        st.caption("Tap or click any section below to expand or collapse it.")
        sections = split_explanation_sections(explanation_text)
        for idx, (section_title, section_body) in enumerate(sections):
            # Keep the first section ("Summary") open by default so the screen stays tidy on phones
            with st.expander(section_title, expanded=(idx == 0)):
                if section_body:
                    st.markdown(section_body)
                else:
                    st.caption("No details provided in this section.")

        st.info(
            "**Reminder (Not Medical Advice):** This AI explanation is only to help you "
            "understand what is written in your report. Please review your report with your doctor."
        )

    return explanation_text


def render_download_section(
    report_name: str,
    classified_df: pd.DataFrame,
    is_lab_report: bool,
    report_type: str | None,
    explanation_text: str | None,
) -> None:
    """
    Render in-memory download buttons for PDF and Text (.txt) exports.
    No files are written to disk at any point.
    """
    st.divider()
    st.subheader("Download Results")
    st.caption(
        "Export your results table and explanation as a PDF or plain-text file. "
        "Files are generated in memory only and are never saved on the server."
    )

    if not explanation_text:
        st.caption(
            "Tip: You can download the results now, or click **Generate Plain-Language Explanation** "
            "above first if you want the AI explanation included in your download."
        )

    text_data = build_text_export(
        report_name=report_name,
        classified_df=classified_df,
        is_lab_report=is_lab_report,
        report_type=report_type,
        explanation_text=explanation_text,
    )
    pdf_data = build_pdf_export(
        report_name=report_name,
        classified_df=classified_df,
        is_lab_report=is_lab_report,
        report_type=report_type,
        explanation_text=explanation_text,
    )

    col_pdf, col_txt = st.columns(2)
    with col_pdf:
        st.download_button(
            label="Download Summary (PDF)",
            data=pdf_data,
            file_name=get_export_filename(report_name, "pdf"),
            mime="application/pdf",
            width="stretch",
            key="download_pdf_btn",
        )
    with col_txt:
        st.download_button(
            label="Download Summary (Text .txt)",
            data=text_data,
            file_name=get_export_filename(report_name, "txt"),
            mime="text/plain",
            width="stretch",
            key="download_txt_btn",
        )


def main() -> None:
    """Run the Streamlit Medical Report Explainer app."""
    st.set_page_config(
        page_title="Medical Report Explainer",
        layout="centered",
    )
    inject_responsive_css()

    # Header
    st.title("Medical Report Explainer")
    st.caption("Understand your lab reports and medical summaries in simple language before seeing your doctor.")

    # Requirement (7): Always-visible disclaimer at the top
    render_top_disclaimer()

    # Requirement (1): Short 3-step flow (updated dynamically once we know the current stage)
    stepper_slot = st.empty()
    with stepper_slot.container():
        render_three_step_flow(active_step=1)

    # ------------------------------------------------------------------
    # STEP 1: Upload a PDF or Try a Sample Report
    # ------------------------------------------------------------------
    st.subheader("Step 1: Upload a Report or Try a Sample")

    uploaded_file = st.file_uploader(
        "Upload a medical report (PDF)",
        type=["pdf"],
        help="Your file is processed in memory only and is never stored.",
    )

    # Track when a user uploads a new file so it takes precedence cleanly
    if uploaded_file is not None:
        upload_token = f"{uploaded_file.name}:{uploaded_file.size}"
        if upload_token != st.session_state.get("last_upload_token"):
            st.session_state["last_upload_token"] = upload_token
            st.session_state["source_mode"] = "upload"
            st.session_state["active_sample_filename"] = None
    else:
        st.session_state["last_upload_token"] = None
        if st.session_state.get("source_mode") == "upload":
            st.session_state["source_mode"] = None

    # Requirement (2): "Try a sample report" button loading from samples/
    sample_reports = get_available_sample_reports()
    if sample_reports:
        with st.container(border=True):
            st.markdown("**Want to see how it works without uploading a file?**")
            sample_options = {item["filename"]: item["label"] for item in sample_reports}
            sample_filenames = list(sample_options.keys())

            default_idx = 0
            current_sample = st.session_state.get("active_sample_filename")
            if current_sample in sample_filenames:
                default_idx = sample_filenames.index(current_sample)

            selected_sample = st.selectbox(
                "Choose a synthetic sample report (fake patient data for demo)",
                options=sample_filenames,
                index=default_idx,
                format_func=lambda fname: sample_options[fname],
                key="sample_selector",
            )

            btn_col1, btn_col2 = st.columns([2, 1])
            with btn_col1:
                if st.button(
                    "Try a sample report",
                    type="primary",
                    width="stretch",
                    key="try_sample_btn",
                ):
                    st.session_state["source_mode"] = "sample"
                    st.session_state["active_sample_filename"] = selected_sample
            with btn_col2:
                if st.session_state.get("source_mode") == "sample":
                    if st.button(
                        "Clear sample",
                        width="stretch",
                        key="clear_sample_btn",
                    ):
                        st.session_state["active_sample_filename"] = None
                        st.session_state["source_mode"] = "upload" if uploaded_file is not None else None
                        st.rerun()

    # Decide which PDF bytes to process (always in memory, never saved to disk)
    raw_pdf_bytes: bytes | None = None
    active_report_name: str = ""
    source_tag: str = ""

    source_mode = st.session_state.get("source_mode")
    if source_mode == "upload" and uploaded_file is not None:
        raw_pdf_bytes = uploaded_file.getvalue()
        active_report_name = uploaded_file.name
        source_tag = "Uploaded PDF (In-Memory Only)"
    elif source_mode == "sample" and st.session_state.get("active_sample_filename"):
        sample_fname = st.session_state["active_sample_filename"]
        try:
            raw_pdf_bytes = load_sample_report_bytes(sample_fname)
            active_report_name = sample_fname
            source_tag = "Synthetic Sample Report (Demo)"
        except FileNotFoundError:
            st.error("The selected sample report could not be found in `samples/`.")
            raw_pdf_bytes = None

    if raw_pdf_bytes is None:
        st.caption(
            "Upload your own PDF above or click **Try a sample report** to move to Step 2 (Analyze)."
        )
        return

    # ------------------------------------------------------------------
    # STEP 2: Analyze (In Memory)
    # ------------------------------------------------------------------
    with stepper_slot.container():
        render_three_step_flow(active_step=2)

    file_fingerprint = hashlib.sha256(raw_pdf_bytes).hexdigest()

    source_bar_html = "".join(
        [
            '<div class="mre-source-bar">',
            f"<span><strong>Active Report:</strong> {html.escape(active_report_name)}</span>",
            f'<span class="mre-source-tag">{html.escape(source_tag)}</span>',
            "</div>",
        ]
    )
    st.markdown(source_bar_html, unsafe_allow_html=True)

    try:
        extracted_text = extract_text_from_pdf(io.BytesIO(raw_pdf_bytes))
    except Exception as error:
        with stepper_slot.container():
            render_three_step_flow(active_step=2, step2_issue=True)

        # Requirement (6): Clear friendly message when file can't be read
        unreadable_html = "".join(
            [
                '<div class="mre-friendly-box mre-friendly-box--error" role="alert">',
                '<div class="mre-friendly-title">Unable to Read This File</div>',
                "We could not open or read this PDF. This can happen if the file is damaged, ",
                "password-protected, or not a standard PDF document.<br><br>",
                "<strong>What you can try:</strong>",
                '<ul style="margin: 0.35rem 0 0 1.2rem; padding: 0;">',
                "<li>Download a fresh copy of the PDF from your lab or hospital portal.</li>",
                "<li>Make sure the file does not require a password to open.</li>",
                "<li>Click <strong>Try a sample report</strong> above to see a working demo.</li>",
                "</ul>",
                "</div>",
            ]
        )
        st.markdown(unreadable_html, unsafe_allow_html=True)
        with st.expander("Technical error details (optional)", expanded=False):
            st.code(str(error))
        return

    if not extracted_text:
        with stepper_slot.container():
            render_three_step_flow(active_step=2, step2_issue=True)

        # Requirement (6): Friendly message when PDF has no selectable text
        empty_text_html = "".join(
            [
                '<div class="mre-friendly-box" role="status">',
                '<div class="mre-friendly-title">No Readable Text Found in This PDF</div>',
                "We opened your PDF, but no selectable text was found inside it. ",
                "This usually means the file is a scanned image or photo of a paper report, ",
                "which is not supported yet.<br><br>",
                "<strong>What you can try:</strong>",
                '<ul style="margin: 0.35rem 0 0 1.2rem; padding: 0;">',
                "<li>Upload a digital PDF downloaded directly from your lab or clinic portal.</li>",
                "<li>Click <strong>Try a sample report</strong> above to explore a demo report.</li>",
                "</ul>",
                "</div>",
            ]
        )
        st.markdown(empty_text_html, unsafe_allow_html=True)
        return

    # Run the exact Stage 3 parsing and classification logic (unchanged)
    parsed_df = parse_lab_report(extracted_text)
    classified_df = classify_lab_results(parsed_df, report_text=extracted_text)
    is_lab_report = not classified_df.empty
    detected_report_type = None if is_lab_report else detect_text_report_type(extracted_text)

    # ------------------------------------------------------------------
    # STEP 3: Results
    # ------------------------------------------------------------------
    with stepper_slot.container():
        render_three_step_flow(active_step=3)

    st.divider()
    st.subheader("Step 3: Results")

    if is_lab_report:
        counts = get_status_counts(classified_df)
        render_summary_metrics(counts)

        # Requirement (3): Critical and abnormal values shown FIRST in a highlighted section
        render_highlighted_attention_section(classified_df, counts)

        # Full table shown after the highlighted section
        st.subheader("Full Lab Results Table")
        render_status_legend()

        styled_table = build_styled_results_table(classified_df)
        st.dataframe(styled_table, width="stretch", hide_index=True)

        with st.expander("View Raw Extracted Text", expanded=False):
            st.text_area(
                label="Raw text extracted from your PDF",
                value=extracted_text,
                height=300,
                disabled=True,
            )
    else:
        # Requirement (6): Clear friendly message when no lab values are found
        report_type_display = html.escape(detected_report_type or "Medical Text Report")
        no_lab_values_html = "".join(
            [
                '<div class="mre-friendly-box" role="status">',
                '<div class="mre-friendly-title">No Lab Values Found in This Report</div>',
                "We successfully read the text in this PDF, but we did not find a structured ",
                "lab results table (test name, numeric value, and reference range).<br><br>",
                "This usually means your file is a narrative medical document ",
                f"(detected as: <strong>{report_type_display}</strong>), ",
                "such as a radiology report or hospital discharge summary.<br><br>",
                "<strong>What you can do next:</strong> You can review the extracted text below and ",
                "click <strong>Generate Plain-Language Explanation</strong> to get an easy-to-read summary.",
                "</div>",
            ]
        )
        st.markdown(no_lab_values_html, unsafe_allow_html=True)

        with st.expander("View Extracted Report Text", expanded=False):
            st.text_area(
                label="Text extracted from your PDF",
                value=extracted_text,
                height=320,
                disabled=True,
            )

    # Requirement (4): Explanation sections rendered as expandable panels
    explanation_text = render_explanation_section(
        file_fingerprint=file_fingerprint,
        is_lab_report=is_lab_report,
        classified_df=classified_df,
        extracted_text=extracted_text,
    )

    # Requirement (5): Download results table + explanation (PDF or TXT, in memory only)
    render_download_section(
        report_name=active_report_name,
        classified_df=classified_df,
        is_lab_report=is_lab_report,
        report_type=detected_report_type,
        explanation_text=explanation_text,
    )


if __name__ == "__main__":
    main()
