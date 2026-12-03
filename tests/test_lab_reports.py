"""
Stage 3 Tests: Lab Report Parsing and Rule-Based Classification.

Runs against every blood report PDF in samples/ and compares the parsed
rows and classifications directly with the ground truth in samples/ANSWERS.md.
Also tests non-lab reports, range formats, fallback logic, and ignoring
headers/footers/guideline text.

Run from the project root:
    python -m unittest discover -s tests -v
"""

import io
import json
import re
import unittest
from pathlib import Path

from modules.classifier import (
    DEFAULT_REFERENCE_RANGES_PATH,
    classify_lab_results,
    classify_result,
    load_reference_ranges,
    parse_reference_range,
)
from modules.extraction import extract_text_from_pdf, parse_lab_report

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLES_DIR = PROJECT_ROOT / "samples"
ANSWERS_MD_PATH = SAMPLES_DIR / "ANSWERS.md"


def parse_answers_markdown(answers_path: Path) -> dict[str, list[dict]]:
    """
    Read samples/ANSWERS.md and extract the expected test rows for each blood
    report PDF listed in the ground-truth tables.

    Returns:
        Dictionary mapping PDF filename (e.g., "01_cbc_report.pdf") to a list
        of expected row dicts with keys:
        "test_name", "value", "unit", "reference_range", "classification".
    """
    content = answers_path.read_text(encoding="utf-8")
    expected_by_pdf: dict[str, list[dict]] = {}

    current_pdf = None
    headers = None

    for raw_line in content.splitlines():
        line = raw_line.strip()

        # Detect section headings like: ## 1. `01_cbc_report.pdf` — Complete Blood Count (CBC)
        heading_match = re.match(r"^##\s+\d+\.\s+`([^`]+\.pdf)`", line)
        if heading_match:
            current_pdf = heading_match.group(1)
            expected_by_pdf[current_pdf] = []
            headers = None
            continue

        # Stop reading blood-report tables once we hit another ## heading (e.g., Summary Totals)
        if line.startswith("## ") and not heading_match:
            current_pdf = None
            headers = None
            continue

        if current_pdf is None:
            continue

        # Parse markdown table rows
        if line.startswith("|") and line.endswith("|"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]

            # Skip separator row like | --- | ---: | ... |
            if all(re.match(r"^:?-{2,}:?$", cell) for cell in cells):
                continue

            if headers is None:
                headers = [h.lower() for h in cells]
                continue

            row_map = dict(zip(headers, cells))
            expected_by_pdf[current_pdf].append(
                {
                    "test_name": row_map["test name"],
                    "value": float(row_map["expected value"]),
                    "unit": row_map["unit"],
                    "reference_range": row_map["reference range"],
                    "classification": row_map["expected classification"],
                }
            )

    return expected_by_pdf


def normalize_range_for_comparison(range_text: str, unit: str) -> str:
    """
    Normalize a reference range string so printed ranges that repeat the unit
    (e.g., '< 200 mg/dL') compare cleanly against ANSWERS.md ('< 200').
    """
    cleaned = re.sub(r"\s+", " ", range_text).strip()
    if unit and cleaned.lower().endswith(" " + unit.lower()):
        cleaned = cleaned[: -(len(unit) + 1)].strip()
    return cleaned


