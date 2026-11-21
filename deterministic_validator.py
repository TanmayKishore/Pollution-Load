"""
Deterministic Validation Engine
Independently verifies extracted and mapped pollution load values using configurable rules.
Does not rely on AI models to evaluate correctness.
"""

import os
import re
import json
from typing import Dict, Any, List, Tuple, Optional

# Standard Status Enums
STATUS_VALID = "VALID"
STATUS_INVALID = "INVALID"
STATUS_WARNING = "WARNING"
STATUS_UNVERIFIABLE = "UNVERIFIABLE"
STATUS_MISSING = "MISSING"

class ValidationIssue:
    def __init__(self, category: str, status: str, path: str, message: str, 
                 value: Any = None, expected: Any = None, source_trace: Optional[str] = None):
        self.category = category  # STRUCTURAL, VALUE, UNIT, RANGE, LOGICAL, CROSS_FIELD, TRACEABILITY
        self.status = status      # VALID, INVALID, WARNING, UNVERIFIABLE, MISSING
        self.path = path
        self.message = message
        self.value = value
        self.expected = expected
        self.source_trace = source_trace

    def to_dict(self) -> Dict[str, Any]:
        return {
            "category": self.category,
            "status": self.status,
            "path": self.path,
            "message": self.message,
            "value": str(self.value) if self.value is not None else None,
            "expected": str(self.expected) if self.expected is not None else None,
            "source_trace": self.source_trace
        }

