# Pollution Load Estimation Report Generator: User Guide

A practical, web-based and CLI application to validate structured environmental pollution JSON data and generate reference-accurate, editable Microsoft Word (`.docx`) reports.

---

## 1. Quick Start

### Option A: Web Application
Start the local web application:
```powershell
python app.py
```
Open your browser and navigate to:
```
http://127.0.0.1:5000/
```

### Option B: Command Line (CLI)
Generate a report directly from a JSON file:
```powershell
python report_generator.py <path_to_input.json> <path_to_output.docx>
```

---

## 2. Using the Web Interface

1. **Upload or Paste JSON:**
   - Drag & drop a `.json` file into the upload zone, or click **Browse Files**.
   - Alternatively, paste or edit JSON text directly into the text area.
   - Use **Load Sample JSON** to load a realistic multi-stream industry dataset.
2. **Validate JSON:**
   - Click **Validate JSON** to check both JSON syntax and schema compliance without generating a file.
   - Syntax errors report the exact line and column number.
   - Schema errors report the specific field path (e.g., `'hazardous_waste_load.subsections[0].type'`).
3. **Generate Report:**
   - Click **Generate Report**. If the JSON is valid, a professional `.docx` document is generated.
4. **Download DOCX:**
   - Click the green **Download DOCX Report** button to save the editable document.

---

## 3. Project Structure

```
f:\EIA\PollutionLoad\
│
├── app.py                             # Flask web application & REST API
├── report_generator.py                # Core DOCX generation engine
├── validator.py                       # JSON syntax & schema validation module
├── JSON_SCHEMA.md                     # Comprehensive schema reference documentation
├── README.md                          # Application user guide
│
├── templates\
│   └── index.html                     # Web UI (drag-and-drop, editor, validation, download)
│
├── generated_reports\                 # Storage for generated DOCX reports
│   └── Pollution_Load_Report_*.docx   # Uniquely named generated reports
│
├── test_outputs\                      # Test suite outputs (Tests 2–7)
│   ├── test2_missing_sections.docx
│   ├── test3_missing_values.docx
│   ├── test4_large_report.docx
│   ├── test5_long_descriptions.docx
│   ├── test6_additional_subsections.docx
│   └── test7_numerical_accuracy.docx
│
├── test1_complete_report.json         # Reference document reproduction JSON
├── realistic_industry_report.json     # Realistic multi-stream industry JSON
├── run_all_tests.py                   # Regression test runner (scenarios 2 to 7)
└── test_phase5_suite.py               # Full Phase 5 integration & API test suite
```

---

## 4. Key Design & Reliability Features

- **Strict Validation Gate:** Reports are never generated from invalid JSON syntax or broken schemas.
- **Accidental Overwrites Prevented:** Each report generated through the web app receives a timestamp and collision-resistant unique token (`Pollution_Load_Report_<timestamp>_<uuid>.docx`).
- **Data Integrity:** Numerical values, ranges (e.g., `40.15 ~ 41`, `0.05 ~ 0.15`), and inequality signs (`< 0.001`) are rendered verbatim without rounding or modification.
- **Dynamic Formatting:** Missing individual fields render clean blank cells; omitted sections render `Not Applicable`.
- **Multi-page Pagination:** Table headers repeat (`w:tblHeader`), rows are protected from breaking across pages (`w:cantSplit`), and headings stay with their tables (`w:keepWithNext`).
