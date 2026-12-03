"""
Medical Report Explainer - Main Streamlit App (Stage 4)

Stage 4 adds the Gemini LLM plain-language explanation layer on top of Stage 3:
- Extracts text from an uploaded PDF in memory (never saved to disk)
- Parses lab test rows and classifies each value using rule-based Python (no AI)
- Adds a button + loading spinner to generate a plain-language explanation via Gemini:
  * For lab reports: sends ONLY the parsed results table (never the raw text)
  * For radiology reports & discharge summaries: sends the extracted report text
- Handles missing API keys and API errors gracefully without crashing
"""

import hashlib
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

# Color styles for each status label (high-contrast text + background color)
STATUS_STYLES = {
    "Normal": "background-color: #DCFCE7; color: #166534; font-weight: 600;",
    "Low": "background-color: #DBEAFE; color: #1E40AF; font-weight: 600;",
    "High": "background-color: #FEF3C7; color: #92400E; font-weight: 600;",
    "Critical Low": "background-color: #FEE2E2; color: #991B1B; font-weight: 700;",
    "Critical High": "background-color: #FEE2E2; color: #991B1B; font-weight: 700;",
    "Critical": "background-color: #FEE2E2; color: #991B1B; font-weight: 700;",
    "Unknown": "background-color: #F1F5F9; color: #334155; font-weight: 600;",
}


def format_numeric_value(val) -> str:
    """Format a float cleanly for display (e.g., 245.0 -> '245', 11.2 -> '11.2')."""
    if pd.isna(val):
        return ""
    return f"{float(val):g}"


def style_status_cell(status: str) -> str:
    """Return CSS color styling for a single status cell in the results table."""
    return STATUS_STYLES.get(str(status), "")


def build_styled_results_table(classified_df: pd.DataFrame):
    """
    Prepare a reader-friendly DataFrame with color-coded Status cells
    (both text label and background/text color).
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


def render_explanation_section(
    file_fingerprint: str,
    is_lab_report: bool,
    classified_df: pd.DataFrame,
    extracted_text: str,
) -> None:
    """
    Render the Stage 4 AI explanation button, spinner, error handling, and output.

    For lab reports, ONLY `classified_df` is passed to `explain_lab_report()`.
    For text reports (radiology / discharge summaries), `extracted_text` is passed
    to `explain_text_report()`.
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

    # Clear any previous file's explanation when the user uploads a new PDF
    if st.session_state.get("explained_file_id") != file_fingerprint:
        st.session_state["explained_file_id"] = file_fingerprint
        st.session_state["explanation_text"] = None

    if st.button("Generate Plain-Language Explanation", type="primary"):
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

    # Display the explanation if one has been generated for this uploaded file
    if st.session_state.get("explanation_text"):
        st.markdown(st.session_state["explanation_text"])
        st.info(
            "Remember: This AI explanation is only for helping you understand what is "
            "written in your report. It is **not medical advice** — please review your "
            "report with your doctor."
        )


# Configure the browser tab title and page layout
st.set_page_config(
    page_title="Medical Report Explainer",
    layout="centered",
)

# Page title
st.title("Medical Report Explainer")

# Always-visible medical disclaimer banner
st.warning(
    "**Disclaimer:** This tool is for informational and educational purposes only. "
    "It is **not medical advice** and does not diagnose conditions or recommend "
    "treatments. Always consult a qualified doctor about your medical report."
)

# PDF file uploader (processed in memory only; nothing is saved to disk)
uploaded_file = st.file_uploader(
    "Upload a medical report (PDF)",
    type=["pdf"],
    help="Your file is processed in memory only and is not stored.",
)

if uploaded_file is not None:
    # Read the uploaded file bytes in memory without saving to disk
    raw_pdf_bytes = uploaded_file.getvalue()
    pdf_bytes = io.BytesIO(raw_pdf_bytes)
    file_fingerprint = hashlib.sha256(raw_pdf_bytes).hexdigest()

    try:
        extracted_text = extract_text_from_pdf(pdf_bytes)
    except Exception as error:
        st.error(f"Could not read the PDF file. Please check that it is a valid PDF. ({error})")
    else:
        if not extracted_text:
            st.info(
                "No selectable text was found in this PDF. "
                "It may be a scanned image or photo, which is not supported yet."
            )
        else:
            # Parse lab tests from the extracted text and classify each value using code (no AI)
            parsed_df = parse_lab_report(extracted_text)
            classified_df = classify_lab_results(parsed_df, report_text=extracted_text)
            is_lab_report = not classified_df.empty

            if is_lab_report:
                st.subheader("Parsed Lab Results")

                # Quick summary counts across statuses
                total_count = len(classified_df)
                normal_count = int((classified_df["status"] == "Normal").sum())
                low_count = int((classified_df["status"] == "Low").sum())
                high_count = int((classified_df["status"] == "High").sum())
                critical_count = int(
                    classified_df["status"].isin(["Critical Low", "Critical High", "Critical"]).sum()
                )

                col1, col2, col3, col4, col5 = st.columns(5)
                col1.metric("Total Tests", total_count)
                col2.metric("Normal", normal_count)
                col3.metric("Low", low_count)
                col4.metric("High", high_count)
                col5.metric("Critical", critical_count)

                if critical_count > 0:
                    st.error(
                        "One or more results are marked as **Critical**. "
                        "Please contact a doctor or seek urgent medical review promptly."
                    )

                styled_table = build_styled_results_table(classified_df)
                st.dataframe(styled_table, width="stretch", hide_index=True)

                with st.expander("View Raw Extracted Text"):
                    st.text_area(
                        label="Raw text from your PDF",
                        value=extracted_text,
                        height=350,
                    )
            else:
                st.info(
                    "No structured lab results table was detected in this PDF. "
                    "It may be a text-based report (such as a radiology report or discharge summary)."
                )
                st.subheader("Extracted Text")
                st.text_area(
                    label="Raw text from your PDF",
                    value=extracted_text,
                    height=400,
                )

            # Stage 4: Plain-language AI explanation section
            render_explanation_section(
                file_fingerprint=file_fingerprint,
                is_lab_report=is_lab_report,
                classified_df=classified_df,
                extracted_text=extracted_text,
            )
