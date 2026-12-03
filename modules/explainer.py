"""
LLM explanation layer using the official Google Gemini Python SDK (Stage 4).

This module connects to the Google Gemini API (via `google-genai`) to turn
medical reports into simple, non-diagnostic explanations for patients:
- For lab reports: sends ONLY the parsed and classified results table
  (never the raw PDF text).
- For text reports (such as radiology reports and discharge summaries):
  sends the extracted report text.

API keys are loaded from the local `.env` file (`GEMINI_API_KEY`) and are
never hardcoded in source code.
"""

import os

import pandas as pd
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

# Current stable Flash-Lite model on the Gemini API:
# fast, cost-effective, high-availability, and reliable at plain-language explanations.
DEFAULT_MODEL = "gemini-3.5-flash-lite"

# Environment variable name for the Gemini API key
ENV_API_KEY_NAME = "GEMINI_API_KEY"

# Values treated as "not configured yet"
PLACEHOLDER_API_KEYS = {
    "",
    "your_gemini_api_key_here",
    "your_api_key_here",
}

# Columns expected in a classified lab results table
LAB_EXPLANATION_COLUMNS = [
    "test_name",
    "value",
    "unit",
    "reference_range",
    "status",
]

# Required output sections (in order)
REQUIRED_SECTIONS = (
    "Summary",
    "What needs attention",
    "Glossary of terms",
    "Questions to ask your doctor",
)

# System instructions sent with every Gemini request
SYSTEM_PROMPT = """You are a helpful medical report explainer for patients with no medical background.

Follow these strict safety and clarity rules in every response:
1. Explain ONLY what is written in the provided report or lab results table. Do not invent values, causes, or facts.
2. NEVER diagnose any medical condition or disease.
3. NEVER suggest treatments, therapies, lifestyle prescriptions, or medicines. (If a discharge summary lists follow-up instructions already written in the report, you may briefly summarize what the report says without adding new medical advice.)
4. If any detail is unclear, missing, or you are unsure, explicitly say "not mentioned in the report".
5. Keep your language simple, calm, empathetic, and easy for a layperson to understand. Avoid unnecessary jargon, and explain any medical terms that appear in the report.
6. If any lab value is marked as Critical (Critical High or Critical Low), calmly point out that the report flags it as critical and encourage prompt review with a doctor — without diagnosing.
7. Remind the reader briefly that this explanation is for understanding only, is not medical advice, and they should discuss the report with their doctor.

Format your response in Markdown using EXACTLY these four headings in this exact order:

## Summary
A short, plain-language overview of what this report covers and what it shows, using only information from the report.

## What needs attention
Clearly list any values marked Low, High, Critical Low, or Critical High (for lab reports), or any key findings and follow-up items explicitly stated in the report (for text reports). If everything is within range or nothing abnormal is mentioned, state that clearly. Do not diagnose or suggest treatments.

## Glossary of terms
Bullet-point, plain-language definitions of the medical terms, abbreviations, or test names that actually appear in this report.

## Questions to ask your doctor
3 to 5 clear, practical questions the patient can ask their doctor based strictly on what is in this report.
"""


class ExplainerError(Exception):
    """Base error raised by the medical report explainer module."""


class MissingAPIKeyError(ExplainerError):
    """Raised when GEMINI_API_KEY is missing or still set to a placeholder."""


class ExplainerAPIError(ExplainerError):
    """Raised when calling the Gemini API fails or returns an empty response."""


def get_api_key(load_env: bool = True) -> str:
    """
    Read GEMINI_API_KEY from the environment (loading `.env` first by default).

    Args:
        load_env: If True, call `load_dotenv()` so keys in `.env` are loaded.

    Returns:
        The configured Gemini API key string.

    Raises:
        MissingAPIKeyError: If the key is missing, blank, or still a placeholder.
    """
    if load_env:
        # override=False ensures existing environment variables (such as test mocks) are respected
        load_dotenv(override=False)

    api_key = os.getenv(ENV_API_KEY_NAME, "").strip()
    if api_key.lower() in PLACEHOLDER_API_KEYS:
        raise MissingAPIKeyError(
            "GEMINI_API_KEY is missing or still set to the example placeholder. "
            "Add your real Gemini API key to the `.env` file (see `.env.example`) "
            "and try again."
        )

    return api_key


