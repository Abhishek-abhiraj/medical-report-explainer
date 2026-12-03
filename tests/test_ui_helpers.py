"""
Tests for Stage 5 UI polish helpers, in-memory exports, and Streamlit UI flows.

Verifies:
- Sample report discovery and in-memory loading from `samples/`
- Critical & abnormal sorting priority (Critical first, then High/Low)
- Splitting Markdown AI explanations into expandable section pairs
- In-memory Text (.txt) and PDF (.pdf) exports (including `<`, `>`, `&` escaping)
- Streamlit UI smoke tests via AppTest (disclaimer, 3-step flow, sample button,
  highlighted values, expandable explanation panels, friendly non-lab message)
"""

import io
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pdfplumber
import pytest
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "app.py"

from modules.classifier import classify_lab_results
from modules.extraction import extract_text_from_pdf, parse_lab_report
from modules.ui_helpers import (
    DISCLAIMER_TEXT,
    build_pdf_export,
    build_text_export,
    get_available_sample_reports,
    get_export_filename,
    get_status_counts,
    load_sample_report_bytes,
    split_attention_and_normal,
    split_explanation_sections,
)

SAMPLE_EXPLANATION_MD = """## Summary
Your report includes 8 blood tests covering blood sugar, kidneys, liver, and electrolytes.

## What needs attention
- **Fasting Blood Glucose** is marked **Critical High** (428 mg/dL vs 70 to 99).
- **Serum Potassium** is marked **Critical High** (6.3 mEq/L vs 3.5 to 5.0).
- **HbA1c** is marked **High** (8.6% vs < 5.7).

## Glossary of terms
- **HbA1c:** Average blood sugar over the past 2 to 3 months.
- **Serum Potassium:** An electrolyte important for nerve and heart function.

## Questions to ask your doctor
- What should I do right away about the two Critical High values?
- Should any of these tests be repeated?
"""


class TestSampleReportsLoading:
    def test_discovers_all_six_synthetic_samples(self):
        samples = get_available_sample_reports()
        filenames = [s["filename"] for s in samples]
        assert len(samples) == 6
        assert "04_combined_metabolic_sugar.pdf" in filenames
        assert "01_cbc_report.pdf" in filenames
        assert "05_radiology_chest_xray.pdf" in filenames
        assert "06_discharge_summary.pdf" in filenames
        # Default first sample includes Critical, High, and Normal values for best demo
        assert filenames[0] == "04_combined_metabolic_sugar.pdf"

    def test_loads_sample_bytes_in_memory(self):
        pdf_bytes = load_sample_report_bytes("04_combined_metabolic_sugar.pdf")
        assert pdf_bytes.startswith(b"%PDF-")
        text = extract_text_from_pdf(io.BytesIO(pdf_bytes))
        assert "Fasting Blood Glucose" in text

    def test_rejects_missing_or_traversal_sample_name(self):
        with pytest.raises(FileNotFoundError):
            load_sample_report_bytes("../app.py")


class TestAttentionSplittingAndCounts:
    def test_critical_values_come_before_abnormal_and_normal_excluded(self):
        df = pd.DataFrame(
            [
                {"test_name": "Platelets", "value": 245.0, "unit": "10^3/uL", "reference_range": "150 - 400", "status": "Normal"},
                {"test_name": "Hemoglobin", "value": 11.2, "unit": "g/dL", "reference_range": "13.5 - 17.5", "status": "Low"},
                {"test_name": "HbA1c", "value": 8.6, "unit": "%", "reference_range": "< 5.7", "status": "High"},
                {"test_name": "Glucose", "value": 428.0, "unit": "mg/dL", "reference_range": "70 to 99", "status": "Critical High"},
                {"test_name": "Sodium", "value": 118.0, "unit": "mEq/L", "reference_range": "135 - 145", "status": "Critical Low"},
                {"test_name": "Mystery", "value": 5.0, "unit": "", "reference_range": "", "status": "Unknown"},
            ]
        )

        attention_df, other_df = split_attention_and_normal(df)
        assert list(attention_df["status"]) == ["Critical High", "Critical Low", "High", "Low"]
        assert list(other_df["status"]) == ["Normal", "Unknown"]

        counts = get_status_counts(df)
        assert counts == {
            "total": 6,
            "critical": 2,
            "high": 1,
            "low": 1,
            "normal": 1,
            "unknown": 1,
        }


class TestExplanationSectionSplitting:
    def test_splits_four_standard_markdown_headings(self):
        sections = split_explanation_sections(SAMPLE_EXPLANATION_MD)
        titles = [title for title, _ in sections]
        assert titles == [
            "Summary",
            "What needs attention",
            "Glossary of terms",
            "Questions to ask your doctor",
        ]
        assert "Fasting Blood Glucose" in sections[1][1]
        assert "HbA1c" in sections[2][1]

    def test_fallback_when_no_headings_present(self):
        sections = split_explanation_sections("Simple explanation without markdown headings.")
        assert len(sections) == 1
        assert sections[0][0] == "Plain-Language Explanation"
        assert "Simple explanation" in sections[0][1]

    def test_empty_input_returns_empty_list(self):
        assert split_explanation_sections("") == []
        assert split_explanation_sections("   ") == []


