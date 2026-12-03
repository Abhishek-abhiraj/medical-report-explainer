"""
Lab result classifier (Stage 3).

Rule-based Python code (no AI / no LLM) that classifies each extracted lab
value as Low, Normal, High, Critical Low, Critical High, or Unknown.

Priority order:
1. Reference range (and any critical threshold) printed on the report itself.
2. Fallback ranges in data/reference_ranges.json (only when the report does
   not print a range or critical threshold).
"""

import json
import re
from pathlib import Path

import pandas as pd

from modules.extraction import LAB_TABLE_COLUMNS, extract_report_critical_info

# Default path to the fallback reference ranges JSON file
DEFAULT_REFERENCE_RANGES_PATH = (
    Path(__file__).resolve().parent.parent / "data" / "reference_ranges.json"
)

NUMBER_RE = r"\d+(?:\.\d+)?"

# Interval range: "13.0 - 17.0", "13.5 – 17.5", "70 to 99", optionally followed by a unit
INTERVAL_RANGE_REGEX = re.compile(
    rf"^(?P<low>{NUMBER_RE})\s*(?:[-–—]|\bto\b)\s*(?P<high>{NUMBER_RE})(?:\s+.*)?$",
    re.IGNORECASE,
)

# Inequality range: "< 200 mg/dL", "<= 150", "> 50 mg/dL", ">= 60"
INEQUALITY_RANGE_REGEX = re.compile(
    rf"^(?P<op><=|>=|≤|≥|<|>)\s*(?P<bound>{NUMBER_RE})(?:\s+.*)?$",
    re.IGNORECASE,
)


def _normalize_test_name(name: str) -> str:
    """Lowercase and collapse extra spaces for consistent test-name lookup."""
    return re.sub(r"\s+", " ", (name or "")).strip().lower()


def _candidate_lookup_keys(test_name: str) -> list[str]:
    """
    Build lookup keys for a test name so "Hemoglobin (Hb)" can match
    "hemoglobin (hb)", "hemoglobin", or "hb".
    """
    full_key = _normalize_test_name(test_name)
    if not full_key:
        return []

    keys = [full_key]

    # Base name without parenthetical abbreviation, e.g., "hemoglobin"
    without_parens = re.sub(r"\s*\([^)]*\)", "", full_key).strip()
    if without_parens and without_parens not in keys:
        keys.append(without_parens)

    # Abbreviation inside parentheses, e.g., "hb"
    for inside in re.findall(r"\(([^)]+)\)", full_key):
        clean_inside = inside.strip()
        if clean_inside and clean_inside not in keys:
            keys.append(clean_inside)

    return keys


def load_reference_ranges(
    json_path: str | Path | None = DEFAULT_REFERENCE_RANGES_PATH,
) -> dict[str, dict]:
    """
    Load fallback reference ranges from data/reference_ranges.json.

    Ignores comment/metadata keys starting with "_". Returns an empty dict if
    the file has no test entries yet.

    Args:
        json_path: Path to the JSON file.

    Returns:
        Dictionary mapping normalized test names (and aliases) to range dicts.
    """
    if json_path is None:
        return {}

    path = Path(json_path)
    if not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as file:
        raw_data = json.load(file)

    if not isinstance(raw_data, dict):
        return {}

    # Support either {"tests": {...}} or top-level test entries
    raw_tests = raw_data.get("tests", raw_data)
    if not isinstance(raw_tests, dict):
        return {}

    lookup: dict[str, dict] = {}
    for test_name, entry in raw_tests.items():
        if str(test_name).startswith("_") or not isinstance(entry, dict):
            continue

        for key in _candidate_lookup_keys(test_name):
            lookup.setdefault(key, entry)

        for alias in entry.get("aliases", []):
            alias_key = _normalize_test_name(alias)
            if alias_key:
                lookup.setdefault(alias_key, entry)

    return lookup