def _format_cell_value(value) -> str:
    """Format a numeric or text value cleanly for the Markdown table sent to Gemini."""
    if value is None or pd.isna(value):
        return "not mentioned in the report"
    if isinstance(value, (int, float)):
        return f"{float(value):g}"
    cleaned = str(value).strip()
    return cleaned if cleaned else "not mentioned in the report"


def format_lab_table_for_llm(classified_df: pd.DataFrame) -> str:
    """
    Convert the parsed and classified lab results DataFrame into a clean
    Markdown table string.

    Only the structured lab columns are included — no raw PDF text, headers,
    patient names, or report footers are sent to Gemini.

    Args:
        classified_df: DataFrame returned by `classify_lab_results()`.

    Returns:
        A Markdown table string representing the parsed lab results.

    Raises:
        ValueError: If `classified_df` is empty or missing required columns.
    """
    if classified_df is None or classified_df.empty:
        raise ValueError("Cannot explain an empty lab results table.")

    missing_cols = [col for col in LAB_EXPLANATION_COLUMNS if col not in classified_df.columns]
    if missing_cols:
        raise ValueError(f"Lab results table is missing required columns: {missing_cols}")

    lines = [
        "| Test Name | Value | Unit | Reference Range | Status |",
        "| --- | --- | --- | --- | --- |",
    ]

    for _, row in classified_df.iterrows():
        test_name = _format_cell_value(row["test_name"])
        value = _format_cell_value(row["value"])
        unit = _format_cell_value(row["unit"])
        ref_range = _format_cell_value(row["reference_range"])
        status = _format_cell_value(row["status"])
        lines.append(f"| {test_name} | {value} | {unit} | {ref_range} | {status} |")

    return "\n".join(lines)


def detect_text_report_type(report_text: str) -> str:
    """
    Detect whether a non-lab text report looks like a Radiology Report,
    a Discharge Summary, or a general Medical Text Report.
    """
    lower = (report_text or "").lower()

    discharge_keywords = (
        "discharge summary",
        "reason for admission",
        "hospital course",
        "condition at discharge",
        "date of discharge",
        "discharge plan",
    )
    if any(keyword in lower for keyword in discharge_keywords):
        return "Discharge Summary"

    radiology_keywords = (
        "radiology",
        "x-ray",
        "xray",
        "chest radiograph",
        "ct scan",
        "mri",
        "ultrasound",
        "impression:",
        "findings:",
        "technique:",
    )
    if any(keyword in lower for keyword in radiology_keywords):
        return "Radiology Report"

    return "Medical Text Report"


def build_lab_report_prompt(classified_df: pd.DataFrame) -> str:
    """
    Build the user prompt for a lab report using ONLY the parsed results table.
    """
    table_markdown = format_lab_table_for_llm(classified_df)
    return (
        "Please explain the following parsed lab results table in simple, "
        "non-diagnostic language for a patient.\n\n"
        "Important reminders:\n"
        "- Base your explanation ONLY on the table below.\n"
        "- The 'Status' column was already calculated by code from the reference ranges; "
        "respect those exact status labels.\n"
        "- Never diagnose, never suggest treatments or medicines, and say "
        "'not mentioned in the report' for any detail not present in the table.\n"
        "- Use the exact four Markdown sections: Summary, What needs attention, "
        "Glossary of terms, and Questions to ask your doctor.\n\n"
        "Parsed Lab Results Table:\n"
        f"{table_markdown}"
    )


def build_text_report_prompt(report_text: str, report_type: str | None = None) -> str:
    """
    Build the user prompt for a text-based medical report (radiology report or
    discharge summary) using the extracted report text.
    """
    cleaned_text = (report_text or "").strip()
    if not cleaned_text:
        raise ValueError("Cannot explain an empty medical report.")

    detected_type = report_type or detect_text_report_type(cleaned_text)
    return (
        f"Please explain the following {detected_type} in simple, non-diagnostic "
        "language for a patient.\n\n"
        "Important reminders:\n"
        "- Base your explanation ONLY on what is written in the report below.\n"
        "- Never diagnose, never suggest treatments or medicines, and say "
        "'not mentioned in the report' if something is unclear or not stated.\n"
        "- Use the exact four Markdown sections: Summary, What needs attention, "
        "Glossary of terms, and Questions to ask your doctor.\n\n"
        f"{detected_type} Text:\n"
        f"{cleaned_text}"
    )


