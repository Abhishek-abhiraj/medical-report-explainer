"""
Stage 4 Tests: Gemini LLM Explanation Layer (offline unit tests with mocked SDK client).

Tests system prompt safety rules, API key validation, lab-table-only input
(no raw text sent for lab reports), text-report input (radiology and discharge
summaries), and graceful error handling.

Run from the project root:
    python -m unittest discover -s tests -v
"""

import io
import os
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pandas as pd
from google.genai import errors

from modules.classifier import classify_lab_results
from modules.explainer import (
    DEFAULT_MODEL,
    REQUIRED_SECTIONS,
    SYSTEM_PROMPT,
    ExplainerAPIError,
    MissingAPIKeyError,
    build_lab_report_prompt,
    detect_text_report_type,
    explain_lab_report,
    explain_text_report,
    format_lab_table_for_llm,
    get_api_key,
)
from modules.extraction import extract_text_from_pdf, parse_lab_report

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLES_DIR = PROJECT_ROOT / "samples"


def _make_mock_client(response_text: str = "## Summary\nTest explanation."):
    """Create a mock google-genai Client whose generate_content returns response_text."""
    mock_client = MagicMock()
    mock_client.models.generate_content.return_value = SimpleNamespace(text=response_text)
    return mock_client


class TestSystemPromptAndConfig(unittest.TestCase):
    """Verify the system prompt enforces all safety rules and required sections."""

    def test_system_prompt_contains_all_required_safety_rules(self):
        prompt_lower = SYSTEM_PROMPT.lower()
        self.assertIn("only what is written", prompt_lower)
        self.assertIn("never diagnose", prompt_lower)
        self.assertIn("never suggest treatments", prompt_lower)
        self.assertIn("medicines", prompt_lower)
        self.assertIn("not mentioned in the report", prompt_lower)
        self.assertIn("simple", prompt_lower)

    def test_system_prompt_contains_all_four_required_sections(self):
        for section in REQUIRED_SECTIONS:
            self.assertIn(f"## {section}", SYSTEM_PROMPT)


class TestApiKeyLoading(unittest.TestCase):
    """Verify graceful handling of missing or placeholder GEMINI_API_KEY."""

    def test_missing_api_key_raises_error(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": ""}, clear=False):
            with self.assertRaises(MissingAPIKeyError):
                get_api_key(load_env=False)

    def test_placeholder_api_key_raises_error(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "your_gemini_api_key_here"}, clear=False):
            with self.assertRaises(MissingAPIKeyError):
                get_api_key(load_env=False)

    def test_valid_api_key_is_returned(self):
        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key-123"}, clear=False):
            self.assertEqual(get_api_key(load_env=False), "test-key-123")


class TestLabReportExplanation(unittest.TestCase):
    """Verify lab reports send ONLY the parsed results table, never raw text."""

    def test_lab_report_sends_only_parsed_table_not_raw_text(self):
        pdf_path = SAMPLES_DIR / "01_cbc_report.pdf"
        raw_text = extract_text_from_pdf(io.BytesIO(pdf_path.read_bytes()))
        parsed_df = parse_lab_report(raw_text)
        classified_df = classify_lab_results(parsed_df, report_text=raw_text)

        mock_client = _make_mock_client("## Summary\nCBC summary.")
        result = explain_lab_report(classified_df, client=mock_client)

        self.assertEqual(result, "## Summary\nCBC summary.")
        mock_client.models.generate_content.assert_called_once()

        call_kwargs = mock_client.models.generate_content.call_args.kwargs
        self.assertEqual(call_kwargs["model"], DEFAULT_MODEL)
        self.assertEqual(call_kwargs["config"].system_instruction, SYSTEM_PROMPT)

        sent_prompt = call_kwargs["contents"]
        # Parsed table contents MUST be present
        self.assertIn("Hemoglobin (Hb)", sent_prompt)
        self.assertIn("11.2", sent_prompt)
        self.assertIn("Low", sent_prompt)
        self.assertIn("Platelet Count", sent_prompt)

        # Raw PDF metadata (patient name, synthetic ID, hospital header) MUST NOT be sent
        self.assertNotIn("Aarav Sharma", sent_prompt)
        self.assertNotIn("SYN-1001", sent_prompt)
        self.assertNotIn("--- Page 1 ---", sent_prompt)

    def test_empty_lab_dataframe_raises_value_error(self):
        empty_df = pd.DataFrame(columns=["test_name", "value", "unit", "reference_range", "status"])
        with self.assertRaises(ValueError):
            format_lab_table_for_llm(empty_df)

    def test_build_lab_report_prompt_formats_clean_numbers(self):
        df = pd.DataFrame(
            [
                {
                    "test_name": "Platelet Count",
                    "value": 245.0,
                    "unit": "10^3/uL",
                    "reference_range": "150 - 400",
                    "status": "Normal",
                }
            ]
        )
        prompt = build_lab_report_prompt(df)
        self.assertIn("| Platelet Count | 245 | 10^3/uL | 150 - 400 | Normal |", prompt)


