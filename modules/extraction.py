"""
PDF text extraction (Stage 1) and lab report table parsing (Stage 3).

Uses pdfplumber to extract text from PDF files in memory, then uses
rule-based Python (regular expressions, no AI) to parse lab test rows
into a pandas DataFrame.
"""

import re
import pandas as pd
import pdfplumber

# Columns returned by parse_lab_report()
LAB_TABLE_COLUMNS = ["test_name", "value", "unit", "reference_range"]

# ---------------------------------------------------------------------------
# Regular expression building blocks for lab numbers, units, ranges, and flags
# ---------------------------------------------------------------------------

# Decimal or whole number (e.g., "11.2", "4.10", "245")
NUMBER_RE = r"\d+(?:\.\d+)?"

# Common laboratory units:
# - "%" (e.g., Hematocrit, HbA1c)
# - Scientific notation counts (e.g., "10^3/uL", "x10^6/uL")
# - "million/uL"
# - Slash units (e.g., "g/dL", "mg/dL", "uIU/mL", "U/L", "mEq/L")
# - Short standard unit words (e.g., "fL", "sec", "IU"), excluding "to"
STRICT_UNIT_RE = (
    r"(?:%"
    r"|(?:x\s*)?10\^\d+/[A-Za-zµμ]+"
    r"|million/[A-Za-zµμ]+"
    r"|[A-Za-zµμ]+(?:/[A-Za-z0-9µμ^]+)+"
    r"|fL|sec|IU|mIU|uIU|pg|ng|mg|mcg|mEq|mmol|umol|µmol)"
)

# Slightly broader unit pattern for result rows where a range also appears on the line
UNIT_RE = rf"(?:{STRICT_UNIT_RE}|(?!to\b)[A-Za-zµμ]{{1,6}})"

# Trailing flags/interpretations printed on some lab reports (e.g., "L", "H", "Critical High")
FLAG_RE = (
    r"(?:Critical\s+High|Critical\s+Low|Panic\s+High|Panic\s+Low|Critical"
    r"|Borderline\s+High|Borderline\s+Low|Borderline|Abnormal|Normal|High|Low"
    r"|HH|LL|H|L|C|N)"
)

# Core reference range formats:
# 1. Interval with hyphen/dash or "to" (e.g., "13.0 - 17.0", "70 to 99")
# 2. Inequality (e.g., "< 200", "> 50", "<= 150", ">= 60")
RANGE_CORE_RE = (
    rf"(?:{NUMBER_RE}\s*(?:[-–—]|\bto\b)\s*{NUMBER_RE}"
    rf"|(?:<=|>=|≤|≥|<|>)\s*{NUMBER_RE})"
)

# Reference range optionally followed by its printed unit (e.g., "< 200 mg/dL", "> 50 mg/dL")
# Uses STRICT_UNIT_RE so a trailing flag like "High" or "L" is never swallowed into the range.
RANGE_WITH_UNIT_RE = rf"(?:{RANGE_CORE_RE})(?:\s+{STRICT_UNIT_RE})?"

# Compiled row patterns
STANDARD_ROW_REGEX = re.compile(
    rf"^(?P<test_name>.+?)\s+"
    rf"(?P<value>{NUMBER_RE})\s+"
    rf"(?P<unit>{UNIT_RE})\s+"
    rf"(?P<reference_range>{RANGE_WITH_UNIT_RE})"
    rf"(?:\s+(?P<flag>{FLAG_RE}))?$",
    re.IGNORECASE,
)

SWAPPED_ROW_REGEX = re.compile(
    rf"^(?P<test_name>.+?)\s+"
    rf"(?P<reference_range>{RANGE_WITH_UNIT_RE})\s+"
    rf"(?P<unit>{UNIT_RE})\s+"
    rf"(?P<value>{NUMBER_RE})"
    rf"(?:\s+(?P<flag>{FLAG_RE}))?$",
    re.IGNORECASE,
)

SWAPPED_CONTINUATION_REGEX = re.compile(
    rf"^(?P<reference_range>{RANGE_WITH_UNIT_RE})\s+"
    rf"(?P<unit>{UNIT_RE})\s+"
    rf"(?P<value>{NUMBER_RE})"
    rf"(?:\s+(?P<flag>{FLAG_RE}))?$",
    re.IGNORECASE,
)

