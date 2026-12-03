# Synthetic Sample Reports — Ground-Truth Answer Key (`ANSWERS.md`)

> **Disclaimer:** All 6 sample PDFs in `samples/` contain **100% synthetic, fake patient data** created solely for software testing. They are **not** real medical records.

Use this file to check the extraction and classification accuracy of your parser in Stage 3 and your evaluation script in Stage 7.

---

## Reference Range Sources Used
All adult reference ranges and critical thresholds in these synthetic reports were checked against standard clinical references:
- **CBC, Kidney, Liver, Electrolytes:** MedlinePlus (U.S. National Library of Medicine) / Mayo Clinic standard adult intervals
- **Lipid Profile:** American Heart Association (AHA) / MedlinePlus adult guidelines
- **Thyroid Panel:** American Thyroid Association (ATA) / MedlinePlus non-pregnant adult ranges
- **Blood Sugar / Diabetes:** American Diabetes Association (ADA) / MedlinePlus
- **Critical Thresholds:** Standard clinical laboratory panic/critical limits (Glucose > 400 mg/dL; Potassium > 6.0 mEq/L)

---

## 1. `01_cbc_report.pdf` — Complete Blood Count (CBC)
- **Layout:** Classic Hospital Grid Table (`Test Name | Result | Units | Reference Range | Flag`)
- **Fake Patient:** Aarav Sharma (34 Y, Male, ID: `SYN-1001`)
- **Total Lab Tests:** 6 (1 Normal, 4 Low, 1 High, 0 Critical)

| Test Name | Expected Value | Unit | Reference Range | Printed Flag | Expected Classification |
| --- | ---: | --- | --- | :---: | --- |
| Hemoglobin (Hb) | 11.2 | g/dL | 13.5 - 17.5 | L | Low |
| Red Blood Cell Count (RBC) | 4.10 | million/uL | 4.32 - 5.72 | L | Low |
| Hematocrit (Hct) | 34.5 | % | 38.3 - 48.6 | L | Low |
| MCV (Mean Corpuscular Volume) | 76.0 | fL | 80.0 - 100.0 | L | Low |
| White Blood Cell Count (WBC) | 12.8 | 10^3/uL | 4.5 - 11.0 | H | High |
| Platelet Count | 245 | 10^3/uL | 150 - 400 | *(blank)* | Normal |

---

## 2. `02_lipid_profile.pdf` — Lipid Profile
- **Layout:** Minimalist Borderless Table (`Parameter | Observed Value | Reference Interval`), value and unit combined in one cell, no Flag column, inequality ranges (`<`, `>`)
- **Fake Patient:** Maya Patel (48 Y, Female, ID: `SYN-1002`)
- **Total Lab Tests:** 5 (1 Normal, 1 Low, 3 High, 0 Critical)

| Test Name | Expected Value | Unit | Reference Range | Printed Flag | Expected Classification |
| --- | ---: | --- | --- | :---: | --- |
| Total Cholesterol | 242 | mg/dL | < 200 | *(none)* | High |
| LDL Cholesterol | 174 | mg/dL | < 100 | *(none)* | High |
| HDL Cholesterol | 42 | mg/dL | > 50 | *(none)* | Low |
| Triglycerides | 130 | mg/dL | < 150 | *(none)* | Normal |
| Non-HDL Cholesterol | 200 | mg/dL | < 130 | *(none)* | High |

---

## 3. `03_thyroid_panel.pdf` — Thyroid Function Panel
- **Layout:** Compact Clinic Slip with swapped column order (`Investigation | Biological Ref. Interval | Unit | Patient Value`) and assay method sub-lines under each test name
- **Fake Patient:** Elena Vance (39 Y, Female, ID: `SYN-1003`)
- **Total Lab Tests:** 5 (2 Normal, 2 Low, 1 High, 0 Critical)

