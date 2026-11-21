import json
import os
from report_generator import generate_report_from_json

# ==========================================
# TEST 2: Missing / Not Applicable Sections
# ==========================================
test2_data = {
    "report_title": "POLLUTION LOAD ESTIMATION",
    "report_description": "The pollution load for water, Air and Hazardous waste is estimated considering worst-case scenario.",
    "wastewater_load": {
        "applicable": False,
        "heading": "Waste water pollution Load:",
        "products": []
    },
    "air_pollution_load": {
        "applicable": True,
        "heading": "Air Pollution Load:",
        "subheading": "Qualitative:",
        "sources": [
            {
                "sr_no": "1",
                "source_name": "Boiler (3.0 TPH)",
                "stack_height_m": "30",
                "working_hours": "24",
                "apcm": "Multi Cyclone Separator + Bag Filter",
                "flow_rate_m3_per_sec": "0.75",
                "pollutants": [
                    {"pollutant_name": "PM", "emission_mg_per_nm3": "120", "emission_load_kg_per_day": "7.77"},
                    {"pollutant_name": "SO2", "emission_mg_per_nm3": "180", "emission_load_kg_per_day": "11.66"}
                ]
            }
        ]
    },
    "hazardous_waste_load": {
        "applicable": True,
        "heading": "Hazardous waste Pollution Load:",
        "subsections": [
            {
                "type": "process",
                "title": "1.  From Process:",
                "applicable": False,
                "records": []
            },
            {
                "type": "etp",
                "title": "2.  Hazardous waste from ETP",
                "applicable": True,
                "records": [
                    {
                        "sr_no": "1",
                        "treatment_name": "ETP Primary & Secondary",
                        "hazardous_waste_name": "ETP Sludge",
                        "category_schedule": "SCH.I / 35.3",
                        "wastewater_qty_kld": "12.5",
                        "sludge_qty_mt_per_day": "0.25",
                        "sludge_qty_mt_per_kl": "0.02",
                        "sludge_qty_mt_per_year": "91.25"
                    }
                ]
            }
        ]
    }
}

# ==========================================
# TEST 3: Missing Individual Values (Blank cells)
# ==========================================
test3_data = {
    "report_title": "POLLUTION LOAD ESTIMATION",
    "wastewater_load": {
        "applicable": True,
        "heading": "Waste water pollution Load:",
        "products": [
            {
                "sr_no": "1.",
                "name": "Synthetic Organic Chemical - Product A",
                "production_mt_per_month": 50.0,
                "ww_generation_kl_per_mt": None, # Missing value -> must be blank
                "ww_generation_kl_per_day": 5.0,
                "total_hardness_mg_per_l": None, # Missing value -> must be blank
                "pollution_load_kg_per_day": 12.34
            }
        ],
        "utilities": [
            {
                "sr_no": "2.",
                "name": "Cooling Tower Blowdown",
                "ww_generation_kl_per_day": 2.5,
                "total_hardness_mg_per_l": 150,
                "pollution_load_kg_per_day": None # Missing value -> must be blank
            }
        ]
        # No grand total supplied
    },
    "air_pollution_load": {
        "applicable": True,
        "sources": [
            {
                "sr_no": "1",
                "source_name": "Thermic Fluid Heater",
                "stack_height_m": 30,
                "working_hours": None, # Missing
                "apcm": "Adequate Stack Height",
                "flow_rate_m3_per_sec": None, # Missing
                "pollutants": [
                    {"pollutant_name": "PM", "emission_mg_per_nm3": 100, "emission_load_kg_per_day": None}
                ]
            }
        ]
    },
    "hazardous_waste_load": {
        "applicable": True,
        "subsections": [
            {
                "type": "process",
                "title": "1.  From Process:",
                "records": [
                    {
                        "sr_no": "1",
                        "product": "Product A",
                        "production_mt_per_month": 50.0,
                        "hazardous_waste_name": "Distillation Residue",
                        "category_schedule": "SCH.I/20.3",
                        "qty_hw_mt_per_mt": None, # Missing
                        "qty_hw_mt_per_annum": 6.5
                    }
                ]
            }
        ]
    }
}

# ==========================================
# TEST 4: Large Report (Pagination & Repeating Headers)
# ==========================================
test4_products = []
for i in range(1, 21): # 20 wastewater products
    test4_products.append({
        "sr_no": f"{i}.",
        "name": f"Chemical Product Special Grade-{i:02d}",
        "production_mt_per_month": f"{20 + i * 2.5:.2f}",
        "ww_generation_kl_per_mt": f"{1.5 + (i % 3) * 0.4:.2f}",
        "ww_generation_kl_per_day": f"{2.1 + i * 0.15:.2f}",
        "total_hardness_mg_per_l": f"{3500 + i * 150}",
        "pollution_load_kg_per_day": f"{15.5 + i * 1.25:.2f}"
    })