def _format_api_error_message(error: errors.APIError) -> str:
    """Turn a Gemini APIError into a clear, beginner-friendly message."""
    status_code = getattr(error, "code", None)
    raw_message = getattr(error, "message", None) or str(error)

    if status_code in (401, 403):
        return (
            "The Gemini API rejected the API key. Please check that GEMINI_API_KEY "
            "in your `.env` file is valid and has Gemini API access."
        )
    if status_code == 429:
        return (
            "The Gemini API rate limit or quota was reached. "
            "Please wait a moment and try again."
        )
    if status_code == 404:
        return (
            f"The configured Gemini model could not be found (HTTP 404). "
            f"Details: {raw_message}"
        )
    if status_code and status_code >= 500:
        return (
            "The Gemini API is temporarily unavailable on Google's side. "
            "Please try again in a moment."
        )

    return f"Gemini API request failed: {raw_message}"


def _generate_explanation(
    prompt: str,
    model: str = DEFAULT_MODEL,
    client=None,
) -> str:
    """
    Send a prepared prompt to the Gemini API and return the explanation text.

    Args:
        prompt: The formatted user prompt.
        model: Gemini model identifier (defaults to `DEFAULT_MODEL`).
        client: Optional pre-built `genai.Client` (useful for unit tests).

    Returns:
        The generated Markdown explanation string.

    Raises:
        MissingAPIKeyError: If no client is provided and GEMINI_API_KEY is missing.
        ExplainerAPIError: If the Gemini API call fails or returns empty text.
    """
    if client is None:
        api_key = get_api_key()
        client = genai.Client(api_key=api_key)

    config = types.GenerateContentConfig(
        system_instruction=SYSTEM_PROMPT,
        temperature=0.2,
    )

    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
            config=config,
        )
    except errors.APIError as api_error:
        raise ExplainerAPIError(_format_api_error_message(api_error)) from api_error
    except Exception as unexpected_error:
        raise ExplainerAPIError(
            f"Could not connect to the Gemini API. Please check your internet "
            f"connection and try again. ({unexpected_error})"
        ) from unexpected_error

    explanation_text = (getattr(response, "text", None) or "").strip()
    if not explanation_text:
        raise ExplainerAPIError(
            "The Gemini API returned an empty response. Please try again."
        )

    return explanation_text


def explain_lab_report(
    classified_df: pd.DataFrame,
    model: str = DEFAULT_MODEL,
    client=None,
) -> str:
    """
    Generate a plain-language explanation for a lab report.

    Takes ONLY the parsed and classified lab results DataFrame (never raw PDF text).

    Args:
        classified_df: DataFrame returned by `classify_lab_results()`.
        model: Gemini model name to use (defaults to `DEFAULT_MODEL`).
        client: Optional `genai.Client` instance (for dependency injection/testing).

    Returns:
        Markdown explanation with Summary, What needs attention,
        Glossary of terms, and Questions to ask your doctor.
    """
    prompt = build_lab_report_prompt(classified_df)
    return _generate_explanation(prompt=prompt, model=model, client=client)


def explain_text_report(
    report_text: str,
    report_type: str | None = None,
    model: str = DEFAULT_MODEL,
    client=None,
) -> str:
    """
    Generate a plain-language explanation for a text-based medical report
    (such as a radiology report or discharge summary).

    Args:
        report_text: Extracted text from the PDF report.
        report_type: Optional label (e.g., "Radiology Report", "Discharge Summary").
            Detected automatically if omitted.
        model: Gemini model name to use (defaults to `DEFAULT_MODEL`).
        client: Optional `genai.Client` instance (for dependency injection/testing).

    Returns:
        Markdown explanation with Summary, What needs attention,
        Glossary of terms, and Questions to ask your doctor.
    """
    prompt = build_text_report_prompt(report_text=report_text, report_type=report_type)
    return _generate_explanation(prompt=prompt, model=model, client=client)
