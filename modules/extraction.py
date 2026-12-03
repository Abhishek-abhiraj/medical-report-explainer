"""
PDF text extraction utilities (Stage 1).

Uses pdfplumber to extract text from PDF files in memory.
"""

import pdfplumber


def extract_text_from_pdf(pdf_file) -> str:
    """
    Extract text from all pages of an uploaded PDF file.

    Args:
        pdf_file: A file-like object (such as io.BytesIO) containing PDF bytes.

    Returns:
        A single string with the extracted text from all pages,
        or an empty string if no text was found.
    """
    pages_text = []

    with pdfplumber.open(pdf_file) as pdf:
        for page_number, page in enumerate(pdf.pages, start=1):
            text = page.extract_text()
            if text:
                pages_text.append(f"--- Page {page_number} ---\n{text.strip()}")

    return "\n\n".join(pages_text)