test4_utilities = [
    {"sr_no": "21.", "name": "High Pressure Boiler", "production_mt_per_month": "--", "ww_generation_kl_per_mt": "--", "ww_generation_kl_per_day": "3.50", "total_hardness_mg_per_l": "45", "pollution_load_kg_per_day": "0.15"},
    {"sr_no": "22.", "name": "Cooling Tower Recirculation", "production_mt_per_month": "--", "ww_generation_kl_per_mt": "--", "ww_generation_kl_per_day": "5.00", "total_hardness_mg_per_l": "60", "pollution_load_kg_per_day": "0.30"},
    {"sr_no": "23.", "name": "Reactor & Equipment Washing", "production_mt_per_month": "--", "ww_generation_kl_per_mt": "--", "ww_generation_kl_per_day": "4.20", "total_hardness_mg_per_l": "1800", "pollution_load_kg_per_day": "7.56"},
    {"sr_no": "24.", "name": "Scrubber Blowdown", "production_mt_per_month": "--", "ww_generation_kl_per_mt": "--", "ww_generation_kl_per_day": "2.80", "total_hardness_mg_per_l": "950", "pollution_load_kg_per_day": "2.66"}
]

test4_sources = []
for i in range(1, 11): # 10 air emission sources, 3 pollutants each = 30 rows!
    test4_sources.append({
        "sr_no": f"{i}",
        "source_name": f"Process Vent #{i:02d}\n(Attached to Reactor Unit R-{100+i})",
        "stack_height_m": f"{20 + (i % 4) * 5}",
        "working_hours": "24" if i % 2 == 0 else "12",
        "apcm": f"Two-stage Acid/Alkali Scrubber + Demister #{i}",
        "flow_rate_m3_per_sec": f"{0.350 + i * 0.045:.3f}",
        "pollutants": [
            {"pollutant_name": "PM", "emission_mg_per_nm3": f"{100 + i*5}", "emission_load_kg_per_day": f"{4.2 + i*0.4:.2f}"},
            {"pollutant_name": "SO2", "emission_mg_per_nm3": f"{150 + i*10}", "emission_load_kg_per_day": f"{8.5 + i*0.6:.2f}"},
            {"pollutant_name": "NOx", "emission_mg_per_nm3": f"{80 + i*3}", "emission_load_kg_per_day": f"{3.1 + i*0.2:.2f}"}
        ]
    })

test4_hw_process = []
for i in range(1, 16): # 15 hazardous waste process records
    test4_hw_process.append({
        "sr_no": f"{i}",
        "product": f"Intermediates Stream #{i}",
        "production_mt_per_month": f"{100 + i * 10:.2f}",
        "hazardous_waste_name": f"Organic Spent Solvent / Residue #{i}",
        "category_schedule": f"SCH.I / {20 + (i % 10)}.1",
        "qty_hw_mt_per_mt": f"{0.005 + (i * 0.001):.4f}",
        "qty_hw_mt_per_annum": f"{12.5 + i * 1.8:.2f}"
    })

test4_data = {
    "report_title": "POLLUTION LOAD ESTIMATION - LARGE COMPLEX FACILITY",
    "report_description": "Comprehensive pollution load calculation representing 20 product lines, 4 utilities, 10 stacks, and multi-stream waste generation.",
    "wastewater_load": {
        "applicable": True,
        "heading": "Waste water pollution Load:",
        "products": test4_products,
        "utilities": test4_utilities,
        "grand_total": {
            "ww_generation_kl_per_mt": "--",
            "ww_generation_kl_per_day": "78.45",
            "total_hardness_mg_per_l": "--",
            "pollution_load_kg_per_day": "432.80"
        }
    },
    "air_pollution_load": {
        "applicable": True,
        "heading": "Air Pollution Load:",
        "subheading": "Qualitative:",
        "sources": test4_sources
    },
    "hazardous_waste_load": {
        "applicable": True,
        "heading": "Hazardous waste Pollution Load:",
        "subsections": [
            {
                "type": "process",
                "title": "1.  From Process:",
                "applicable": True,
                "records": test4_hw_process
            },
            {
                "type": "etp",
                "title": "2.  Hazardous waste from ETP",
                "applicable": True,
                "records": [
                    {
                        "sr_no": "1",
                        "treatment_name": "ETP Primary Physicochemical",
                        "hazardous_waste_name": "Chemical Sludge",
                        "category_schedule": "SCH.I / 35.3",
                        "wastewater_qty_kld": "78.45",
                        "sludge_qty_mt_per_day": "1.57",
                        "sludge_qty_mt_per_kl": "0.02",
                        "sludge_qty_mt_per_year": "573.05 ~ 575"
                    },
                    {
                        "sr_no": "2",
                        "treatment_name": "Biological Treatment (Activated Sludge)",
                        "hazardous_waste_name": "Bio-Sludge",
                        "category_schedule": "SCH.I / 35.3",
                        "wastewater_qty_kld": "65.00",
                        "sludge_qty_mt_per_day": "0.65",
                        "sludge_qty_mt_per_kl": "0.01",
                        "sludge_qty_mt_per_year": "237.25 ~ 240"
                    }
                ]
            }
        ]
    }
}

