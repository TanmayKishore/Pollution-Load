"""
Unit & Integration Tests for Node-Based AI Extraction and Deterministic Validation:
1. Numerical extraction and decimal precision
2. Ranges and inequality symbols preservation
3. Missing value detection (clean nulls)
4. Invalid data type detection
5. Unit validation & permissible range checks
6. Cross-field consistency & dependencies
7. Duplicate detection
8. Source traceability verification
9. Unverifiable values categorization
10. Human correction and revalidation
11. Approved JSON compatibility with existing report generator
12. Configurable rules hot-swapping without modifying core validator
"""

import os
import json
import unittest

from deterministic_validator import (
    DeterministicValidator,
    STATUS_VALID,
    STATUS_INVALID,
    STATUS_WARNING,
    STATUS_UNVERIFIABLE,
    STATUS_MISSING
)
from extraction_pipeline import ExtractionPipeline
from approval_manager import ApprovalManager
from report_generator import generate_report_from_json

class TestPhase5NodeWorkflow(unittest.TestCase):
    def setUp(self):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.validator = DeterministicValidator()
        self.pipeline = ExtractionPipeline()
        self.approval = ApprovalManager()

    def test_01_numerical_precision_and_extraction(self):
        """Test extraction preserves exact decimal precision."""
        raw_text = "Product: Reactive Red ME6BL : 20.00 MT/Month, Wastewater flow = 2.27 KL/Day, Pollution load = 23.460 KG/Day"
        res = self.pipeline.process_raw_input(raw_text)
        mapped = res["mapped_document"]
        
        prod = mapped["wastewater_load"]["products"][0]
        self.assertEqual(prod["production_mt_per_month"], 20.0)
        self.assertEqual(prod["ww_generation_kl_per_day"], 2.27)
        self.assertEqual(prod["pollution_load_kg_per_day"], 23.46)

    def test_02_preservation_of_ranges_and_inequalities(self):
        """Test parsing of ranges ('40.15 ~ 41') and inequalities ('< 0.001')."""
        num_val, num_type = self.validator._parse_numeric("40.15 ~ 41")
        self.assertEqual(num_type, "RANGE")
        self.assertAlmostEqual(num_val, 40.575)

        num_val2, num_type2 = self.validator._parse_numeric("< 0.001")
        self.assertEqual(num_type2, "INEQUALITY")
        self.assertEqual(num_val2, 0.001)

    def test_03_missing_value_detection(self):
        """Missing values must produce explicit MISSING issue status."""
        test_doc = {
            "wastewater_load": {
                "applicable": True,
                "products": [
                    {"sr_no": "1.", "name": "", "production_mt_per_month": 50.0} # name missing
                ]
            }
        }
        report = self.validator.validate(test_doc)
        missing_issues = [i for i in report["issues"] if i["status"] == STATUS_MISSING]
        self.assertTrue(len(missing_issues) > 0)
        self.assertEqual(missing_issues[0]["path"], "wastewater_load.products[0].name")

    def test_04_invalid_data_type_detection(self):
        """Non-numeric string in numeric field must be flagged INVALID."""
        test_doc = {
            "air_pollution_load": {
                "applicable": True,
                "sources": [
                    {
                        "source_name": "Boiler",
                        "stack_height_m": "thirty-meters", # invalid type
                        "pollutants": [{"pollutant_name": "PM"}]
                    }
                ]
            }
        }
        report = self.validator.validate(test_doc)
        invalid_issues = [i for i in report["issues"] if i["status"] == STATUS_INVALID and i["category"] == "VALUE"]
        self.assertTrue(len(invalid_issues) > 0)

    def test_05_configurable_range_validation(self):
        """Value outside configured permissible range triggers WARNING with description."""
        test_doc = {
            "air_pollution_load": {
                "applicable": True,
                "sources": [
                    {
                        "source_name": "Boiler",
                        "stack_height_m": 250.0, # max is 150m in validation_rules.json
                        "pollutants": [{"pollutant_name": "PM"}]
                    }
                ]
            }
        }
        report = self.validator.validate(test_doc)
        range_warnings = [i for i in report["issues"] if i["category"] == "RANGE"]
        self.assertTrue(len(range_warnings) > 0)
        self.assertIn("falls outside configured permissible range", range_warnings[0]["message"])

    def test_06_dependency_and_logical_checks(self):
        """Air source without pollutants must be flagged INVALID."""
        test_doc = {
            "air_pollution_load": {
                "applicable": True,
                "sources": [
                    {
                        "source_name": "Boiler",
                        "pollutants": [] # Missing required pollutants list
                    }
                ]
            }
        }
        report = self.validator.validate(test_doc)
        dep_issues = [i for i in report["issues"] if i["category"] == "LOGICAL" and i["status"] == STATUS_INVALID]
        self.assertTrue(len(dep_issues) > 0)

    def test_07_duplicate_detection(self):
        """Duplicate product names trigger WARNING."""
        test_doc = {
            "wastewater_load": {
                "applicable": True,
                "products": [
                    {"name": "Chemical A", "ww_generation_kl_per_day": 1.0, "_source_trace": "line 1"},
                    {"name": "Chemical A", "ww_generation_kl_per_day": 2.0, "_source_trace": "line 2"}
                ]
            }
        }
        report = self.validator.validate(test_doc)
        dup_issues = [i for i in report["issues"] if "Duplicate" in i["message"]]
        self.assertTrue(len(dup_issues) > 0)

    def test_08_source_traceability(self):
        """Untraced records are flagged UNVERIFIABLE."""
        test_doc = {
            "wastewater_load": {
                "applicable": True,
                "products": [
                    {"name": "Chemical X", "ww_generation_kl_per_day": 1.0} # No _source_trace
                ]
            }
        }
        report = self.validator.validate(test_doc)
        trace_issues = [i for i in report["issues"] if i["status"] == STATUS_UNVERIFIABLE]
        self.assertTrue(len(trace_issues) > 0)

    def test_09_human_correction_and_revalidation(self):
        """Human correction updates data, records audit log, and clears errors."""
        bad_doc = {
            "air_pollution_load": {
                "applicable": True,
                "sources": [{"source_name": "Boiler", "stack_height_m": "invalid"}]
            }
        }
        good_doc = {
            "air_pollution_load": {
                "applicable": True,
                "sources": [{
                    "source_name": "Boiler", 
                    "stack_height_m": 30.0,
                    "pollutants": [{"pollutant_name": "PM", "emission_mg_per_nm3": 150}],
                    "_source_trace": "Stack height measured 30m"
                }]
            }
        }
        res = self.approval.record_correction_and_revalidate(
            original_data=bad_doc,
            corrected_data=good_doc,
            reviewer="Environmental Auditor A",
            reason="Corrected non-numeric stack height to 30.0m"
        )
        self.assertTrue(res["success"])
        self.assertTrue(os.path.exists(res["audit_file"]))
        self.assertTrue(res["can_approve"])

    def test_10_approved_json_compatibility_with_docx_generator(self):
        """Approved JSON stripped of internal trace metadata generates DOCX cleanly."""
        raw_text = (
            "Product: Reactive Red ME6BL : 20.0 MT/Month, WW generation = 2.27 KL/Day, Load = 23.46 KG/Day\n"
            "Utility: Boiler Blowdown : 0.62 KL/Day, Load = 0.02 KG/Day\n"
            "Stack: Boiler (2.0 TPH) : height = 30m, 24 hrs, PM = 150, SO2 = 262\n"
            "Hazardous: Process Waste : SCH.I/26.1, 21.11 MT/Annum"
        )
        ingested = self.pipeline.ingest_input(raw_text)
        extracted = self.pipeline.extract_information(ingested)
        mapped = self.pipeline.map_to_target_schema(extracted)

        approved_json_path = os.path.join(self.base_dir, "test_approved_output.json")
        self.approval.export_approved_json(mapped, approved_json_path, approver="Lead EIA Reviewer")
        
        # Verify DOCX generation succeeds
        docx_output = os.path.join(self.base_dir, "test_approved_output.docx")
        generate_report_from_json(approved_json_path, docx_output)
        self.assertTrue(os.path.exists(docx_output))

    def test_11_configurable_rules_extension(self):
        """Adding a new rule dynamically via custom rules dict requires no code changes."""
        custom_rules = {
            "permissible_ranges": {
                "custom_pressure_bar": {"min": 1.0, "max": 10.0, "description": "Steam pressure range"}
            }
        }
        custom_rules_path = os.path.join(self.base_dir, "test_custom_rules.json")
        with open(custom_rules_path, 'w', encoding='utf-8') as f:
            json.dump(custom_rules, f)

        val = DeterministicValidator(rules_path=custom_rules_path)
        issues = []
        val._check_range("custom_pressure_bar", 15.0, "test.pressure", issues)
        self.assertEqual(len(issues), 1)
        self.assertIn("falls outside configured permissible range [1.0, 10.0]", issues[0].message)

        if os.path.exists(custom_rules_path):
            os.remove(custom_rules_path)

if __name__ == '__main__':
    unittest.main()