def parse_reference_range(range_text: str) -> dict:
    """
    Parse a reference range string into numeric lower and upper bounds.

    Supported formats:
    - Two-sided intervals: "13.0 - 17.0", "13.5 - 17.5 g/dL", "70 to 99"
    - Upper-bound inequalities: "< 200 mg/dL", "<= 150", "< 5.7"
    - Lower-bound inequalities: "> 50 mg/dL", ">= 60"

    Args:
        range_text: The reference range text printed on a lab report.

    Returns:
        A dict with keys:
        - "low": float or None
        - "high": float or None
        - "low_inclusive": bool
        - "high_inclusive": bool
    """
    empty = {
        "low": None,
        "high": None,
        "low_inclusive": True,
        "high_inclusive": True,
    }
    if not range_text or not isinstance(range_text, str):
        return empty

    cleaned = re.sub(r"\s+", " ", range_text).strip()
    if not cleaned:
        return empty

    # 1. Two-sided interval (e.g., "13.0 - 17.0" or "70 to 99")
    interval_match = INTERVAL_RANGE_REGEX.match(cleaned)
    if interval_match:
        low_val = float(interval_match.group("low"))
        high_val = float(interval_match.group("high"))
        if low_val <= high_val:
            return {
                "low": low_val,
                "high": high_val,
                "low_inclusive": True,
                "high_inclusive": True,
            }

    # 2. One-sided inequality (e.g., "< 200 mg/dL", "> 50 mg/dL")
    ineq_match = INEQUALITY_RANGE_REGEX.match(cleaned)
    if ineq_match:
        op = ineq_match.group("op")
        bound = float(ineq_match.group("bound"))

        if op == "<":
            return {"low": None, "high": bound, "low_inclusive": True, "high_inclusive": False}
        if op in ("<=", "≤"):
            return {"low": None, "high": bound, "low_inclusive": True, "high_inclusive": True}
        if op == ">":
            return {"low": bound, "high": None, "low_inclusive": False, "high_inclusive": True}
        if op in (">=", "≥"):
            return {"low": bound, "high": None, "low_inclusive": True, "high_inclusive": True}

    return empty


def find_fallback_range(test_name: str, fallback_ranges: dict[str, dict] | None) -> dict | None:
    """
    Find a matching entry for test_name inside the loaded fallback ranges dict.

    Returns None if no entry exists.
    """
    if not fallback_ranges:
        return None

    # Allow callers to pass either already-normalized dicts or raw dicts
    normalized_map = {
        _normalize_test_name(k): v
        for k, v in fallback_ranges.items()
        if not str(k).startswith("_") and isinstance(v, dict)
    }

    for key in _candidate_lookup_keys(test_name):
        if key in normalized_map:
            return normalized_map[key]

    return None


