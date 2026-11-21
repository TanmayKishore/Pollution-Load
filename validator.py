"""
JSON Validator for Pollution Load Estimation Reports.
Validates syntax, structure, types, and schemas, providing detailed human-readable error messages.
"""

from typing import List, Dict, Any, Tuple

class ValidationError(Exception):
    def __init__(self, message: str, path: str = ""):
        super().__init__(f"Validation Error at '{path}': {message}" if path else f"Validation Error: {message}")
        self.message = message
        self.path = path


def validate_pollution_report_json(data: Any) -> Tuple[bool, List[str]]:
    """
    Validates the pollution report JSON data structure.
    Returns (is_valid, list_of_error_messages).
    """
    errors: List[str] = []

    if not isinstance(data, dict):
        return False, ["Root JSON must be an object (dictionary)."]

    # Optional root fields: report_title, report_description
    if "report_title" in data and not isinstance(data["report_title"], str):
        errors.append("Field 'report_title' must be a string.")

    if "report_description" in data and not isinstance(data["report_description"], str):
        errors.append("Field 'report_description' must be a string.")

    # 1. Validate wastewater_load
    if "wastewater_load" in data:
        ww = data["wastewater_load"]
        if not isinstance(ww, dict):
            errors.append("Section 'wastewater_load' must be an object.")
        else:
            if "applicable" in ww and not isinstance(ww["applicable"], bool):
                errors.append("'wastewater_load.applicable' must be a boolean.")
            if "heading" in ww and not isinstance(ww["heading"], str):
                errors.append("'wastewater_load.heading' must be a string.")

            if "products" in ww:
                if not isinstance(ww["products"], list):
                    errors.append("'wastewater_load.products' must be an array of objects.")
                else:
                    for i, p in enumerate(ww["products"]):
                        if not isinstance(p, dict):
                            errors.append(f"'wastewater_load.products[{i}]' must be an object.")

            if "utilities" in ww:
                if not isinstance(ww["utilities"], list):
                    errors.append("'wastewater_load.utilities' must be an array of objects.")
                else:
                    for i, u in enumerate(ww["utilities"]):
                        if not isinstance(u, dict):
                            errors.append(f"'wastewater_load.utilities[{i}]' must be an object.")

            if "grand_total" in ww and ww["grand_total"] is not None:
                if not isinstance(ww["grand_total"], dict):
                    errors.append("'wastewater_load.grand_total' must be an object (or null).")

    # 2. Validate air_pollution_load
    if "air_pollution_load" in data:
        air = data["air_pollution_load"]
        if not isinstance(air, dict):
            errors.append("Section 'air_pollution_load' must be an object.")
        else:
            if "applicable" in air and not isinstance(air["applicable"], bool):
                errors.append("'air_pollution_load.applicable' must be a boolean.")
            if "heading" in air and not isinstance(air["heading"], str):
                errors.append("'air_pollution_load.heading' must be a string.")
            if "subheading" in air and not isinstance(air["subheading"], str):
                errors.append("'air_pollution_load.subheading' must be a string.")

            if "sources" in air:
                if not isinstance(air["sources"], list):
                    errors.append("'air_pollution_load.sources' must be an array of objects.")
                else:
                    for i, s in enumerate(air["sources"]):
                        if not isinstance(s, dict):
                            errors.append(f"'air_pollution_load.sources[{i}]' must be an object.")
                        else:
                            if "pollutants" in s:
                                if not isinstance(s["pollutants"], list):
                                    errors.append(f"'air_pollution_load.sources[{i}].pollutants' must be an array.")
                                else:
                                    for j, p in enumerate(s["pollutants"]):
                                        if not isinstance(p, dict):
                                            errors.append(f"'air_pollution_load.sources[{i}].pollutants[{j}]' must be an object.")

    # 3. Validate hazardous_waste_load
    if "hazardous_waste_load" in data:
        hw = data["hazardous_waste_load"]
        if not isinstance(hw, dict):
            errors.append("Section 'hazardous_waste_load' must be an object.")
        else:
            if "applicable" in hw and not isinstance(hw["applicable"], bool):
                errors.append("'hazardous_waste_load.applicable' must be a boolean.")
            if "heading" in hw and not isinstance(hw["heading"], str):
                errors.append("'hazardous_waste_load.heading' must be a string.")

            if "subsections" in hw:
                if not isinstance(hw["subsections"], list):
                    errors.append("'hazardous_waste_load.subsections' must be an array of objects.")
                else:
                    for i, sub in enumerate(hw["subsections"]):
                        if not isinstance(sub, dict):
                            errors.append(f"'hazardous_waste_load.subsections[{i}]' must be an object.")
                            continue
                        sub_type = sub.get("type", "process")
                        if sub_type not in ["process", "etp", "custom"]:
                            errors.append(f"'hazardous_waste_load.subsections[{i}].type' must be 'process', 'etp', or 'custom'. Got '{sub_type}'.")

                        if "records" in sub and not isinstance(sub["records"], list):
                            errors.append(f"'hazardous_waste_load.subsections[{i}].records' must be an array.")

                        if sub_type == "custom":
                            cols = sub.get("columns")
                            if not isinstance(cols, list) or len(cols) == 0:
                                errors.append(f"Custom subsection 'hazardous_waste_load.subsections[{i}]' must have a non-empty 'columns' array.")
                            else:
                                for c_idx, col in enumerate(cols):
                                    if not isinstance(col, dict) or "id" not in col or "title" not in col:
                                        errors.append(f"'hazardous_waste_load.subsections[{i}].columns[{c_idx}]' must be an object containing 'id' and 'title'.")

    # 4. Validate additional_sections
    if "additional_sections" in data:
        if not isinstance(data["additional_sections"], list):
            errors.append("Field 'additional_sections' must be an array.")
        else:
            for i, sec in enumerate(data["additional_sections"]):
                if not isinstance(sec, dict):
                    errors.append(f"'additional_sections[{i}]' must be an object.")
                else:
                    cols = sec.get("columns")
                    if not isinstance(cols, list) or len(cols) == 0:
                        errors.append(f"'additional_sections[{i}]' must define a non-empty 'columns' list.")
                    if "records" in sec and not isinstance(sec["records"], list):
                        errors.append(f"'additional_sections[{i}].records' must be an array.")

    return (len(errors) == 0, errors)
