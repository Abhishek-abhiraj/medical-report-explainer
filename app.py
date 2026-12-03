"""
Medical Report Explainer - Main Streamlit App (Stage 3)

Stage 3 adds rule-based lab report parsing and classification (no AI/LLM):
- Extracts text from an uploaded PDF in memory (never saved to disk)
- Parses lab test rows (test name, value, unit, reference range)
- Classifies each result as Low, Normal, High, Critical Low, Critical High, or Unknown
- Displays the parsed table with color-coded status (text label + color)
"""

import io
import pandas as pd
import streamlit as st

from modules.classifier import classify_lab_results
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
    pdf_bytes = io.BytesIO(uploaded_file.getvalue())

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

            if not classified_df.empty:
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