def classify_result(
    test_name: str,
    value: float,
    reference_range: str = "",
    fallback_ranges: dict[str, dict] | None = None,
    report_critical: dict | None = None,
) -> str:
    """
    Classify a single lab result as Low, Normal, High, Critical Low,
    Critical High, or Unknown.

    Uses the reference range printed on the report FIRST. Only falls back to
    data/reference_ranges.json when the report range (or critical threshold)
    is not provided.

    Args:
        test_name: Name of the lab test (e.g., "Hemoglobin (Hb)").
        value: Numeric test result.
        reference_range: Reference range text printed on the report.
        fallback_ranges: Dictionary loaded from data/reference_ranges.json.
        report_critical: Optional critical threshold/flag info printed on the
            report itself for this test.

    Returns:
        One of: "Critical Low", "Critical High", "Low", "Normal", "High", "Unknown".
    """
    if value is None or pd.isna(value):
        return "Unknown"

    numeric_value = float(value)

    # Step 1: Parse the reference range printed on the report FIRST
    bounds = parse_reference_range(reference_range)
    low = bounds["low"]
    high = bounds["high"]
    low_inclusive = bounds["low_inclusive"]
    high_inclusive = bounds["high_inclusive"]

    # Step 2: Look up fallback entry from reference_ranges.json (only used if needed)
    fallback_entry = find_fallback_range(test_name, fallback_ranges)

    if low is None and high is None and fallback_entry is not None:
        if fallback_entry.get("range"):
            fb_bounds = parse_reference_range(str(fallback_entry["range"]))
            low = fb_bounds["low"]
            high = fb_bounds["high"]
            low_inclusive = fb_bounds["low_inclusive"]
            high_inclusive = fb_bounds["high_inclusive"]
        else:
            if fallback_entry.get("low") is not None:
                low = float(fallback_entry["low"])
                low_inclusive = bool(fallback_entry.get("low_inclusive", True))
            if fallback_entry.get("high") is not None:
                high = float(fallback_entry["high"])
                high_inclusive = bool(fallback_entry.get("high_inclusive", True))

    # Step 3: Determine critical thresholds (report-printed first, JSON fallback second)
    critical_low = None
    critical_high = None
    printed_critical = None

    if report_critical:
        if report_critical.get("critical_low") is not None:
            critical_low = float(report_critical["critical_low"])
        if report_critical.get("critical_high") is not None:
            critical_high = float(report_critical["critical_high"])
        printed_critical = report_critical.get("printed_critical")

    if fallback_entry is not None:
        if critical_low is None and fallback_entry.get("critical_low") is not None:
            critical_low = float(fallback_entry["critical_low"])
        if critical_high is None and fallback_entry.get("critical_high") is not None:
            critical_high = float(fallback_entry["critical_high"])

    # Step 4: Check critical limits first
    if critical_high is not None and numeric_value > critical_high:
        return "Critical High"
    if critical_low is not None and numeric_value < critical_low:
        return "Critical Low"

    # If the report explicitly printed a Critical High / Critical Low label on the row
    if printed_critical == "Critical High" and (high is None or numeric_value > high):
        return "Critical High"
    if printed_critical == "Critical Low" and (low is None or numeric_value < low):
        return "Critical Low"

    # Step 5: Check normal reference bounds
    if low is None and high is None:
        return "Unknown"

    is_low = (
        low is not None
        and (numeric_value < low if low_inclusive else numeric_value <= low)
    )
    if is_low:
        return "Low"

    is_high = (
        high is not None
        and (numeric_value > high if high_inclusive else numeric_value >= high)
    )
    if is_high:
        return "High"

    return "Normal"


def classify_lab_results(
    lab_df: pd.DataFrame,
    report_text: str | None = None,
    reference_ranges_path: str | Path | None = DEFAULT_REFERENCE_RANGES_PATH,
    fallback_ranges: dict[str, dict] | None = None,
) -> pd.DataFrame:
    """
    Classify every row of a parsed lab results DataFrame.

    Args:
        lab_df: DataFrame returned by parse_lab_report() with columns
            ["test_name", "value", "unit", "reference_range"].
        report_text: Optional raw report text, used only to read critical
            thresholds or critical labels printed on the report itself.
        reference_ranges_path: Path to data/reference_ranges.json.
        fallback_ranges: Optional dictionary of fallback ranges (overrides
            loading from reference_ranges_path; helpful for testing).

    Returns:
        A copy of lab_df with an added "status" column.
    """
    output_columns = LAB_TABLE_COLUMNS + ["status"]
    if lab_df is None or lab_df.empty:
        return pd.DataFrame(columns=output_columns)

    loaded_fallbacks = (
        fallback_ranges
        if fallback_ranges is not None
        else load_reference_ranges(reference_ranges_path)
    )
    report_critical_map = (
        extract_report_critical_info(report_text) if report_text else {}
    )

    result_df = lab_df.copy()
    statuses = []

    for _, row in result_df.iterrows():
        test_name = str(row["test_name"])
        value = row["value"]
        ref_range = str(row["reference_range"]) if pd.notna(row["reference_range"]) else ""

        # Match any report-printed critical info for this test
        row_critical = None
        for key in _candidate_lookup_keys(test_name):
            if key in report_critical_map:
                row_critical = report_critical_map[key]
                break

        status = classify_result(
            test_name=test_name,
            value=value,
            reference_range=ref_range,
            fallback_ranges=loaded_fallbacks,
            report_critical=row_critical,
        )
        statuses.append(status)

    result_df["status"] = statuses
    return result_df
