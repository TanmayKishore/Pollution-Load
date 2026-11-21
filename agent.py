"""
PollutionLoadAgent - Headless Agent for EIA Pollution Load Estimation.
Accepts raw text or structured JSON, executes the node-based pipeline:
- Node 1: Input Ingestion (Pure Python)
- Node 2: Data Extraction (LLM)
- Node 2B: Classification (LLM)
- Node 3: JSON Mapping (LLM)
- Node 3B: Ambiguity & Conflict Audit (LLM)
- Node 4: Deterministic Validation (Pure Python)
- Node 5: Report Generation (Pure Python - doc_forge)
"""

import os
import sys
import json
import logging
from typing import Dict, Any, Optional, Union

from extraction_pipeline import ExtractionPipeline
from deterministic_validator import (
    DeterministicValidator,
    STATUS_VALID,
    STATUS_INVALID,
    STATUS_WARNING,
    STATUS_UNVERIFIABLE,
    STATUS_MISSING,
)
from approval_manager import ApprovalManager
from report_generator import generate_report_from_json
from llm_client import LLMClient

# Configure clean CLI / library logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("PollutionLoadAgent")


class PollutionLoadAgent:
    """
    Autonomous EIA Pollution Load Report Agent.
    """

    def __init__(self, rules_path: Optional[str] = None, llm_client: Optional[LLMClient] = None):
        self.base_dir = os.path.dirname(os.path.abspath(__file__))
        self.llm_client = llm_client or LLMClient()
        self.pipeline = ExtractionPipeline(llm_client=self.llm_client)
        self.validator = DeterministicValidator(rules_path=rules_path)
        self.approval = ApprovalManager()

    def run(
        self,
        input_data: Union[str, Dict[str, Any]],
        output_docx: Optional[str] = None,
        auto_approve_warnings: bool = True,
        reviewer_name: str = "EIA Autonomous Agent",
    ) -> Dict[str, Any]:
        """
        Executes the complete Agent pipeline:
        1. Node 1: Ingest input (assign source ID).
        2. Node 2, 2B, 3, 3B: LLM Multi-Node chain for Extraction, Classification, Mapping & Audit.
        3. Node 4: Deterministic Validation Engine (Pure Python against validation_rules.json).
        4. Gatekeeping & Approval.
        5. Node 5: Compile to DOCX using doc_forge (Pure Python).
        """
        logger.info("Starting Pollution Load Agent pipeline execution...")

        # Normalize input
        raw_or_json = self._normalize_input(input_data)
        audit_findings = []

        if isinstance(raw_or_json, str):
            # Unstructured text: run complete Node 1 -> 2 -> 2B -> 3 -> 3B chain
            logger.info("Executing Node 1-3B Pipeline (Ingestion -> LLM Extraction -> LLM Classification -> LLM Mapping -> LLM Audit)...")
            pipe_result = self.pipeline.process_raw_input(raw_or_json, source_id="agent_input")
            mapped_data = pipe_result["mapped_document"]
            audit_findings = pipe_result.get("audit_report", {}).get("audit_findings", [])
        elif isinstance(raw_or_json, dict):
            # Structured JSON provided: run Node 3B audit on it
            logger.info("Processing structured JSON input. Running Node 3B audit...")
            mapped_data = raw_or_json
            audit_report = self.pipeline.audit_ambiguities_and_conflicts(mapped_data, source_text="Pre-structured JSON")
            audit_findings = audit_report.get("audit_findings", [])
        else:
            return {
                "success": False,
                "status": STATUS_INVALID,
                "errors": ["Input must be raw text, a JSON string, a dictionary, or a valid file path."],
            }

        # Step 3: Node 4 - Deterministic Validation Engine (Pure Python - No LLM)
        logger.info("Node 4 [Pure Python]: Executing Deterministic Validation against validation_rules.json...")
        val_report = self.validator.validate(mapped_data)
        overall_status = val_report["overall_status"]
        logger.info(f"Node 4 validation complete. Status: {overall_status} (Counts: {val_report['counts']})")

        # Step 4: Gatekeeping & Approval
        if overall_status == STATUS_INVALID:
            invalid_issues = [
                f"[{iss['category']}] {iss['path']}: {iss['message']}"
                for iss in val_report["issues"]
                if iss["status"] == STATUS_INVALID
            ]
            logger.error(f"Validation FAILED with {len(invalid_issues)} critical error(s). Halting generation.")
            return {
                "success": False,
                "status": STATUS_INVALID,
                "validation_report": val_report,
                "audit_findings": audit_findings,
                "errors": invalid_issues,
                "docx_path": None,
                "approved_json": None,
            }

        # Handle Warnings or Unverifiable items
        if overall_status in [STATUS_WARNING, STATUS_UNVERIFIABLE]:
            logger.warning(f"Validation returned {overall_status}. auto_approve_warnings={auto_approve_warnings}")
            if not auto_approve_warnings:
                return {
                    "success": False,
                    "status": overall_status,
                    "validation_report": val_report,
                    "audit_findings": audit_findings,
                    "message": "Human review required before report compilation.",
                    "docx_path": None,
                }

        # Step 5: Export Approved Clean JSON
        default_json_path = os.path.join(self.base_dir, "approved_output.json")
        approved_json_file = self.approval.export_approved_json(
            mapped_data, default_json_path, approver=reviewer_name
        )
        logger.info(f"Approved clean JSON saved to: {approved_json_file}")

        # Step 6: Node 5 - Report Generation (Pure Python + doc_forge)
        if not output_docx:
            output_docx = os.path.join(self.base_dir, "Pollution_Load_Report_Agent_Output.docx")
        output_docx = os.path.abspath(output_docx)

        logger.info(f"Node 5 [doc_forge]: Compiling DOCX report to: {output_docx}")
        generate_report_from_json(approved_json_file, output_docx, validate=False)
        logger.info("DOCX report compilation complete.")

        with open(approved_json_file, "r", encoding="utf-8") as f:
            final_approved_dict = json.load(f)

        return {
            "success": True,
            "status": overall_status,
            "validation_report": val_report,
            "audit_findings": audit_findings,
            "docx_path": output_docx,
            "approved_json": final_approved_dict,
            "approved_json_path": approved_json_file,
            "errors": [],
        }

    def _normalize_input(self, inp: Union[str, Dict[str, Any]]) -> Union[str, Dict[str, Any]]:
        """Resolves file paths, JSON strings, or raw text into normalized data."""
        if isinstance(inp, dict):
            return inp

        if isinstance(inp, str):
            if os.path.isfile(inp):
                with open(inp, "r", encoding="utf-8") as f:
                    content = f.read()
                try:
                    return json.loads(content)
                except json.JSONDecodeError:
                    return content

            trimmed = inp.strip()
            if trimmed.startswith("{") or trimmed.startswith("["):
                try:
                    return json.loads(trimmed)
                except json.JSONDecodeError:
                    pass

            return inp

        raise TypeError(f"Unsupported input type: {type(inp).__name__}")


