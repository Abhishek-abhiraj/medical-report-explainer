# Medical Report Explainer

AI-based web app that helps patients understand their medical reports in
simple language. Upload a report, see which values are outside the normal
range, and get a plain-language explanation plus questions to ask your doctor.

**Live demo:** https://medical-report-explained.streamlit.app/
**Built for:** Samsung Innovation Campus 2026 Capstone
**Author:** Abhishek Abhiraj

> ⚠️ **Disclaimer:** This tool is for educational purposes only. It is not
> medical advice and does not diagnose conditions or recommend treatment.
> Always consult a qualified doctor about your medical report.

## Problem
[2 to 4 sentences: patients receive reports full of abbreviations and ranges
they can't interpret, causing anxiety and confusion before they see a doctor.]

## What it does
- Upload a PDF medical report, or try a built-in synthetic sample
- Extracts lab values (test, value, unit, reference range) from the report
- Classifies each value as Low / Normal / High / Critical using code
- Highlights abnormal values first
- Generates a plain-language explanation: summary, what needs attention,
  glossary, questions to ask your doctor
- Download results as PDF or text

## How it works
1. PDF text extraction with pdfplumber
2. Rule-based parsing and classification (no AI), using the range printed
   on the report
3. LLM explanation (Google Gemini), which only receives the parsed results
   and is instructed never to diagnose or suggest treatment

[Add a simple diagram or a short list of the pipeline. Explain why you use
rules plus an LLM instead of an LLM alone: accuracy, less hallucination,
easier to evaluate.]

## Screenshots
![Home](screenshots/home.png)
![Results](screenshots/results.png)
![Explanation](screenshots/explanation.png)

## Tech stack
Python, Streamlit, pdfplumber, Pandas, Google Gemini API, python-dotenv

## Project structure
[Paste a short tree: app.py, modules/extraction.py, classifier.py,
explainer.py, data/, samples/, tests/]

## Setup
1. Clone the repo: `git clone [your repo URL]`
2. Create and activate a virtual environment
3. `pip install -r requirements.txt`
4. Copy `.env.example` to `.env` and add your own `GEMINI_API_KEY`
5. `python -m streamlit run app.py`

## Evaluation
[Fill this ONLY with numbers from your real runs.]
- Extraction accuracy: [X of Y values correct across N sample reports]
- Explanation clarity: [average rating from N reviewers, 1 to 5]
- Safety checks: [what you tested, e.g. attempts to get a diagnosis, and results]
- Failure cases: [2 or 3 honest examples and what you learned]

## Limitations
- Works best with digital (text-based) PDFs; scans and photos are [not
  supported / experimental]
- Tested on synthetic reports only
- Layouts it has not seen may parse incorrectly
- Explanations come from an AI model and can contain errors
- [Add anything you found during testing]

## Privacy
- Uploaded files are processed in memory and not saved by this app
- The parsed results (or report text) are sent to Google's Gemini API to
  generate the explanation
- Do not upload real personal medical data to the demo
- Development and testing used synthetic data only

## Future work
[Hindi output, trend charts across reports, OCR for photos, more report types]

## Acknowledgements
Samsung Innovation Campus; Instructor : Prof Sachin Gupta Sir