| Test Name | Expected Value | Unit | Reference Range | Printed Flag | Expected Classification |
| --- | ---: | --- | --- | :---: | --- |
| TSH (Thyroid Stimulating Hormone) | 8.40 | uIU/mL | 0.40 - 4.50 | *(none)* | High |
| Free T4 (FT4) | 0.62 | ng/dL | 0.80 - 1.80 | *(none)* | Low |
| Free T3 (FT3) | 2.85 | pg/mL | 2.00 - 4.40 | *(none)* | Normal |
| Total T4 (Thyroxine) | 4.1 | mcg/dL | 5.0 - 12.0 | *(none)* | Low |
| Total T3 (Triiodothyronine) | 112 | ng/dL | 78 - 180 | *(none)* | Normal |

---

## 4. `04_combined_metabolic_sugar.pdf` — Combined Blood Sugar & Metabolic Panel
- **Layout:** Multi-Section Grouped Panel (`Test | Value | Unit | Normal Range | Interpretation`) with section headers, `"to"` range syntax (`70 to 99`), and critical value alert box
- **Fake Patient:** David Chen (56 Y, Male, ID: `SYN-1004`)
- **Total Lab Tests:** 8 (4 Normal, 0 Low, 2 High, 2 Critical High)

| Section | Test Name | Expected Value | Unit | Reference Range | Printed Interpretation | Expected Classification |
| --- | --- | ---: | --- | --- | --- | --- |
| Blood Sugar / Diabetes | Fasting Blood Glucose | 428 | mg/dL | 70 to 99 | Critical High | Critical High |
| Blood Sugar / Diabetes | HbA1c (Glycated Hemoglobin) | 8.6 | % | < 5.7 | High | High |
| Kidney Function | Serum Creatinine | 1.0 | mg/dL | 0.7 to 1.2 | Normal | Normal |
| Kidney Function | Blood Urea Nitrogen (BUN) | 16 | mg/dL | 6 to 20 | Normal | Normal |
| Liver Function | ALT (Alanine Aminotransferase) | 58 | U/L | 4 to 36 | High | High |
| Liver Function | AST (Aspartate Aminotransferase) | 29 | U/L | 8 to 33 | Normal | Normal |
| Electrolytes | Serum Sodium | 138 | mEq/L | 135 to 145 | Normal | Normal |
| Electrolytes | Serum Potassium | 6.3 | mEq/L | 3.5 to 5.0 | Critical High | Critical High |

---

## Summary Totals Across All 4 Blood Reports
- **Total lab tests:** 24
- **Normal:** 8
- **Low:** 7
- **High:** 7
- **Critical High:** 2

---

## Non-Lab Text Reports (for Stage 4 Plain-Language Explanation Testing)

### 5. `05_radiology_chest_xray.pdf` — Radiology-Style Text Report
- **Fake Patient:** Priya Nair (52 Y, Female, ID: `SYN-1005`)
- **Report Type:** 2-View Chest X-Ray (PA & Lateral)
- **Key Sections to Extract:** Clinical Indication, Technique, Comparison, Findings (Lungs & Pleura, Heart & Mediastinum, Osseous Structures), Impression.
- **Key Terms for Future Explanation:** focal patchy airspace opacity, bibasilar interstitial prominence, pneumothorax, pleural effusion, cardiomegaly, atherosclerotic calcification, osteophytic spurring, atelectasis.

### 6. `06_discharge_summary.pdf` — Discharge-Summary-Style Text Report
- **Fake Patient:** Robert Alvarez (61 Y, Male, ID: `SYN-1006`)
- **Report Type:** Inpatient Hospital Discharge Summary (3-day stay)
- **Key Sections to Extract:** Reason for Admission, Brief Hospital Course, Key Investigations During Admission, Condition at Discharge, Discharge Plan & Follow-Up Instructions.
- **Key Terms for Future Explanation:** febrile, volume depletion, transient hyperglycemia, tachycardic, SpO2, empiric therapy, afebrile, hemodynamically stable, dyspnea, normotensive.
