# Project: AI-Based Medical Report Explainer

## Goal
A web app where a user uploads a medical report (PDF). The app extracts
the content, flags abnormal values, and explains the report in simple,
non-diagnostic language so patients can understand it before seeing a doctor.

## Who it is for
Patients who receive lab reports and other medical reports full of
technical terms and don't understand them.

## Build order (do ONE stage at a time, only when I ask)
1. Project setup and PDF text extraction
2. Sample (synthetic) reports for testing
3. Lab reports: extract test name, value, unit and reference range,
   then classify each as low / normal / high / critical using code (no AI)
4. LLM explanation layer (Gemini API) for lab reports and text reports
   (radiology, discharge summaries)
5. UI polish: color-coded results, clear disclaimer, "Try a sample report"
   button, download results
6. Stretch: scanned images/photos with OCR
7. Evaluation script and README

## Rules
- Never diagnose and never recommend treatment or medicines.
- Only explain what is written in the report. If something isn't in the
  report, say "not mentioned in the report".
- Always show a "this is not medical advice, consult your doctor" note.
- Do not store uploaded files. Process in memory only.
- Use only synthetic or public sample reports. No real patient data.
- Never hardcode API keys. Use a .env file and keep it out of Git.
- Check reference ranges against a reliable source. Do not invent them.

## Tech
- Python, Streamlit for the UI
- pdfplumber for PDF text
- Pandas for tables, Plotly for charts
- Google Gemini API for explanations
- Keep code simple, commented, and beginner-readable

## How to work with me
- Do only the stage I ask for. Don't build ahead.
- Explain each file you create in simple words.
- Tell me exactly which commands to run and why.
- Never invent test results or accuracy numbers.