# ==========================================
# TEST 5: Long Descriptions (Wrapping & No Clipping)
# ==========================================
test5_data = {
    "report_title": "POLLUTION LOAD ESTIMATION",
    "wastewater_load": {
        "applicable": True,
        "products": [
            {
                "sr_no": "1.",
                "name": "Specialty Highly-Reactive Polymerized Blue Dye Salt Complex (Formulation Grade Alpha-Prime-99% Purity)",
                "production_mt_per_month": "150.75",
                "ww_generation_kl_per_mt": "12.450",
                "ww_generation_kl_per_day": "62.55",
                "total_hardness_mg_per_l": "18450",
                "pollution_load_kg_per_day": "1154.05"
            }
        ]
    },
    "air_pollution_load": {
        "applicable": True,
        "sources": [
            {
                "sr_no": "1",
                "source_name": "Fluidized Bed Combustion (FBC) Biomass & Multi-Fuel Industrial Boiler with Integral Economizer (10.0 TPH Capacity) (Proposed Expansion Unit)",
                "stack_height_m": "45.0",
                "working_hours": "24",
                "apcm": "High-Efficiency Multi-Cyclone Dust Collector followed by Pulse-Jet Bag Filter System with PTFE Laminated Bags and Adequate Stack Height (45m)",
                "flow_rate_m3_per_sec": "3.850",
                "pollutants": [
                    {"pollutant_name": "Particulate Matter (PM10/PM2.5)", "emission_mg_per_nm3": "50.0", "emission_load_kg_per_day": "16.63"},
                    {"pollutant_name": "Sulfur Dioxide (SO2)", "emission_mg_per_nm3": "120.0", "emission_load_kg_per_day": "39.92"},
                    {"pollutant_name": "Oxides of Nitrogen (NOx)", "emission_mg_per_nm3": "85.0", "emission_load_kg_per_day": "28.27"}
                ]
            }
        ]
    },
    "hazardous_waste_load": {
        "applicable": True,
        "subsections": [
            {
                "type": "process",
                "title": "1.  From Process:",
                "records": [
                    {
                        "sr_no": "1",
                        "product": "Multi-Step Organic Intermediate Synthesis Mixture: Chlorinated Hydrocarbon Purification Stage",
                        "production_mt_per_month": "420.50",
                        "hazardous_waste_name": "Concentrated Toxic Organic Residues, Heavy Ends, and Carbon Filtration Slurry containing trace heavy metals",
                        "category_schedule": "Schedule I / Category 20.3 & Schedule II / Class A",
                        "qty_hw_mt_per_mt": "0.0125",
                        "qty_hw_mt_per_annum": "63.08"
                    }
                ]
            }
        ]
    }
}