class TestSampleBloodReportsAgainstAnswers(unittest.TestCase):
    """Compare parser + classifier output against samples/ANSWERS.md for every blood report."""

    @classmethod
    def setUpClass(cls):
        cls.expected_by_pdf = parse_answers_markdown(ANSWERS_MD_PATH)

    def test_answers_md_contains_all_four_blood_reports(self):
        self.assertEqual(
            sorted(self.expected_by_pdf.keys()),
            [
                "01_cbc_report.pdf",
                "02_lipid_profile.pdf",
                "03_thyroid_panel.pdf",
                "04_combined_metabolic_sugar.pdf",
            ],
        )

    def test_every_blood_report_matches_answers_md(self):
        total_tests = 0
        status_counts = {"Normal": 0, "Low": 0, "High": 0, "Critical High": 0}

        for pdf_name, expected_rows in self.expected_by_pdf.items():
            pdf_path = SAMPLES_DIR / pdf_name
            with self.subTest(pdf=pdf_name):
                self.assertTrue(pdf_path.exists(), f"Missing sample PDF: {pdf_path}")

                # Process in memory using BytesIO (matching app.py)
                pdf_bytes = io.BytesIO(pdf_path.read_bytes())
                extracted_text = extract_text_from_pdf(pdf_bytes)

                parsed_df = parse_lab_report(extracted_text)
                self.assertEqual(
                    list(parsed_df.columns),
                    ["test_name", "value", "unit", "reference_range"],
                )

                classified_df = classify_lab_results(parsed_df, report_text=extracted_text)

                self.assertEqual(
                    len(classified_df),
                    len(expected_rows),
                    f"Row count mismatch in {pdf_name}",
                )

                for idx, expected in enumerate(expected_rows):
                    actual = classified_df.iloc[idx]
                    self.assertEqual(actual["test_name"], expected["test_name"])
                    self.assertAlmostEqual(float(actual["value"]), expected["value"], places=4)
                    self.assertEqual(actual["unit"], expected["unit"])
                    self.assertEqual(
                        normalize_range_for_comparison(actual["reference_range"], actual["unit"]),
                        expected["reference_range"],
                    )
                    self.assertEqual(actual["status"], expected["classification"])

                    total_tests += 1
                    status_counts[actual["status"]] = status_counts.get(actual["status"], 0) + 1

        # Verify summary totals from samples/ANSWERS.md
        self.assertEqual(total_tests, 24)
        self.assertEqual(status_counts["Normal"], 8)
        self.assertEqual(status_counts["Low"], 7)
        self.assertEqual(status_counts["High"], 7)
        self.assertEqual(status_counts["Critical High"], 2)

    def test_non_lab_reports_produce_empty_table(self):
        for non_lab_pdf in ["05_radiology_chest_xray.pdf", "06_discharge_summary.pdf"]:
            pdf_path = SAMPLES_DIR / non_lab_pdf
            with self.subTest(pdf=non_lab_pdf):
                pdf_bytes = io.BytesIO(pdf_path.read_bytes())
                extracted_text = extract_text_from_pdf(pdf_bytes)
                parsed_df = parse_lab_report(extracted_text)
                self.assertTrue(
                    parsed_df.empty,
                    f"Expected 0 lab rows for non-lab report {non_lab_pdf}, got:\n{parsed_df}",
                )


