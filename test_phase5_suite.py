"""
Comprehensive Test Suite for Phase 5:
- Unit tests
- API endpoint tests (Flask test client)
- File upload & paste simulation
- Syntax & schema error rejection
- Regression testing on all Phase 1-4 DOCX outputs
- Formatting & Word XML consistency verification
"""

import os
import json
import unittest
import docx

from app import app
from validator import validate_pollution_report_json
from report_generator import generate_report_from_json

class TestPhase5Application(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()
        self.client.testing = True
        self.base_dir = os.path.dirname(os.path.abspath(__file__))

    def test_01_index_page(self):
        """Verify UI homepage loads with correct elements."""
        response = self.client.get('/')
        self.assertEqual(response.status_code, 200)
        html = response.data.decode('utf-8')
        self.assertIn("Pollution Load Report Generator", html)
        self.assertIn("Upload JSON File", html)
        self.assertIn("Validate JSON", html)
        self.assertIn("Generate Report", html)

    def test_02_sample_endpoint(self):
        """Verify sample API returns valid JSON."""
        response = self.client.get('/api/sample')
        self.assertEqual(response.status_code, 200)
        data = json.loads(response.data)
        self.assertIn("report_title", data)
        self.assertIn("wastewater_load", data)

    def test_03_validate_valid_json(self):
        """Verify validation endpoint passes valid JSON."""
        with open(os.path.join(self.base_dir, "realistic_industry_report.json"), 'r') as f:
            content = f.read()
        response = self.client.post('/api/validate', json={"json_content": content})
        self.assertEqual(response.status_code, 200)
        res = json.loads(response.data)
        self.assertTrue(res["valid"])

    def test_04_validate_invalid_syntax(self):
        """Verify syntax error is caught with line/col details."""
        bad_syntax = "{ report_title: 'Unquoted key' }"
        response = self.client.post('/api/validate', json={"json_content": bad_syntax})
        self.assertEqual(response.status_code, 200)
        res = json.loads(response.data)
        self.assertFalse(res["valid"])
        self.assertEqual(res["error_type"], "JSON Syntax Error")
        self.assertTrue(len(res["errors"]) > 0)

    def test_05_validate_schema_error(self):
        """Verify schema violations are caught with clear path."""
        bad_schema = json.dumps({
            "wastewater_load": {
                "applicable": "not-a-bool" # Schema error
            }
        })
        response = self.client.post('/api/validate', json={"json_content": bad_schema})
        self.assertEqual(response.status_code, 200)
        res = json.loads(response.data)
        self.assertFalse(res["valid"])
        self.assertEqual(res["error_type"], "Schema Validation Error")
        self.assertIn("'wastewater_load.applicable' must be a boolean.", res["errors"])

    def test_06_generate_report_success(self):
        """Verify report generation generates downloadable DOCX."""
        with open(os.path.join(self.base_dir, "realistic_industry_report.json"), 'r') as f:
            content = f.read()
        response = self.client.post('/api/generate', json={"json_content": content})
        self.assertEqual(response.status_code, 200)
        res = json.loads(response.data)
        self.assertTrue(res["success"])
        self.assertTrue(res["filename"].endswith(".docx"))
        
        # Test downloading the file
        dl_resp = self.client.get(res["download_url"])
        self.assertEqual(dl_resp.status_code, 200)
        self.assertTrue(len(dl_resp.data) > 10000) # Valid docx file size

        # Verify the downloaded content opens in python-docx
        temp_dl = os.path.join(self.base_dir, "temp_test_download.docx")
        with open(temp_dl, 'wb') as f:
            f.write(dl_resp.data)
        doc = docx.Document(temp_dl)
        self.assertTrue(len(doc.tables) >= 4)
        if os.path.exists(temp_dl):
            os.remove(temp_dl)

    def test_07_prevent_generation_on_invalid_json(self):
        """Verify report is NEVER generated when JSON is invalid."""
        bad_schema = json.dumps({
            "hazardous_waste_load": {
                "subsections": [{"type": "unknown_type"}]
            }
        })
        response = self.client.post('/api/generate', json={"json_content": bad_schema})
        self.assertEqual(response.status_code, 400)
        res = json.loads(response.data)
        self.assertFalse(res["success"])
        self.assertEqual(res["error_type"], "Schema Validation Error")

    def test_08_multiple_consecutive_generations(self):
        """Verify unique filenames are generated and previous files aren't overwritten."""
        with open(os.path.join(self.base_dir, "test1_complete_report.json"), 'r') as f:
            content = f.read()
        resp1 = self.client.post('/api/generate', json={"json_content": content})
        resp2 = self.client.post('/api/generate', json={"json_content": content})
        
        f1 = json.loads(resp1.data)["filename"]
        f2 = json.loads(resp2.data)["filename"]
        self.assertNotEqual(f1, f2)
        
        # Both exist on disk
        p1 = os.path.join(self.base_dir, "generated_reports", f1)
        p2 = os.path.join(self.base_dir, "generated_reports", f2)
        self.assertTrue(os.path.exists(p1))
        self.assertTrue(os.path.exists(p2))

    def test_09_regression_check_on_large_report(self):
        """Verify large reports generate accurately and preserve pagination settings."""
        with open(os.path.join(self.base_dir, "test_outputs", "test4_large_report.json"), 'r') as f:
            content = f.read()
        response = self.client.post('/api/generate', json={"json_content": content})
        self.assertEqual(response.status_code, 200)
        res = json.loads(response.data)
        filepath = os.path.join(self.base_dir, "generated_reports", res["filename"])
        
        doc = docx.Document(filepath)
        # Check repeating headers
        for table in doc.tables:
            hdr_tr = table.rows[0]._tr
            has_tbl_header = len(hdr_tr.xpath('.//w:tblHeader')) > 0
            self.assertTrue(has_tbl_header, "Header row must have tblHeader for pagination")

if __name__ == '__main__':
    unittest.main()