STANDARD_CONTINUATION_REGEX = re.compile(
    rf"^(?P<value>{NUMBER_RE})\s+"
    rf"(?P<unit>{UNIT_RE})\s+"
    rf"(?P<reference_range>{RANGE_WITH_UNIT_RE})"
    rf"(?:\s+(?P<flag>{FLAG_RE}))?$",
    re.IGNORECASE,
)

# Fallback for a row inside a recognized results table when the report omits a reference range
RANGELESS_ROW_REGEX = re.compile(
    rf"^(?P<test_name>.+?)\s+"
    rf"(?P<value>{NUMBER_RE})\s+"
    rf"(?P<unit>{STRICT_UNIT_RE})"
    rf"(?:\s+(?P<flag>{FLAG_RE}))?$",
    re.IGNORECASE,
)

# Phrases that mark the start of notes, guidelines, alerts, or footers below the table
NOTE_OR_FOOTER_STARTS = (
    "lab notes",
    "reference guidelines",
    "clinical assay note",
    "note:",
    "notes:",
    "comment:",
    "comments:",
    "disclaimer",
    "critical value alert",
    "reference ranges sourced",
    "reviewed by",
    "verified by",
    "authorized signatory",
    "report verified by",
    "electronically verified",
    "interpreted &",
    "attending physician signature",
    "synthetic sample -",
)

# Section heading keywords (all-caps group headers inside multi-section panels)
SECTION_HEADING_KEYWORDS = (
    "PANEL",
    "PROFILE",
    "ELECTROLYTES",
    "HEMATOLOGY",
    "BIOCHEMISTRY",
    "CHEMISTRY",
    "ENDOCRINOLOGY",
    "METABOLIC",
    "SEROLOGY",
    "URINALYSIS",
    "LIPID",
    "THYROID",
    "FUNCTION",
    "BLOOD COUNT",
)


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


def _detect_table_header(line: str) -> str | None:
    """
    Check if a line is a lab table column header and detect column order.

    Returns:
        "range_first" if the reference range column comes before the value column
            (e.g., "Investigation Biological Ref. Interval Unit Patient Value").
        "value_first" if the value/result column comes first
            (e.g., "Test Name Result Units Reference Range Flag").
        None if the line is not a table header.
    """
    lower = line.lower()

    # Header must mention a test label, a value/result label, and a range/interval label
    test_match = re.search(r"\b(test|parameter|investigation|analyte|component)\b", lower)
    value_match = re.search(r"\b(result|value)\b", lower)
    range_match = re.search(r"\b(range|interval|ref\.?)\b", lower)

    if not (test_match and value_match and range_match):
        return None

    # Ignore prose sentences that happen to contain those words
    if ":" in line or ";" in line or len(line) > 100:
        return None

    if range_match.start() < value_match.start():
        return "range_first"
    return "value_first"


def _is_note_or_footer_start(line: str) -> bool:
    """Return True if the line begins a notes, guidelines, alert, or footer section."""
    lower = line.lower()
    return lower.startswith(NOTE_OR_FOOTER_STARTS)


def _is_ignored_line(line: str) -> bool:
    """
    Return True for headers, footers, metadata, method sub-lines, bullets,
    and prose/guideline lines that cannot be lab result rows.
    """
    if not line:
        return True

    lower = line.lower()

    # Page markers and synthetic banners/footers
    if re.match(r"^---\s*page\s+\d+\s*---$", lower):
        return True
    if "synthetic sample" in lower or "not a real medical report" in lower:
        return True
    if re.search(r"\bpage\s+\d+(?:\s+of\s+\d+)?$", lower):
        return True

    # Bulleted or numbered guideline/impression lines (e.g., "- Total Cholesterol: ...")
    if re.match(r"^[-*•]\s+", line) or re.match(r"^\d+\.\s+", line):
        return True

    # Key-value metadata, method sub-lines, and prose guidelines contain colons, pipes, or semicolons
    if ":" in line or "|" in line or ";" in line:
        return True

    return False


def _is_section_heading(line: str) -> bool:
    """Return True if the line is an all-caps panel/section heading (not a test name)."""
    if any(char.isdigit() for char in line):
        return False

    upper = line.upper()
    if line == upper and any(keyword in upper for keyword in SECTION_HEADING_KEYWORDS):
        return True

    # Multi-word all-caps banner (e.g., "CLEARVIEW HEALTH LABS", "CLINICAL INDICATION")
    if line == upper and len(line.split()) >= 2:
        return True

    return False


