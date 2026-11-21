"""
Pollution Load Report Web Application
Flask backend serving the user interface and secure report-generation API.
"""

import os
import uuid
import json
import logging
from datetime import datetime
from flask import Flask, request, jsonify, render_template, send_from_directory, abort

from validator import validate_pollution_report_json
from report_generator import generate_report_from_json

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')
logger = logging.getLogger(__name__)

app = Flask(__name__, template_folder='templates')

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_DIR = os.path.join(BASE_DIR, "generated_reports")
SAMPLE_JSON_PATH = os.path.join(BASE_DIR, "realistic_industry_report.json")

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Maximum request payload size: 16 MB
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

@app.route('/')
def index():
    """Serves the main application user interface."""
    return render_template('index.html')

@app.route('/api/sample', methods=['GET'])
def get_sample():
    """Returns sample industry JSON data for one-click testing."""
    if os.path.exists(SAMPLE_JSON_PATH):
        with open(SAMPLE_JSON_PATH, 'r', encoding='utf-8') as f:
            return jsonify(json.load(f))
    return jsonify({"error": "Sample file not found"}), 404

@app.route('/api/validate', methods=['POST'])
def validate_json_endpoint():
    """Validates the input JSON without generating a report."""
    req_data = request.get_json(silent=True)
    if not req_data or "json_content" not in req_data:
        return jsonify({
            "valid": False,
            "error_type": "Missing Input",
            "errors": ["No JSON content provided in request."]
        }), 400

    content_str = req_data["json_content"].strip()
    if not content_str:
        return jsonify({
            "valid": False,
            "error_type": "Empty Input",
            "errors": ["The JSON content cannot be empty."]
        }), 400

    # 1. Parse JSON Syntax
    try:
        parsed_data = json.loads(content_str)
    except json.JSONDecodeError as e:
        return jsonify({
            "valid": False,
            "error_type": "JSON Syntax Error",
            "errors": [f"Syntax error at line {e.lineno}, column {e.colno}: {e.msg}"]
        }), 200

    # 2. Run Schema & Structure Validation
    is_valid, errors = validate_pollution_report_json(parsed_data)
    if not is_valid:
        return jsonify({
            "valid": False,
            "error_type": "Schema Validation Error",
            "errors": errors
        }), 200

    return jsonify({
        "valid": True,
        "message": "JSON syntax and structure are fully valid."
    }), 200

@app.route('/api/generate', methods=['POST'])
def generate_report_endpoint():
    """Validates input JSON and generates an editable DOCX report."""
    req_data = request.get_json(silent=True)
    if not req_data or "json_content" not in req_data:
        return jsonify({
            "success": False,
            "error_type": "Missing Input",
            "errors": ["No JSON content provided in request."]
        }), 400

    content_str = req_data["json_content"].strip()
    if not content_str:
        return jsonify({
            "success": False,
            "error_type": "Empty Input",
            "errors": ["The JSON content cannot be empty."]
        }), 400

    # 1. Parse JSON Syntax
    try:
        parsed_data = json.loads(content_str)
    except json.JSONDecodeError as e:
        return jsonify({
            "success": False,
            "error_type": "JSON Syntax Error",
            "errors": [f"Syntax error at line {e.lineno}, column {e.colno}: {e.msg}"]
        }), 400

    # 2. Validate Schema
    is_valid, errors = validate_pollution_report_json(parsed_data)
    if not is_valid:
        return jsonify({
            "success": False,
            "error_type": "Schema Validation Error",
            "errors": errors
        }), 400

    # 3. Generate Report
    try:
        timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_token = uuid.uuid4().hex[:8]
        filename = f"Pollution_Load_Report_{timestamp_str}_{unique_token}.docx"
        output_file_path = os.path.join(OUTPUT_DIR, filename)

        generate_report_from_json(parsed_data, output_file_path, validate=False)
        logger.info(f"Report generated successfully: {output_file_path}")

        return jsonify({
            "success": True,
            "filename": filename,
            "download_url": f"/download/{filename}"
        }), 200
    except Exception as e:
        logger.error(f"Error during report generation: {str(e)}", exc_info=True)
        return jsonify({
            "success": False,
            "error_type": "Generation Error",
            "errors": ["An unexpected error occurred while generating the document. Please verify the input values."]
        }), 500

@app.route('/download/<filename>', methods=['GET'])
def download_file(filename):
    """Safely serves generated DOCX files."""
    # Prevent directory traversal
    clean_filename = os.path.basename(filename)
    file_path = os.path.join(OUTPUT_DIR, clean_filename)
    if not os.path.exists(file_path):
        abort(404)
    return send_from_directory(OUTPUT_DIR, clean_filename, as_attachment=True)

if __name__ == '__main__':
    # Default port 5000, debug false for stability
    port = int(os.environ.get("PORT", 5000))
    app.run(host='127.0.0.1', port=port, debug=False)
