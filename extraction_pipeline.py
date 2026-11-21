"""
Node-Based AI Extraction and Mapping Pipeline (Full Multi-Node LLM Chain)
Strictly adheres to:
- Node 1: Input Ingestion (Pure Python)
- Node 2: Data Extraction (LLM with local fallback)
- Node 2B: Classification (LLM with local fallback)
- Node 3: JSON Mapping (LLM with local fallback)
- Node 3B: Ambiguity & Conflict Audit (LLM with local fallback)
- Node 4: Deterministic Validation (Pure Python - deterministic_validator.py)
- Node 5: Report Generation (Pure Python - report_generator.py + doc_forge)
"""

import os
import re
import json
import logging
from typing import Dict, Any, List, Optional
from llm_client import LLMClient

logger = logging.getLogger("ExtractionPipeline")

class ExtractionPipeline:
    def __init__(self, prompts_dir: Optional[str] = None, llm_client: Optional[LLMClient] = None):
        base_dir = os.path.dirname(os.path.abspath(__file__))
        self.prompts_dir = prompts_dir or os.path.join(base_dir, "prompts")
        self.prompts = self._load_prompts()
        self.llm_client = llm_client or LLMClient()

    def _load_prompts(self) -> Dict[str, str]:
        prompts = {}
        files = {
            "node2_extract": "node2_extraction_prompt.txt",
            "node2b_classify": "node2b_classification_prompt.txt",
            "node3_map": "node3_mapping_prompt.txt",
            "node3b_audit": "node3b_ambiguity_prompt.txt"
        }
        for key, fname in files.items():
            fpath = os.path.join(self.prompts_dir, fname)
            if os.path.exists(fpath):
                with open(fpath, 'r', encoding='utf-8') as f:
                    prompts[key] = f.read()
            else:
                prompts[key] = ""
        return prompts

    # =========================================================================
    # Node 1: Input Ingestion (Pure Python - No LLM)
    # =========================================================================
    def ingest_input(self, raw_text: str, source_id: str = "user_input") -> Dict[str, Any]:
        """Ingests raw text input, stores it, and assigns a unique trace ID."""
        logger.info(f"Node 1 [Python]: Ingesting input (source_id='{source_id}', {len(raw_text)} chars).")
        return {
            "source_id": source_id,
            "raw_text": raw_text.strip(),
            "character_count": len(raw_text)
        }

    # =========================================================================
    # Node 2: Data Extraction (LLM Used)
    # =========================================================================
    def extract_information(self, source_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Node 2 [LLM]: Reads unstructured text and extracts values, units,
        pollution sources, and other relevant details verbatim.
        """
        raw_text = source_data.get("raw_text", "")

        # Try LLM Call
        if self.llm_client and self.llm_client.is_available:
            logger.info("Node 2 [LLM]: Executing prompt-driven data extraction via LLM...")
            system_p = self.prompts.get("node2_extract", "Extract pollution entities verbatim into JSON.")
            user_p = f"Please extract all pollution load streams and parameters verbatim from this text:\n\n{raw_text}"
            response = self.llm_client.complete(prompt=user_p, system_prompt=system_p)
            if response:
                try:
                    parsed = json.loads(response)
                    if "extracted_streams" in parsed or isinstance(parsed, list):
                        streams = parsed if isinstance(parsed, list) else parsed.get("extracted_streams", [])
                        logger.info(f"Node 2 [LLM]: Successfully extracted {len(streams)} raw stream candidate(s).")
                        return {"raw_extracted_streams": streams, "source_text": raw_text}
                except json.JSONDecodeError:
                    logger.warning("Node 2 [LLM]: Non-JSON response, using fallback.")

        # Local deterministic fallback
        logger.info("Node 2 [Fallback]: Running local regex/pattern extractor...")
        streams = self._fallback_node2_extraction(raw_text)
        return {"raw_extracted_streams": streams, "source_text": raw_text}

    # =========================================================================
    # Node 2B: Classification (LLM Used)
    # =========================================================================
    def classify_streams(self, node2_output: Dict[str, Any]) -> Dict[str, Any]:
        """
        Node 2B [LLM]: Categorizes extracted data into:
        - Process (Wastewater product)
        - Utility (Boiler, Cooling, Washing, etc.)
        - Air Emission Stack
        - Hazardous Waste - From Process
        - Hazardous Waste - From ETP
        - Auxiliary Waste
        """
        raw_streams = node2_output.get("raw_extracted_streams", [])

        # Try LLM Call
        if self.llm_client and self.llm_client.is_available and raw_streams:
            logger.info("Node 2B [LLM]: Categorizing extracted streams via LLM...")
            system_p = self.prompts.get("node2b_classify", "Classify environmental streams into standard categories.")
            user_p = (
                f"Classify these extracted pollution streams into standard categories "
                f"('wastewater_product', 'wastewater_utility', 'air_emission', 'hw_process', 'hw_etp', 'auxiliary'):\n\n"
                f"{json.dumps(raw_streams, indent=2)}"
            )
            response = self.llm_client.complete(prompt=user_p, system_prompt=system_p)
            if response:
                try:
                    parsed = json.loads(response)
                    classified = parsed.get("classified_streams") or (parsed if isinstance(parsed, list) else None)
                    if classified:
                        logger.info(f"Node 2B [LLM]: Successfully categorized {len(classified)} stream(s).")
                        return {"classified_streams": classified, "source_text": node2_output.get("source_text", "")}
                except json.JSONDecodeError:
                    logger.warning("Node 2B [LLM]: Non-JSON response, using fallback.")

        # Local deterministic classification fallback
        logger.info("Node 2B [Fallback]: Running local stream categorizer...")
        classified = self._fallback_node2b_classification(raw_streams)
        return {"classified_streams": classified, "source_text": node2_output.get("source_text", "")}

    # =========================================================================
    # Node 3: JSON Mapping (LLM Used)
    # =========================================================================
    def map_to_target_schema(self, node2b_output: Dict[str, Any], title: str = "POLLUTION LOAD ESTIMATION") -> Dict[str, Any]:
        """
        Node 3 [LLM]: Structures categorized information into the standard JSON format and schema.
        Preserves _source_trace metadata for auditability.
        """
        classified_streams = node2b_output.get("classified_streams", [])

        # Try LLM Call
        if self.llm_client and self.llm_client.is_available and classified_streams:
            logger.info("Node 3 [LLM]: Mapping categorized records into target JSON schema via LLM...")
            system_p = self.prompts.get("node3_map", "Map categorized environmental records into the target JSON schema.")
            user_p = (
                f"Map these classified streams into the target JSON report schema with title '{title}'. "
                f"Retain source context as '_source_trace' in every record:\n\n"
                f"{json.dumps(classified_streams, indent=2)}"
            )
            response = self.llm_client.complete(prompt=user_p, system_prompt=system_p)
            if response:
                try:
                    parsed = json.loads(response)
                    if "wastewater_load" in parsed or "air_pollution_load" in parsed or "hazardous_waste_load" in parsed:
                        logger.info("Node 3 [LLM]: Successfully mapped data into canonical schema.")
                        return parsed
                except json.JSONDecodeError:
                    logger.warning("Node 3 [LLM]: Non-JSON response, using fallback.")

        # Local deterministic mapping fallback
        logger.info("Node 3 [Fallback]: Running local schema assembler...")
        return self._fallback_node3_mapping(classified_streams, title)

    # =========================================================================
    # Node 3B: Ambiguity & Conflict Audit (LLM Used)
    # =========================================================================
    def audit_ambiguities_and_conflicts(self, mapped_json: Dict[str, Any], source_text: str = "") -> Dict[str, Any]:
        """
        Node 3B [LLM]: Finds missing information, unclear values, and contradictions
        between different sources or sections.
        """
        # Try LLM Call
        if self.llm_client and self.llm_client.is_available:
            logger.info("Node 3B [LLM]: Auditing data for ambiguities and conflicting values via LLM...")
            system_p = self.prompts.get("node3b_audit", "Audit environmental data for ambiguities, discrepancies and conflicts.")
            user_p = (
                f"Audit the following mapped pollution data against the original source text.\n\n"
                f"ORIGINAL SOURCE TEXT:\n{source_text}\n\n"
                f"MAPPED DATA JSON:\n{json.dumps(mapped_json, indent=2)}"
            )
            response = self.llm_client.complete(prompt=user_p, system_prompt=system_p)
            if response:
                try:
                    parsed = json.loads(response)
                    logger.info("Node 3B [LLM]: Ambiguity audit completed.")
                    return parsed
                except json.JSONDecodeError:
                    pass

        # Local deterministic check
        logger.info("Node 3B [Fallback]: Running local ambiguity and conflict check...")
        discrepancies = []
        ww = mapped_json.get("wastewater_load", {})
        for idx, p in enumerate(ww.get("products", [])):
            if p.get("production_mt_per_month") and not p.get("ww_generation_kl_per_day"):
                discrepancies.append({
                    "field_path": f"wastewater_load.products[{idx}].ww_generation_kl_per_day",
                    "issue_type": "MISSING_CRITICAL",
                    "description": f"Product '{p.get('name')}' has production specified but no wastewater generation stated."
                })
        return {"audit_findings": discrepancies, "discrepancies_count": len(discrepancies)}

    # =========================================================================
    # End-to-End Orchestrator for Nodes 1 -> 2 -> 2B -> 3 -> 3B
    # =========================================================================
    def process_raw_input(self, raw_text: str, source_id: str = "user_input", title: str = "POLLUTION LOAD ESTIMATION") -> Dict[str, Any]:
        """
        Executes the full pipeline:
        Node 1 (Python) -> Node 2 (LLM) -> Node 2B (LLM) -> Node 3 (LLM) -> Node 3B (LLM)
        """
        # Node 1: Ingest
        node1_out = self.ingest_input(raw_text, source_id=source_id)

        # Node 2: Extract
        node2_out = self.extract_information(node1_out)

        # Node 2B: Classify
        node2b_out = self.classify_streams(node2_out)

        # Node 3: Map
        node3_out = self.map_to_target_schema(node2b_out, title=title)

        # Node 3B: Audit
        node3b_out = self.audit_ambiguities_and_conflicts(node3_out, source_text=raw_text)

        return {
            "mapped_document": node3_out,
            "audit_report": node3b_out,
            "raw_extraction": node2_out,
            "classification": node2b_out
        }

    # =========================================================================
    # Local Deterministic Fallbacks (Guarantees system never fails if offline)
    # =========================================================================
    def _fallback_node2_extraction(self, raw_text: str) -> List[Dict[str, Any]]:
        streams = []
        lines = [line.strip() for line in raw_text.splitlines() if line.strip()]
        for line in lines:
            streams.append({
                "raw_text_line": line,
                "detected_numbers": re.findall(r'[\d\.]+', line),
                "source_text": line
            })
        return streams

    def _fallback_node2b_classification(self, raw_streams: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        classified = []
        for s in raw_streams:
            line = s.get("source_text") or s.get("raw_text_line", "")
            
            # Wastewater product
            if re.search(r'(?:product|dyes?|chemical|manufacturing|intermediate)', line, re.I) and re.search(r'\d+', line):
                prod_match = re.search(r'([A-Za-z0-9\s\-]+?)\s*:\s*(?:production\s*)?([\d\.]+)\s*MT(?:/Month)?', line, re.I)
                flow_match = re.search(r'(?:ww|wastewater|flow|generation)\s*[:=]?\s*([\d\.]+)\s*(?:KL/Day|KLD)', line, re.I)
                load_match = re.search(r'(?:load|pollution)\s*[:=]?\s*([\d\.]+)\s*(?:KG/Day|Kg/d)', line, re.I)
                name = prod_match.group(1).strip() if prod_match else line.split(":")[0].strip()
                classified.append({
                    "stream_type": "wastewater_product",
                    "data": {
                        "name": name,
                        "production_mt_per_month": float(prod_match.group(2)) if prod_match else None,
                        "ww_generation_kl_per_day": float(flow_match.group(1)) if flow_match else None,
                        "pollution_load_kg_per_day": float(load_match.group(1)) if load_match else None
                    },
                    "source_text": line
                })

            # Utility
            elif re.search(r'(?:boiler|cooling|washing|scrubber|utility)', line, re.I) and re.search(r'\d+', line):
                u_flow = re.search(r'([\d\.]+)\s*(?:KL/Day|KLD)', line, re.I)
                u_load = re.search(r'([\d\.]+)\s*(?:KG/Day|Kg/d)', line, re.I)
                name = line.split(":")[0].strip()
                classified.append({
                    "stream_type": "wastewater_utility",
                    "data": {
                        "name": name,
                        "ww_generation_kl_per_day": float(u_flow.group(1)) if u_flow else None,
                        "pollution_load_kg_per_day": float(u_load.group(1)) if u_load else None
                    },
                    "source_text": line
                })

            # Air stack
            elif re.search(r'(?:stack|vent|boiler|heater|dg set|kiln|furnace)', line, re.I) and re.search(r'(?:pm|so2|nox|height|flow)', line, re.I):
                h_match = re.search(r'height\s*[:=]?\s*([\d\.]+)\s*m', line, re.I)
                hrs_match = re.search(r'(\d+)\s*(?:hrs|hours)', line, re.I)
                pm_match = re.search(r'pm\s*[:=]?\s*([\d\.]+)', line, re.I)
                so2_match = re.search(r'so2\s*[:=]?\s*([\d\.]+)', line, re.I)
                nox_match = re.search(r'nox\s*[:=]?\s*([\d\.]+)', line, re.I)

                pollutants = []
                if pm_match:
                    pollutants.append({"pollutant_name": "PM", "emission_mg_per_nm3": float(pm_match.group(1))})
                if so2_match:
                    pollutants.append({"pollutant_name": "SO2", "emission_mg_per_nm3": float(so2_match.group(1))})
                if nox_match:
                    pollutants.append({"pollutant_name": "NOx", "emission_mg_per_nm3": float(nox_match.group(1))})

                classified.append({
                    "stream_type": "air_emission",
                    "data": {
                        "source_name": line.split(":")[0].strip(),
                        "stack_height_m": float(h_match.group(1)) if h_match else None,
                        "working_hours": int(hrs_match.group(1)) if hrs_match else None,
                        "pollutants": pollutants
                    },
                    "source_text": line
                })

            # Hazardous waste
            elif re.search(r'(?:hazardous|process waste|etp sludge|spent oil|sch\.?i)', line, re.I):
                qty_match = re.search(r'([\d\.]+)\s*(?:MT/Annum|MT/Year|TPA)', line, re.I)
                sch_match = re.search(r'(SCH\.[I|V]+(?:\s*/\s*[\d\.]+)?|\d+\.\d+)', line, re.I)
                is_etp = bool(re.search(r'etp|sludge', line, re.I))
                classified.append({
                    "stream_type": "hw_etp" if is_etp else "hw_process",
                    "data": {
                        "hazardous_waste_name": line.split(":")[0].strip(),
                        "category_schedule": sch_match.group(1) if sch_match else None,
                        "qty_hw_mt_per_annum": float(qty_match.group(1)) if qty_match else None
                    },
                    "source_text": line
                })

        return classified

    def _fallback_node3_mapping(self, classified_streams: List[Dict[str, Any]], title: str) -> Dict[str, Any]:
        products = []
        utilities = []
        air_sources = []
        hw_process_records = []
        hw_etp_records = []

        prod_sr = 1
        util_sr = 1
        air_sr = 1
        hw_p_sr = 1
        hw_e_sr = 1

        for s in classified_streams:
            stype = s.get("stream_type")
            d = s.get("data", {})
            trace = s.get("source_text")

            if stype == "wastewater_product":
                products.append({
                    "sr_no": f"{prod_sr}.",
                    "name": d.get("name"),
                    "production_mt_per_month": d.get("production_mt_per_month"),
                    "ww_generation_kl_per_mt": d.get("ww_generation_kl_per_mt"),
                    "ww_generation_kl_per_day": d.get("ww_generation_kl_per_day"),
                    "total_hardness_mg_per_l": d.get("total_hardness_mg_per_l"),
                    "pollution_load_kg_per_day": d.get("pollution_load_kg_per_day"),
                    "_source_trace": trace
                })
                prod_sr += 1

            elif stype == "wastewater_utility":
                utilities.append({
                    "sr_no": f"{prod_sr}.",
                    "name": d.get("name"),
                    "production_mt_per_month": "--",
                    "ww_generation_kl_per_mt": "--",
                    "ww_generation_kl_per_day": d.get("ww_generation_kl_per_day"),
                    "total_hardness_mg_per_l": d.get("total_hardness_mg_per_l"),
                    "pollution_load_kg_per_day": d.get("pollution_load_kg_per_day"),
                    "_source_trace": trace
                })
                prod_sr += 1

            elif stype == "air_emission":
                air_sources.append({
                    "sr_no": f"{air_sr}",
                    "source_name": d.get("source_name"),
                    "stack_height_m": d.get("stack_height_m"),
                    "working_hours": d.get("working_hours"),
                    "apcm": d.get("apcm", "Adequate Stack Height"),
                    "flow_rate_m3_per_sec": d.get("flow_rate_m3_per_sec"),
                    "pollutants": d.get("pollutants", []),
                    "_source_trace": trace
                })
                air_sr += 1

            elif stype == "hw_process":
                hw_process_records.append({
                    "sr_no": f"{hw_p_sr}",
                    "product": d.get("product", "Process Stream"),
                    "production_mt_per_month": d.get("production_mt_per_month"),
                    "hazardous_waste_name": d.get("hazardous_waste_name"),
                    "category_schedule": d.get("category_schedule"),
                    "qty_hw_mt_per_mt": d.get("qty_hw_mt_per_mt"),
                    "qty_hw_mt_per_annum": d.get("qty_hw_mt_per_annum"),
                    "_source_trace": trace
                })
                hw_p_sr += 1

            elif stype == "hw_etp":
                hw_etp_records.append({
                    "sr_no": f"{hw_e_sr}",
                    "treatment_name": d.get("treatment_name", "ETP"),
                    "hazardous_waste_name": d.get("hazardous_waste_name", "ETP Sludge"),
                    "category_schedule": d.get("category_schedule", "SCH.I/35.3"),
                    "wastewater_qty_kld": d.get("wastewater_qty_kld"),
                    "sludge_qty_mt_per_day": d.get("sludge_qty_mt_per_day"),
                    "sludge_qty_mt_per_kl": d.get("sludge_qty_mt_per_kl"),
                    "sludge_qty_mt_per_year": d.get("sludge_qty_mt_per_year"),
                    "_source_trace": trace
                })
                hw_e_sr += 1

        # Compute Grand Total deterministically for wastewater load
        ww_total_flow = 0.0
        ww_total_load = 0.0
        has_ww_flow = False
        has_ww_load = False

        for item in products + utilities:
            f_val = item.get("ww_generation_kl_per_day")
            if f_val is not None and str(f_val).strip() not in ["", "--", "None"]:
                try:
                    ww_total_flow += float(str(f_val).strip())
                    has_ww_flow = True
                except ValueError:
                    pass

            l_val = item.get("pollution_load_kg_per_day")
            if l_val is not None and str(l_val).strip() not in ["", "--", "None"]:
                try:
                    ww_total_load += float(str(l_val).strip())
                    has_ww_load = True
                except ValueError:
                    pass

        grand_total = None
        if has_ww_flow or has_ww_load:
            grand_total = {
                "ww_generation_kl_per_mt": "--",
                "ww_generation_kl_per_day": round(ww_total_flow, 2) if has_ww_flow else "--",
                "total_hardness_mg_per_l": "--",
                "pollution_load_kg_per_day": round(ww_total_load, 2) if has_ww_load else "--"
            }

        return {
            "report_title": title,
            "report_description": "The pollution load for water, Air and Hazardous waste is estimated considering worst-case scenario.",
            "wastewater_load": {
                "applicable": bool(products or utilities),
                "heading": "Waste water pollution Load:",
                "products": products,
                "utilities": utilities,
                "grand_total": grand_total
            },
            "air_pollution_load": {
                "applicable": bool(air_sources),
                "heading": "Air Pollution Load:",
                "subheading": "Qualitative:",
                "sources": air_sources
            },
            "hazardous_waste_load": {
                "applicable": bool(hw_process_records or hw_etp_records),
                "heading": "Hazardous waste Pollution Load:",
                "subsections": [
                    {
                        "type": "process",
                        "title": "1.  From Process:",
                        "applicable": bool(hw_process_records),
                        "records": hw_process_records
                    },
                    {
                        "type": "etp",
                        "title": "2.  Hazardous waste from ETP",
                        "applicable": bool(hw_etp_records),
                        "records": hw_etp_records
                    }
                ]
            }
        }