# ==========================================
# TEST 6: Additional Subsections & Custom Columns
# ==========================================
test6_data = {
    "report_title": "POLLUTION LOAD ESTIMATION",
    "hazardous_waste_load": {
        "applicable": True,
        "subsections": [
            {
                "type": "process",
                "title": "1.  From Process:",
                "records": [
                    {
                        "sr_no": "1",
                        "product": "Pigments & Additives",
                        "production_mt_per_month": "100.00",
                        "hazardous_waste_name": "Filtration Residue",
                        "category_schedule": "SCH.I/26.1",
                        "qty_hw_mt_per_mt": "0.002",
                        "qty_hw_mt_per_annum": "2.40"
                    }
                ]
            },
            {
                "type": "etp",
                "title": "2.  Hazardous waste from ETP",
                "records": [
                    {
                        "sr_no": "1",
                        "treatment_name": "ETP",
                        "hazardous_waste_name": "ETP Sludge",
                        "category_schedule": "SCH.I/35.3",
                        "wastewater_qty_kld": "10.0",
                        "sludge_qty_mt_per_day": "0.20",
                        "sludge_qty_mt_per_kl": "0.02",
                        "sludge_qty_mt_per_year": "73.0"
                    }
                ]
            },
            {
                "type": "custom",
                "title": "3.  Hazardous Waste from Auxiliary Operations & Maintenance:",
                "applicable": True,
                "columns": [
                    {"id": "sr_no", "title": "Sr.\nNo.", "width_in": 0.45, "align": "center"},
                    {"id": "waste_stream", "title": "Type of Ancillary Waste", "width_in": 1.8, "align": "left"},
                    {"id": "source", "title": "Source of Generation", "width_in": 1.4, "align": "left"},
                    {"id": "category", "title": "Category as per\nHW Rules", "width_in": 1.1, "align": "center"},
                    {"id": "quantity", "title": "Quantity\n(MT/Year)", "width_in": 1.0, "align": "center"},
                    {"id": "disposal_method", "title": "Proposed Method of\nManagement / Disposal", "width_in": 1.25, "align": "center"}
                ],
                "records": [
                    {
                        "sr_no": "1",
                        "waste_stream": "Used / Spent Lubricating Oil",
                        "source": "Plant Machinery & DG Sets",
                        "category": "SCH.I / 5.1",
                        "quantity": "2.50",
                        "disposal_method": "Registered Recycler / Re-refiner"
                    },
                    {
                        "sr_no": "2",
                        "waste_stream": "Discarded Chemical Containers & Liners",
                        "source": "Raw Material Handling",
                        "category": "SCH.I / 33.1",
                        "quantity": "15.00",
                        "disposal_method": "Decontamination & Authorized Recycler"
                    }
                ]
            }
        ]
    }
}

# ==========================================
# TEST 7: Numerical Accuracy & Exact Precision
# ==========================================
test7_data = {
    "report_title": "POLLUTION LOAD ESTIMATION",
    "wastewater_load": {
        "applicable": True,
        "products": [
            {
                "sr_no": "1.",
                "name": "Precision Test Compound - Range & High Decimals",
                "production_mt_per_month": "0.00045",
                "ww_generation_kl_per_mt": "12345.6789",
                "ww_generation_kl_per_day": "0.0001",
                "total_hardness_mg_per_l": "0.05 ~ 0.15", # Range preserved
                "pollution_load_kg_per_day": "0.000003"
            }
        ],
        "grand_total": {
            "ww_generation_kl_per_day": "< 0.001",
            "pollution_load_kg_per_day": "0.000003"
        }
    },
    "air_pollution_load": {
        "applicable": True,
        "sources": [
            {
                "sr_no": "1",
                "source_name": "Micronizer Vent",
                "stack_height_m": "15.5",
                "working_hours": "0.5 ~ 1.5",
                "apcm": "HEPA Filter (99.97% efficiency)",
                "flow_rate_m3_per_sec": "0.0085",
                "pollutants": [
                    {"pollutant_name": "PM", "emission_mg_per_nm3": "< 10.0", "emission_load_kg_per_day": "0.0004"}
                ]
            }
        ]
    },
    "hazardous_waste_load": {
        "applicable": True,
        "subsections": [
            {
                "type": "etp",
                "title": "2.  Hazardous waste from ETP",
                "records": [
                    {
                        "sr_no": "1",
                        "treatment_name": "Zero Liquid Discharge (MVR + ATFD)",
                        "hazardous_waste_name": "ATFD Salt",
                        "category_schedule": "SCH.I / 35.3",
                        "wastewater_qty_kld": "0.0001",
                        "sludge_qty_mt_per_day": "0.00005",
                        "sludge_qty_mt_per_kl": "0.0005",
                        "sludge_qty_mt_per_year": "0.018 ~ 0.02"
                    }
                ]
            }
        ]
    }
}

def run_tests():
    out_dir = r"f:\EIA\PollutionLoad\test_outputs"
    os.makedirs(out_dir, exist_ok=True)
    
    tests = [
        ("test2_missing_sections", test2_data),
        ("test3_missing_values", test3_data),
        ("test4_large_report", test4_data),
        ("test5_long_descriptions", test5_data),
        ("test6_additional_subsections", test6_data),
        ("test7_numerical_accuracy", test7_data),
    ]
    
    for name, data in tests:
        json_path = os.path.join(out_dir, f"{name}.json")
        docx_path = os.path.join(out_dir, f"{name}.docx")
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, indent=2)
        generate_report_from_json(json_path, docx_path)
        print(f"Successfully generated {docx_path}")

if __name__ == "__main__":
    run_tests()