def _is_valid_test_name(name: str) -> bool:
    """Validate that an extracted test name looks like a lab test, not prose or garbage."""
    name = name.strip()
    if not name or len(name) > 80:
        return False
    # Must contain at least one letter
    if not re.search(r"[A-Za-z]", name):
        return False
    # Reject lines ending with sentence punctuation or containing prose delimiters
    if name.endswith((".", ",", ":", ";")):
        return False
    # Reject standalone numbers or section headings
    if _is_section_heading(name):
        return False
    return True


def _build_row(test_name: str, value_str: str, unit: str, reference_range: str, flag: str = "") -> dict | None:
    """Clean and package a parsed lab result row into a dictionary."""
    clean_name = re.sub(r"\s+", " ", test_name).strip()
    if not _is_valid_test_name(clean_name):
        return None

    try:
        numeric_value = float(value_str)
    except ValueError:
        return None

    clean_unit = unit.strip()
    clean_range = re.sub(r"\s+", " ", reference_range).strip()

    return {
        "test_name": clean_name,
        "value": numeric_value,
        "unit": clean_unit,
        "reference_range": clean_range,
        "_flag": (flag or "").strip(),
    }


def _parse_lab_rows_with_flags(extracted_text: str) -> list[dict]:
    """
    Internal parser that extracts structured lab rows (including any printed flag)
    from raw PDF text.
    """
    if not extracted_text:
        return []

    rows = []
    in_table = False
    in_notes_section = False
    column_order = "value_first"
    pending_test_name = None

    for raw_line in extracted_text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip()
        if not line:
            continue

        # A page marker resets any pending multi-line test name, but lets multi-page tables continue
        if re.match(r"^---\s*page\s+\d+\s*---$", line.lower()):
            pending_test_name = None
            continue

        # Check if this line is a lab table column header
        detected_order = _detect_table_header(line)
        if detected_order is not None:
            in_table = True
            in_notes_section = False
            column_order = detected_order
            pending_test_name = None
            continue

        # Stop parsing once notes, guidelines, alerts, or footers begin
        if _is_note_or_footer_start(line):
            in_table = False
            in_notes_section = True
            pending_test_name = None
            continue

        # Skip remaining lines in a notes/guidelines section until a new table header appears
        if in_notes_section:
            continue

        # Skip headers, footers, metadata, method sub-lines, bullets, and colon lines
        if _is_ignored_line(line):
            continue

        # Skip all-caps section headings inside a panel (e.g., "KIDNEY FUNCTION PANEL")
        if _is_section_heading(line):
            pending_test_name = None
            continue

        # 1. Try multi-line continuation (e.g., Report 3 where test name is on the previous line)
        if pending_test_name:
            cont_match = (
                SWAPPED_CONTINUATION_REGEX.match(line)
                if column_order == "range_first"
                else STANDARD_CONTINUATION_REGEX.match(line)
            )
            if cont_match is None:
                # Also try the opposite continuation pattern just in case no header was present
                cont_match = SWAPPED_CONTINUATION_REGEX.match(line) or STANDARD_CONTINUATION_REGEX.match(line)

            if cont_match is not None:
                row = _build_row(
                    test_name=pending_test_name,
                    value_str=cont_match.group("value"),
                    unit=cont_match.group("unit"),
                    reference_range=cont_match.group("reference_range"),
                    flag=cont_match.group("flag") or "",
                )
                pending_test_name = None
                if row:
                    rows.append(row)
                continue

        # 2. Try single-line row matching (respect detected column order first)
        primary_regex = SWAPPED_ROW_REGEX if column_order == "range_first" else STANDARD_ROW_REGEX
        secondary_regex = STANDARD_ROW_REGEX if column_order == "range_first" else SWAPPED_ROW_REGEX

        match = primary_regex.match(line) or secondary_regex.match(line)
        if match is not None:
            row = _build_row(
                test_name=match.group("test_name"),
                value_str=match.group("value"),
                unit=match.group("unit"),
                reference_range=match.group("reference_range"),
                flag=match.group("flag") or "",
            )
            pending_test_name = None
            if row:
                rows.append(row)
            continue

        # 3. If inside a recognized table, handle a row whose reference range was left blank
        if in_table and column_order == "value_first":
            rangeless_match = RANGELESS_ROW_REGEX.match(line)
            if rangeless_match is not None:
                row = _build_row(
                    test_name=rangeless_match.group("test_name"),
                    value_str=rangeless_match.group("value"),
                    unit=rangeless_match.group("unit"),
                    reference_range="",
                    flag=rangeless_match.group("flag") or "",
                )
                pending_test_name = None
                if row:
                    rows.append(row)
                continue

        # 4. Otherwise, if inside a table and the line looks like a standalone test name,
        #    save it so it can pair with a continuation line right below it.
        if in_table and _is_valid_test_name(line) and not re.search(r"\d+\.\d+", line):
            pending_test_name = line
        else:
            pending_test_name = None

    return rows


