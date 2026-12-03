"""
Medical Report Explainer - Main Streamlit App (Stage 1)

Stage 1 provides a basic web interface where a user can upload a PDF
medical report and view the raw text extracted from it in memory.
"""

import io
import streamlit as st

from modules.extraction import extract_text_from_pdf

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
        st.subheader("Extracted Text")
        if extracted_text:
            st.text_area(
                label="Raw text from your PDF",
                value=extracted_text,
                height=400,
            )
        else:
            st.info(
                "No selectable text was found in this PDF. "
                "It may be a scanned image or photo, which is not supported yet."
            )
