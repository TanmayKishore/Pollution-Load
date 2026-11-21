# JSON Schema & Architecture (Extended with Traceability & Approvals)

This document specifies the authoritative schema for Pollution Load Estimation reports, extended to support source traceability and human review approval metadata.

---

## 1. Top-Level Structure

```json
{
  "report_title": "POLLUTION LOAD ESTIMATION",
  "report_description": "The pollution load for water, Air and Hazardous waste is estimated considering worst-case scenario.",
  "wastewater_load": { ... },
  "air_pollution_load": { ... },
  "hazardous_waste_load": { ... },
  "additional_sections": [ ... ],
  "_approval_metadata": {
    "approved_by": "Senior Environmental Reviewer",
    "approval_timestamp": "2026-11-15T12:00:00",
    "status": "APPROVED"
  }
}
```

---

## 2. Source Traceability Field (`_source_trace`)

During the AI extraction and mapping phases, every data record attaches an optional internal `_source_trace` string.
- **Purpose:** Associates the numerical value and stream with the exact sentence, table cell, or paragraph in the source input text.
- **Validation:** Records lacking `_source_trace` are flagged with status `UNVERIFIABLE` by the deterministic validator.
- **Exporting for DOCX Generation:** When approved, the `ApprovalManager` cleanly strips all internal `_source_trace` fields before passing the clean JSON to `report_generator.py`, guaranteeing 100% backward compatibility.

---

## 3. Configurable Validation Rules (`validation_rules.json`)

Validation is completely decoupled from code and driven by `validation_rules.json`:
- **Permissible Ranges:** Defines min/max boundaries for stack heights, daily working hours, and flow rates.
- **Accepted Units:** Approved unit synonyms for concentration, flows, and quantities.
- **Dependencies:** Inter-field dependencies (e.g. an air source must define at least one pollutant).
- **Uniqueness Keys:** Checks for accidental duplicate stream entries.

---

## 4. Issue Status Lifecycle

The deterministic validator classifies findings into 5 statuses:
- `VALID`: Passed all configured rules.
- `INVALID`: Failed structural, type, or critical dependency checks. Blocks approval.
- `WARNING`: Value outside standard range or minor duplicate. Requires human review.
- `UNVERIFIABLE`: Record lacks source text evidence. Requires verification.
- `MISSING`: Required field absent.