class TestInMemoryExports:
    def _sample_classified_df(self) -> pd.DataFrame:
        pdf_bytes = load_sample_report_bytes("04_combined_metabolic_sugar.pdf")
        text = extract_text_from_pdf(io.BytesIO(pdf_bytes))
        parsed = parse_lab_report(text)
        return classify_lab_results(parsed, report_text=text)

    def test_text_export_lab_report_contains_all_sections_and_labels(self):
        classified_df = self._sample_classified_df()
        txt = build_text_export(
            report_name="04_combined_metabolic_sugar.pdf",
            classified_df=classified_df,
            is_lab_report=True,
            explanation_text=SAMPLE_EXPLANATION_MD,
        )
        assert DISCLAIMER_TEXT in txt
        assert "NEEDS ATTENTION (CRITICAL & ABNORMAL VALUES)" in txt
        assert "[CRITICAL HIGH] Fasting Blood Glucose" in txt
        assert "FULL LAB RESULTS TABLE" in txt
        assert "Critical High" in txt
        assert "Normal" in txt
        assert "Questions to ask your doctor" in txt

    def test_pdf_export_lab_report_is_valid_pdf_in_memory(self):
        classified_df = self._sample_classified_df()
        pdf_bytes = build_pdf_export(
            report_name="04_combined_metabolic_sugar.pdf",
            classified_df=classified_df,
            is_lab_report=True,
            explanation_text=SAMPLE_EXPLANATION_MD,
        )
        assert isinstance(pdf_bytes, bytes)
        assert pdf_bytes.startswith(b"%PDF-")

        # Verify generated PDF can be read back cleanly and keeps text labels & '< 5.7'
        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            exported_text = "\n".join(page.extract_text() or "" for page in pdf.pages)

        assert "NOT medical advice" in exported_text
        assert "Fasting Blood Glucose" in exported_text
        assert "Critical High" in exported_text
        assert "< 5.7" in exported_text
        assert "Questions to ask your doctor" in exported_text

    def test_pdf_and_text_export_for_non_lab_report_without_explanation(self):
        txt = build_text_export(
            report_name="05_radiology_chest_xray.pdf",
            classified_df=pd.DataFrame(),
            is_lab_report=False,
            report_type="Radiology Report",
            explanation_text=None,
        )
        assert "Radiology Report" in txt
        assert "No AI explanation was generated" in txt

        pdf_bytes = build_pdf_export(
            report_name="05_radiology_chest_xray.pdf",
            classified_df=pd.DataFrame(),
            is_lab_report=False,
            report_type="Radiology Report",
            explanation_text=None,
        )
        assert pdf_bytes.startswith(b"%PDF-")

    def test_export_filename_sanitization(self):
        assert get_export_filename("01_cbc_report.pdf", "pdf") == "01_cbc_report_summary.pdf"
        assert get_export_filename("my report (final).pdf", "txt") == "my_report_final_summary.txt"


class TestStreamlitAppSmoke:
    def test_initial_render_shows_disclaimer_stepper_and_sample_button(self):
        at = AppTest.from_file(str(APP_PATH), default_timeout=15)
        at.run()
        assert not at.exception

        all_markdown = "\n".join(m.value for m in at.markdown)
        assert "Important Disclaimer" in all_markdown
        assert "1. Upload" in all_markdown
        assert "2. Analyze" in all_markdown
        assert "3. Results" in all_markdown

        button_labels = [b.label for b in at.button]
        assert "Try a sample report" in button_labels

    def test_try_sample_lab_report_and_expandable_explanation(self):
        at = AppTest.from_file(str(APP_PATH), default_timeout=15)
        at.run()

        # Click "Try a sample report" (loads 04_combined_metabolic_sugar.pdf by default)
        at.button(key="try_sample_btn").click().run()
        assert not at.exception

        all_markdown = "\n".join(m.value for m in at.markdown)
        assert "04_combined_metabolic_sugar.pdf" in all_markdown
        assert "Fasting Blood Glucose" in all_markdown
        assert "Critical High" in all_markdown
        assert len(at.dataframe) == 1
        assert len(at.error) >= 1  # Critical values alert banner

        # Generate mocked explanation and verify expandable panels appear
        with patch("modules.explainer.explain_lab_report", return_value=SAMPLE_EXPLANATION_MD):
            at.button(key="generate_explanation_btn").click().run()

        assert not at.exception
        expander_labels = [e.label for e in at.expander]
        assert "Summary" in expander_labels
        assert "What needs attention" in expander_labels
        assert "Glossary of terms" in expander_labels
        assert "Questions to ask your doctor" in expander_labels

    def test_try_sample_non_lab_report_shows_friendly_message(self):
        at = AppTest.from_file(str(APP_PATH), default_timeout=15)
        at.run()

        at.selectbox(key="sample_selector").select("05_radiology_chest_xray.pdf").run()
        at.button(key="try_sample_btn").click().run()
        assert not at.exception

        all_markdown = "\n".join(m.value for m in at.markdown)
        assert "No Lab Values Found in This Report" in all_markdown
        assert "Radiology Report" in all_markdown

    def test_unreadable_pdf_shows_friendly_error_message(self):
        at = AppTest.from_file(str(APP_PATH), default_timeout=15)
        at.run()

        with patch("modules.extraction.extract_text_from_pdf", side_effect=RuntimeError("corrupt PDF")):
            at.button(key="try_sample_btn").click().run()

        assert not at.exception
        all_markdown = "\n".join(m.value for m in at.markdown)
        assert "Unable to Read This File" in all_markdown
        assert "Issue" in all_markdown

    def test_empty_text_pdf_shows_friendly_scanned_message(self):
        at = AppTest.from_file(str(APP_PATH), default_timeout=15)
        at.run()

        with patch("modules.extraction.extract_text_from_pdf", return_value=""):
            at.button(key="try_sample_btn").click().run()

        assert not at.exception
        all_markdown = "\n".join(m.value for m in at.markdown)
        assert "No Readable Text Found in This PDF" in all_markdown