class TestRangeParsingAndClassificationLogic(unittest.TestCase):
    """Unit tests for range parsing, priority rules, fallback JSON, and noise filtering."""

    def test_parse_reference_range_formats(self):
        self.assertEqual(
            parse_reference_range("< 200 mg/dL"),
            {"low": None, "high": 200.0, "low_inclusive": True, "high_inclusive": False},
        )
        self.assertEqual(
            parse_reference_range("> 50 mg/dL"),
            {"low": 50.0, "high": None, "low_inclusive": False, "high_inclusive": True},
        )
        self.assertEqual(
            parse_reference_range("13.0 - 17.0"),
            {"low": 13.0, "high": 17.0, "low_inclusive": True, "high_inclusive": True},
        )
        self.assertEqual(
            parse_reference_range("70 to 99"),
            {"low": 70.0, "high": 99.0, "low_inclusive": True, "high_inclusive": True},
        )
        self.assertEqual(
            parse_reference_range("<= 150 mg/dL"),
            {"low": None, "high": 150.0, "low_inclusive": True, "high_inclusive": True},
        )
        self.assertEqual(
            parse_reference_range(">= 60 mg/dL"),
            {"low": 60.0, "high": None, "low_inclusive": True, "high_inclusive": True},
        )

    def test_strict_inequality_boundaries(self):
        # "< 200 mg/dL": 199 is Normal, 200 is High
        self.assertEqual(classify_result("Total Cholesterol", 199, "< 200 mg/dL"), "Normal")
        self.assertEqual(classify_result("Total Cholesterol", 200, "< 200 mg/dL"), "High")

        # "> 50 mg/dL": 51 is Normal, 50 is Low
        self.assertEqual(classify_result("HDL Cholesterol", 51, "> 50 mg/dL"), "Normal")
        self.assertEqual(classify_result("HDL Cholesterol", 50, "> 50 mg/dL"), "Low")

        # "13.0 - 17.0": inclusive endpoints
        self.assertEqual(classify_result("Hemoglobin", 13.0, "13.0 - 17.0"), "Normal")
        self.assertEqual(classify_result("Hemoglobin", 17.0, "13.0 - 17.0"), "Normal")
        self.assertEqual(classify_result("Hemoglobin", 12.9, "13.0 - 17.0"), "Low")
        self.assertEqual(classify_result("Hemoglobin", 17.1, "13.0 - 17.0"), "High")

    def test_report_range_takes_priority_over_fallback_json(self):
        # Synthetic test-only fallback dictionary (not written to data/reference_ranges.json)
        dummy_fallback = {
            "hemoglobin": {"low": 12.0, "high": 16.0, "critical_low": 7.0, "critical_high": 20.0}
        }
        # Report says 13.0 - 17.0, value is 12.5 -> Low by report range (would be Normal by fallback)
        self.assertEqual(
            classify_result("Hemoglobin (Hb)", 12.5, "13.0 - 17.0", fallback_ranges=dummy_fallback),
            "Low",
        )
        # Value 16.5 -> Normal by report range (would be High by fallback)
        self.assertEqual(
            classify_result("Hemoglobin (Hb)", 16.5, "13.0 - 17.0", fallback_ranges=dummy_fallback),
            "Normal",
        )

    def test_fallback_json_used_when_report_range_missing(self):
        dummy_fallback = {
            "sample test": {"low": 10.0, "high": 20.0, "critical_low": 5.0, "critical_high": 50.0}
        }
        self.assertEqual(
            classify_result("Sample Test", 15.0, "", fallback_ranges=dummy_fallback),
            "Normal",
        )
        self.assertEqual(
            classify_result("Sample Test", 8.0, "", fallback_ranges=dummy_fallback),
            "Low",
        )
        self.assertEqual(
            classify_result("Sample Test", 25.0, "", fallback_ranges=dummy_fallback),
            "High",
        )
        self.assertEqual(
            classify_result("Sample Test", 4.0, "", fallback_ranges=dummy_fallback),
            "Critical Low",
        )
        self.assertEqual(
            classify_result("Sample Test", 60.0, "", fallback_ranges=dummy_fallback),
            "Critical High",
        )

    def test_unknown_when_no_range_anywhere(self):
        self.assertEqual(classify_result("Unlisted Test", 42.0, "", fallback_ranges={}), "Unknown")

    def test_parser_ignores_headers_footers_and_guidelines(self):
        sample_text = """
--- Page 1 ---
EXAMPLE LAB CENTER
Patient Name: Test User | Age: 40 Years
Test Name Result Units Reference Range
Hemoglobin 14.2 g/dL 13.0 - 17.0
Total Cholesterol 190 mg/dL < 200 mg/dL
HDL Cholesterol 55 mg/dL > 50 mg/dL
Reference Guidelines:
- Total Cholesterol: Desirable < 200 mg/dL; Borderline 200-239 mg/dL.
- HDL Cholesterol: Desirable > 50 mg/dL.
Lab Notes: Please consult your physician.
Page 1
"""
        df = parse_lab_report(sample_text)
        self.assertEqual(len(df), 3)
        self.assertEqual(list(df["test_name"]), ["Hemoglobin", "Total Cholesterol", "HDL Cholesterol"])
        self.assertEqual(list(df["reference_range"]), ["13.0 - 17.0", "< 200 mg/dL", "> 50 mg/dL"])

    def test_reference_ranges_json_is_valid_and_has_no_invented_entries(self):
        raw = json.loads(DEFAULT_REFERENCE_RANGES_PATH.read_text(encoding="utf-8"))
        self.assertIn("tests", raw)
        self.assertEqual(raw["tests"], {})
        self.assertEqual(load_reference_ranges(DEFAULT_REFERENCE_RANGES_PATH), {})


if __name__ == "__main__":
    unittest.main()