def parse_lab_report(extracted_text: str) -> pd.DataFrame:
    """
    Parse lab test results from extracted PDF text into a structured table.

    Handles standard layouts, swapped column orders, multi-line test names,
    and reference range formats like "13.0 - 17.0", "70 to 99", "< 200 mg/dL",
    and "> 50 mg/dL", while ignoring headers, footers, method sub-lines, and
    guideline/note text.

    Args:
        extracted_text: Raw text extracted from a PDF report.

    Returns:
        A pandas DataFrame with columns:
        ["test_name", "value", "unit", "reference_range"]
        Returns an empty DataFrame with those columns if no lab rows are found.
    """
    rows = _parse_lab_rows_with_flags(extracted_text)
    if not rows:
        return pd.DataFrame(columns=LAB_TABLE_COLUMNS)

    clean_rows = [
        {
            "test_name": row["test_name"],
            "value": row["value"],
            "unit": row["unit"],
            "reference_range": row["reference_range"],
        }
        for row in rows
    ]
    return pd.DataFrame(clean_rows, columns=LAB_TABLE_COLUMNS)


def extract_report_critical_info(extracted_text: str) -> dict[str, dict]:
    """
    Extract critical thresholds or critical flags explicitly printed on a report.

    This reads ONLY information written directly in the report text (never invents
    medical limits):
    1. Explicit critical interpretations on a result row (e.g., "Critical High",
       "Critical Low").
    2. Explicit critical thresholds printed in an alert note
       (e.g., "Fasting Blood Glucose (428 mg/dL; critical threshold > 400 mg/dL)").

    Args:
        extracted_text: Raw text extracted from a PDF report.

    Returns:
        Dictionary mapping lowercase test name -> dict with optional keys:
        "critical_low", "critical_high", and/or "printed_critical".
    """
    if not extracted_text:
        return {}

    critical_info: dict[str, dict] = {}

    # 1. Check explicit critical labels printed on parsed result rows
    for row in _parse_lab_rows_with_flags(extracted_text):
        flag_lower = row.get("_flag", "").lower()
        key = row["test_name"].strip().lower()
        if "critical high" in flag_lower or "panic high" in flag_lower:
            critical_info.setdefault(key, {})["printed_critical"] = "Critical High"
        elif "critical low" in flag_lower or "panic low" in flag_lower:
            critical_info.setdefault(key, {})["printed_critical"] = "Critical Low"

    # 2. Check explicit critical thresholds printed in alert text (join wrapped lines first)
    collapsed = re.sub(r"\s+", " ", extracted_text)
    threshold_pattern = re.compile(
        rf"([A-Za-z][A-Za-z0-9\s\-/()]{{1,50}}?)\s*\("
        rf"[^)]*?critical\s+(?:threshold|limit|value)\s*"
        rf"(<=|>=|≤|≥|<|>)\s*({NUMBER_RE})",
        re.IGNORECASE,
    )
    for match in threshold_pattern.finditer(collapsed):
        raw_name = match.group(1).strip()
        # Strip leading prefixes like "CRITICAL VALUE ALERT (SYNTHETIC SAMPLE): " or "and "
        raw_name = re.sub(r"^.*?:\s*", "", raw_name)
        raw_name = re.sub(r"^(?:and|,)\s+", "", raw_name, flags=re.IGNORECASE).strip()
        operator = match.group(2)
        threshold_val = float(match.group(3))
        key = raw_name.lower()

        if operator in (">", ">=", "≥"):
            critical_info.setdefault(key, {})["critical_high"] = threshold_val
        elif operator in ("<", "<=", "≤"):
            critical_info.setdefault(key, {})["critical_low"] = threshold_val

    return critical_info
