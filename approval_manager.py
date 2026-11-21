"""
Human Approval, Correction and Traceability Audit Manager.
Tracks user approval, corrections, revalidation passes, and audit trails.
"""

import os
import json
from datetime import datetime
from typing import Dict, Any, List, Optional
from deterministic_validator import DeterministicValidator, STATUS_VALID, STATUS_WARNING

class ApprovalManager:
    def __init__(self, audit_log_dir: Optional[str] = None):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.audit_log_dir = audit_log_dir or os.path.join(base_dir, "audit_logs")
        os.makedirs(self.audit_log_dir, exist_ok=True)
        self.validator = DeterministicValidator()

    def process_review(self, doc_data: Dict[str, Any], reviewer: str, comments: str = "") -> Dict[str, Any]:
        """Runs deterministic validation and evaluates if document is ready for human approval."""
        val_report = self.validator.validate(doc_data)
        status = val_report["overall_status"]

        # Only VALID or reviewed WARNING can be approved
        can_approve = status in [STATUS_VALID, STATUS_WARNING]

        return {
            "can_approve": can_approve,
            "overall_status": status,
            "validation_report": val_report,
            "reviewer": reviewer,
            "timestamp": datetime.now().isoformat()
        }

    def record_correction_and_revalidate(self, original_data: Dict[str, Any], 
                                         corrected_data: Dict[str, Any], 
                                         reviewer: str, 
                                         reason: str) -> Dict[str, Any]:
        """
        Records human edits with diff tracing and performs re-validation.
        """
        val_report = self.validator.validate(corrected_data)
        
        audit_entry = {
            "timestamp": datetime.now().isoformat(),
            "reviewer": reviewer,
            "reason": reason,
            "original_snapshot": original_data,
            "corrected_snapshot": corrected_data,
            "post_correction_status": val_report["overall_status"],
            "validation_report": val_report
        }

        # Save audit log
        audit_filename = f"audit_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        audit_path = os.path.join(self.audit_log_dir, audit_filename)
        with open(audit_path, 'w', encoding='utf-8') as f:
            json.dump(audit_entry, f, indent=2)

        return {
            "success": True,
            "audit_file": audit_path,
            "validation_report": val_report,
            "can_approve": val_report["overall_status"] in [STATUS_VALID, STATUS_WARNING]
        }

    def export_approved_json(self, approved_data: Dict[str, Any], output_path: str, approver: str) -> str:
        """
        Strips internal trace metadata to produce clean JSON compatible with report_generator.py,
        while embedding approved metadata.
        """
        clean_data = self._clean_internal_metadata(approved_data)
        clean_data["_approval_metadata"] = {
            "approved_by": approver,
            "approval_timestamp": datetime.now().isoformat(),
            "status": "APPROVED"
        }
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(clean_data, f, indent=2)
        return os.path.abspath(output_path)

    def _clean_internal_metadata(self, obj: Any) -> Any:
        if isinstance(obj, dict):
            return {k: self._clean_internal_metadata(v) for k, v in obj.items() if not k.startswith("_source")}
        elif isinstance(obj, list):
            return [self._clean_internal_metadata(item) for item in obj]
        return obj
