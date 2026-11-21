"""
End-to-End Demonstration:
Source Input -> AI/Rule Extraction -> Stream Classification -> Target JSON Mapping
-> Deterministic Validation -> Human Review & Approval -> Approved JSON -> Final DOCX Report
"""

import os
import json
from extraction_pipeline import ExtractionPipeline
from deterministic_validator import DeterministicValidator
from approval_manager import ApprovalManager
from report_generator import generate_report_from_json

def run_e2e_pipeline():
    base_dir = r"f:\EIA\PollutionLoad"
    
    # 1. Source Input (Raw Industry Notes / Document text)
    source_notes = """
    FACILITY EMISSION & EFFLUENT SURVEY NOTES:
    - Manufacturing Product: Reactive Blue ME2RL : 45.0 MT/Month, WW generation = 3.15 KL/Day, Pollution load = 31.50 KG/Day, Total Hardness = 8500 mg/L
    - Manufacturing Product: Reactive Red ME6BL : 20.0 MT/Month, WW generation = 2.27 KL/Day, Pollution load = 23.46 KG/Day, Total Hardness = 10335 mg/L
    - Utility: High Pressure Steam Boiler : WW generation = 0.62 KL/Day, Total Hardness = 30 mg/L, Pollution load = 0.02 KG/Day
    - Utility: Cooling Tower Blowdown : WW generation = 1.00 KL/Day, Total Hardness = 48 mg/L, Pollution load = 0.05 KG/Day
    - Utility: Equipment Washing : WW generation = 1.50 KL/Day, Total Hardness = 2400 mg/L, Pollution load = 3.60 KG/Day
    - Air Stack 1: Boiler (2.0 TPH) : height = 30m, 24 hrs, PM = 150 mg/Nm3, SO2 = 262 mg/Nm3, NOx = 92 mg/Nm3
    - Air Stack 2: Hot Air Generator for Spray Dryer : height = 11m, 4 hrs, PM = 150 mg/Nm3, SO2 = 262 mg/Nm3, NOx = 92 mg/Nm3
    - Hazardous Waste from Process: Process Waste : SCH.I/26.1, 21.11 MT/Annum
    - Hazardous Waste from ETP: ETP Sludge : SCH.I/35.3, 40.15 ~ 41 MT/Annum
    """

    print("=== STEP 1: Ingesting Raw Source Input ===")
    pipeline = ExtractionPipeline()
    ingested = pipeline.ingest_input(source_notes, source_id="EIA_Survey_Note_2026")
    print(f"Ingested {ingested['character_count']} characters.")

    print("\n=== STEP 2: Extracting Pollution Streams with Trace Evidence ===")
    extracted = pipeline.extract_information(ingested)
    print(f"Extracted {len(extracted['extracted_streams'])} candidate streams with context traceability.")

    print("\n=== STEP 3: Mapping to Target JSON Schema ===")
    mapped_doc = pipeline.map_to_target_schema(extracted, title="POLLUTION LOAD ESTIMATION")
    
    print("\n=== STEP 4: Executing Deterministic Validation Engine ===")
    validator = DeterministicValidator()
    val_report = validator.validate(mapped_doc)
    print(f"Validation Status: {val_report['overall_status']}")
    print(f"Counts: {val_report['counts']}")
    if val_report['issues']:
        print("Issues identified:")
        for iss in val_report['issues']:
            print(f"  [{iss['status']}] {iss['category']} - {iss['path']}: {iss['message']}")

    print("\n=== STEP 5: Human Review & Approval ===")
    approval_mgr = ApprovalManager()
    review_result = approval_mgr.process_review(mapped_doc, reviewer="Senior Environmental Officer")
    print(f"Can Approve: {review_result['can_approve']}")

    print("\n=== STEP 6: Export Approved JSON ===")
    approved_json_path = os.path.join(base_dir, "approved_e2e_report.json")
    approval_mgr.export_approved_json(mapped_doc, approved_json_path, approver="Senior Environmental Officer")
    print(f"Approved clean JSON saved to: {approved_json_path}")

    print("\n=== STEP 7: Generate Final DOCX via Existing Generator ===")
    final_docx_path = os.path.join(base_dir, "Pollution_Load_Report_E2E_Approved.docx")
    generate_report_from_json(approved_json_path, final_docx_path)
    print(f"Final DOCX generated successfully at: {final_docx_path}")

if __name__ == "__main__":
    run_e2e_pipeline()