class DeterministicValidator:
    def __init__(self, rules_path: Optional[str] = None):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        default_rules = os.path.join(base_dir, "validation_rules.json")
        self.rules_path = rules_path or default_rules
        self.rules = self.load_rules(self.rules_path)

    def load_rules(self, path: str) -> Dict[str, Any]:
        if os.path.exists(path):
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}

    def reload_rules(self, path: Optional[str] = None):
        if path:
            self.rules_path = path
        self.rules = self.load_rules(self.rules_path)

    def validate(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Executes all validation categories on the provided document data.
        Returns a comprehensive report with counts and detailed issue records.
        """
        issues: List[ValidationIssue] = []

        if not isinstance(data, dict):
            issues.append(ValidationIssue(
                category="STRUCTURAL",
                status=STATUS_INVALID,
                path="root",
                message="Root input must be a dictionary object.",
                value=type(data).__name__,
                expected="dict"
            ))
            return self._summarize(issues)

        # 1. Structural & Field Type Validation
        self._validate_structure(data, issues)

        # 2. Section: Wastewater
        if "wastewater_load" in data and isinstance(data["wastewater_load"], dict):
            self._validate_wastewater(data["wastewater_load"], issues)

        # 3. Section: Air Pollution
        if "air_pollution_load" in data and isinstance(data["air_pollution_load"], dict):
            self._validate_air(data["air_pollution_load"], issues)

        # 4. Section: Hazardous Waste
        if "hazardous_waste_load" in data and isinstance(data["hazardous_waste_load"], dict):
            self._validate_hazardous_waste(data["hazardous_waste_load"], issues)

        return self._summarize(issues)

    def _summarize(self, issues: List[ValidationIssue]) -> Dict[str, Any]:
        has_invalid = any(i.status == STATUS_INVALID for i in issues)
        has_warning = any(i.status == STATUS_WARNING for i in issues)
        has_unverifiable = any(i.status == STATUS_UNVERIFIABLE for i in issues)
        has_missing = any(i.status == STATUS_MISSING for i in issues)

        if has_invalid:
            overall_status = STATUS_INVALID
        elif has_warning:
            overall_status = STATUS_WARNING
        elif has_unverifiable:
            overall_status = STATUS_UNVERIFIABLE
        elif has_missing:
            overall_status = STATUS_MISSING
        else:
            overall_status = STATUS_VALID

        return {
            "overall_status": overall_status,
            "counts": {
                STATUS_VALID: sum(1 for i in issues if i.status == STATUS_VALID),
                STATUS_INVALID: sum(1 for i in issues if i.status == STATUS_INVALID),
                STATUS_WARNING: sum(1 for i in issues if i.status == STATUS_WARNING),
                STATUS_UNVERIFIABLE: sum(1 for i in issues if i.status == STATUS_UNVERIFIABLE),
                STATUS_MISSING: sum(1 for i in issues if i.status == STATUS_MISSING)
            },
            "total_issues": len(issues),
            "issues": [i.to_dict() for i in issues]
        }

    def _parse_numeric(self, val: Any) -> Tuple[Optional[float], Optional[str]]:
        """Extracts float representation and detects ranges/inequalities."""
        if val is None:
            return None, "NONE"
        s = str(val).strip()
        if not s or s == "--":
            return None, "EMPTY"
        
        # Range e.g. "40.15 ~ 41" or "10 - 20"
        range_match = re.search(r'([\d\.]+)\s*(?:~|-)\s*([\d\.]+)', s)
        if range_match:
            try:
                v1, v2 = float(range_match.group(1)), float(range_match.group(2))
                return (v1 + v2) / 2.0, "RANGE"
            except ValueError:
                return None, "MALFORMED_RANGE"
                
        # Inequality e.g. "< 0.001", ">= 10"
        ineq_match = re.search(r'[<>]=?\s*([\d\.]+)', s)
        if ineq_match:
            try:
                return float(ineq_match.group(1)), "INEQUALITY"
            except ValueError:
                return None, "MALFORMED_INEQUALITY"

        # Direct number
        try:
            return float(s), "DIRECT"
        except ValueError:
            return None, "NON_NUMERIC"

    def _check_range(self, field_name: str, val: Any, path: str, issues: List[ValidationIssue]):
        ranges = self.rules.get("permissible_ranges", {})
        if field_name in ranges and val is not None:
            rule = ranges[field_name]
            num_val, num_type = self._parse_numeric(val)
            if num_type in ["MALFORMED_RANGE", "MALFORMED_INEQUALITY"]:
                issues.append(ValidationIssue(
                    category="VALUE",
                    status=STATUS_INVALID,
                    path=path,
                    message=f"Malformed numerical range or inequality expression: '{val}'",
                    value=val
                ))
            elif num_val is not None:
                r_min = rule.get("min")
                r_max = rule.get("max")
                if (r_min is not None and num_val < r_min) or (r_max is not None and num_val > r_max):
                    issues.append(ValidationIssue(
                        category="RANGE",
                        status=STATUS_WARNING,
                        path=path,
                        message=f"Value {val} falls outside configured permissible range [{r_min}, {r_max}]. {rule.get('description', '')}",
                        value=val,
                        expected=f"{r_min} to {r_max}"
                    ))
            elif num_type == "NON_NUMERIC":
                issues.append(ValidationIssue(
                    category="VALUE",
                    status=STATUS_INVALID,
                    path=path,
                    message=f"Expected numeric value, got non-numeric string: '{val}'",
                    value=val,
                    expected="numeric"
                ))

    def _check_traceability(self, record: Dict[str, Any], path: str, issues: List[ValidationIssue]):
        """Checks whether the record contains source traceability evidence."""
        trace = record.get("_source_trace")
        if not trace:
            issues.append(ValidationIssue(
                category="TRACEABILITY",
                status=STATUS_UNVERIFIABLE,
                path=path,
                message="Record has no linked source document snippet or traceability reference.",
                value=None
            ))

    def _validate_structure(self, data: Dict[str, Any], issues: List[ValidationIssue]):
        if "report_title" in data and not isinstance(data["report_title"], str):
            issues.append(ValidationIssue("STRUCTURAL", STATUS_INVALID, "report_title", "Must be a string.", data["report_title"], "string"))
        if "report_description" in data and not isinstance(data["report_description"], str):
            issues.append(ValidationIssue("STRUCTURAL", STATUS_INVALID, "report_description", "Must be a string.", data["report_description"], "string"))

    def _validate_wastewater(self, ww: Dict[str, Any], issues: List[ValidationIssue]):
        if not isinstance(ww.get("applicable", True), bool):
            issues.append(ValidationIssue("STRUCTURAL", STATUS_INVALID, "wastewater_load.applicable", "Must be a boolean.", ww.get("applicable"), "bool"))

        products = ww.get("products", [])
        seen_names = set()
        for idx, p in enumerate(products):
            path = f"wastewater_load.products[{idx}]"
            name = p.get("name")
            if not name:
                issues.append(ValidationIssue("STRUCTURAL", STATUS_MISSING, f"{path}.name", "Product name is missing.", None, "string"))
            elif name in seen_names:
                issues.append(ValidationIssue("LOGICAL", STATUS_WARNING, f"{path}.name", f"Duplicate product entry '{name}'.", name))
            else:
                seen_names.add(name)

            # Dependencies & ranges
            if p.get("production_mt_per_month") is not None and p.get("ww_generation_kl_per_day") is None:
                issues.append(ValidationIssue("LOGICAL", STATUS_WARNING, f"{path}.ww_generation_kl_per_day", "Product has production volume but daily wastewater flow is unstated.", None))

            self._check_range("ww_generation_kl_per_day", p.get("ww_generation_kl_per_day"), f"{path}.ww_generation_kl_per_day", issues)
            self._check_range("pollution_load_kg_per_day", p.get("pollution_load_kg_per_day"), f"{path}.pollution_load_kg_per_day", issues)
            self._check_traceability(p, path, issues)

        utilities = ww.get("utilities", [])
        seen_utils = set()
        for idx, u in enumerate(utilities):
            path = f"wastewater_load.utilities[{idx}]"
            name = u.get("name")
            if not name:
                issues.append(ValidationIssue("STRUCTURAL", STATUS_MISSING, f"{path}.name", "Utility name is missing.", None, "string"))
            elif name in seen_utils:
                issues.append(ValidationIssue("LOGICAL", STATUS_WARNING, f"{path}.name", f"Duplicate utility entry '{name}'.", name))
            else:
                seen_utils.add(name)

            self._check_range("ww_generation_kl_per_day", u.get("ww_generation_kl_per_day"), f"{path}.ww_generation_kl_per_day", issues)
            self._check_range("pollution_load_kg_per_day", u.get("pollution_load_kg_per_day"), f"{path}.pollution_load_kg_per_day", issues)
            self._check_traceability(u, path, issues)

    def _validate_air(self, air: Dict[str, Any], issues: List[ValidationIssue]):
        sources = air.get("sources", [])
        seen_stacks = set()
        for idx, s in enumerate(sources):
            path = f"air_pollution_load.sources[{idx}]"
            name = s.get("source_name")
            if not name:
                issues.append(ValidationIssue("STRUCTURAL", STATUS_MISSING, f"{path}.source_name", "Stack/source name is missing.", None, "string"))
            elif name in seen_stacks:
                issues.append(ValidationIssue("LOGICAL", STATUS_WARNING, f"{path}.source_name", f"Duplicate stack/source entry '{name}'.", name))
            else:
                seen_stacks.add(name)

            self._check_range("stack_height_m", s.get("stack_height_m"), f"{path}.stack_height_m", issues)
            self._check_range("working_hours", s.get("working_hours"), f"{path}.working_hours", issues)

            pollutants = s.get("pollutants", [])
            if not pollutants:
                issues.append(ValidationIssue("LOGICAL", STATUS_INVALID, f"{path}.pollutants", "Air source must have at least one pollutant defined.", None, "list"))
            else:
                seen_p = set()
                for p_idx, p in enumerate(pollutants):
                    p_path = f"{path}.pollutants[{p_idx}]"
                    p_name = p.get("pollutant_name")
                    if not p_name:
                        issues.append(ValidationIssue("STRUCTURAL", STATUS_MISSING, f"{p_path}.pollutant_name", "Pollutant name missing.", None, "string"))
                    elif p_name in seen_p:
                        issues.append(ValidationIssue("LOGICAL", STATUS_WARNING, f"{p_path}.pollutant_name", f"Duplicate pollutant '{p_name}' for stack '{name}'.", p_name))
                    else:
                        seen_p.add(p_name)
                    self._check_range("pollution_load_kg_per_day", p.get("emission_load_kg_per_day"), f"{p_path}.emission_load_kg_per_day", issues)

            self._check_traceability(s, path, issues)

    def _validate_hazardous_waste(self, hw: Dict[str, Any], issues: List[ValidationIssue]):
        subsections = hw.get("subsections", [])
        for s_idx, sub in enumerate(subsections):
            path = f"hazardous_waste_load.subsections[{s_idx}]"
            sub_type = sub.get("type")
            if sub_type not in ["process", "etp", "custom"]:
                issues.append(ValidationIssue("STRUCTURAL", STATUS_INVALID, f"{path}.type", f"Invalid subsection type '{sub_type}'. Must be process, etp, or custom.", sub_type))
            
            if sub_type == "custom":
                cols = sub.get("columns", [])
                if not cols:
                    issues.append(ValidationIssue("STRUCTURAL", STATUS_INVALID, f"{path}.columns", "Custom subsection must define columns.", None, "list"))

            records = sub.get("records", [])
            for r_idx, r in enumerate(records):
                r_path = f"{path}.records[{r_idx}]"
                self._check_traceability(r, r_path, issues)