class TestTextReportExplanation(unittest.TestCase):
    """Verify radiology reports and discharge summaries send the report text."""

    def test_radiology_report_detected_and_text_sent(self):
        pdf_path = SAMPLES_DIR / "05_radiology_chest_xray.pdf"
        raw_text = extract_text_from_pdf(io.BytesIO(pdf_path.read_bytes()))

        self.assertEqual(detect_text_report_type(raw_text), "Radiology Report")

        mock_client = _make_mock_client("## Summary\nChest X-ray summary.")
        result = explain_text_report(raw_text, client=mock_client)

        self.assertEqual(result, "## Summary\nChest X-ray summary.")
        call_kwargs = mock_client.models.generate_content.call_args.kwargs
        self.assertIn("Radiology Report", call_kwargs["contents"])
        self.assertIn("IMPRESSION", call_kwargs["contents"].upper())

    def test_discharge_summary_detected_and_text_sent(self):
        pdf_path = SAMPLES_DIR / "06_discharge_summary.pdf"
        raw_text = extract_text_from_pdf(io.BytesIO(pdf_path.read_bytes()))

        self.assertEqual(detect_text_report_type(raw_text), "Discharge Summary")

        mock_client = _make_mock_client("## Summary\nDischarge summary.")
        result = explain_text_report(raw_text, client=mock_client)

        self.assertEqual(result, "## Summary\nDischarge summary.")
        call_kwargs = mock_client.models.generate_content.call_args.kwargs
        self.assertIn("Discharge Summary", call_kwargs["contents"])
        self.assertIn("DISCHARGE", call_kwargs["contents"].upper())

    def test_empty_text_report_raises_value_error(self):
        with self.assertRaises(ValueError):
            explain_text_report("   ", client=_make_mock_client())


class TestErrorHandling(unittest.TestCase):
    """Verify API errors, network failures, and empty responses become friendly ExplainerAPIError."""

    def test_api_error_403_returns_friendly_message(self):
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = errors.APIError(
            403, {"error": {"message": "API key not valid"}}
        )
        with self.assertRaises(ExplainerAPIError) as ctx:
            explain_text_report("Sample findings: normal.", client=mock_client)
        self.assertIn("rejected the API key", str(ctx.exception))

    def test_api_error_429_returns_rate_limit_message(self):
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = errors.APIError(
            429, {"error": {"message": "Quota exceeded"}}
        )
        with self.assertRaises(ExplainerAPIError) as ctx:
            explain_text_report("Sample findings: normal.", client=mock_client)
        self.assertIn("rate limit", str(ctx.exception).lower())

    def test_network_error_raises_explainer_api_error(self):
        mock_client = MagicMock()
        mock_client.models.generate_content.side_effect = ConnectionError("No internet")
        with self.assertRaises(ExplainerAPIError) as ctx:
            explain_text_report("Sample findings: normal.", client=mock_client)
        self.assertIn("Could not connect to the Gemini API", str(ctx.exception))

    def test_empty_response_raises_explainer_api_error(self):
        mock_client = _make_mock_client("")
        with self.assertRaises(ExplainerAPIError):
            explain_text_report("Sample findings: normal.", client=mock_client)


if __name__ == "__main__":
    unittest.main()