# CLI Entry point
def main():
    import argparse

    parser = argparse.ArgumentParser(
        description="EIA Pollution Load Agent: Full Multi-Node LLM Chain & Deterministic Validator."
    )
    parser.add_argument("input", help="Path to input JSON file, raw text file, or raw text string.")
    parser.add_argument("-o", "--output", help="Path for output DOCX file (optional).", default=None)
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Strict mode: halt on warnings or unverifiable data (default: auto-approve warnings).",
    )
    parser.add_argument("--reviewer", help="Reviewer or agent signature name.", default="EIA Autonomous Agent")

    args = parser.parse_args()

    agent = PollutionLoadAgent()
    result = agent.run(
        input_data=args.input,
        output_docx=args.output,
        auto_approve_warnings=not args.strict,
        reviewer_name=args.reviewer,
    )

    if result["success"]:
        print("\n=======================================================")
        print("  POLLUTION LOAD AGENT: EXECUTION SUCCESSFUL")
        print("=======================================================")
        print(f"Status:          {result['status']}")
        print(f"Report File:     {result['docx_path']}")
        print(f"Approved JSON:   {result['approved_json_path']}")
        print(f"Issues Summary:  {result['validation_report']['counts']}")
        if result.get("audit_findings"):
            print(f"Audit Findings:  {len(result['audit_findings'])} issue(s) flagged by Node 3B")
        print("=======================================================\n")
        sys.exit(0)
    else:
        print("\n=======================================================")
        print("  POLLUTION LOAD AGENT: EXECUTION FAILED")
        print("=======================================================")
        print(f"Status:  {result['status']}")
        for err in result.get("errors", []):
            print(f"  - {err}")
        print("=======================================================\n")
        sys.exit(1)


if __name__ == "__main__":
    main()
