"""
Pollution Load Report Generator - Core Engine (Powered by doc_forge)
Converts validated structured JSON pollution load data into an editable, reference-accurate Word (.docx) document
using doc_forge primitives and document finalization.
"""

import os
import sys
import json
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

# --- doc_forge Integration ---
import doc_forge
from doc_forge.core import _finalize_document
from doc_forge.docx_primitives import (
    format_table_cell as doc_forge_format_cell,
    apply_corporate_table_styling,
    COLOR_TABLE_BORDER_HEX,
)
from doc_forge.theme import (
    COLOR_SUMMARY_BG_HEX,
    TABLE_CELL_MAR_TOP_DXA,
    TABLE_CELL_MAR_BOTTOM_DXA,
    TABLE_CELL_MAR_LEFT_DXA,
    TABLE_CELL_MAR_RIGHT_DXA,
)

from validator import validate_pollution_report_json, ValidationError

# --- Visual Standards (Phase 1 Reference Parity) ---
FONT_FAMILY = "Times New Roman"
HEADER_BG = "D9E2F3"    # Reference soft steel blue / periwinkle
TOTAL_BG = "E2EFDA"     # Reference soft sage green (matches COLOR_SUMMARY_BG_HEX)
BORDER_COLOR = COLOR_TABLE_BORDER_HEX  # "000000"

PAGE_WIDTH_INCHES = 8.27   # A4 Width
PAGE_HEIGHT_INCHES = 11.69 # A4 Height
MARGIN_INCHES = 0.75       # 0.75" Margins
USABLE_WIDTH_INCHES = PAGE_WIDTH_INCHES - (2 * MARGIN_INCHES) # 6.77" (approx 9749 dxa)


def set_cell_margins(cell, top=TABLE_CELL_MAR_TOP_DXA, bottom=TABLE_CELL_MAR_BOTTOM_DXA, 
                     left=TABLE_CELL_MAR_LEFT_DXA, right=TABLE_CELL_MAR_RIGHT_DXA):
    """Set inner cell padding in twips/dxa using OpenXML."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = tcPr.find(qn('w:tcMar'))
    if tcMar is None:
        tcMar = OxmlElement('w:tcMar')
        tcPr.append(tcMar)
    else:
        tcMar.clear()
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(int(val)))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)


def set_cell_background(cell, fill_hex):
    """Set cell shading color using OpenXML."""
    tcPr = cell._tc.get_or_add_tcPr()
    for child in list(tcPr):
        if child.tag.endswith('shd'):
            tcPr.remove(child)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex.lstrip("#")}"/>')
    tcPr.append(shd)


def set_cell_vertical_alignment(cell, align='center'):
    """Set vertical alignment in cell."""
    val_map = {'top': 'top', 'center': 'center', 'bottom': 'bottom'}
    tcPr = cell._tc.get_or_add_tcPr()
    for child in list(tcPr):
        if child.tag.endswith('vAlign'):
            tcPr.remove(child)
    vAlign = parse_xml(f'<w:vAlign {nsdecls("w")} w:val="{val_map.get(align, "center")}"/>')
    tcPr.append(vAlign)


def set_table_borders(table, color=BORDER_COLOR, sz="4", val="single"):
    """Set uniform thin borders for the entire table."""
    tblPr = table._tbl.tblPr
    for child in list(tblPr):
        if child.tag.endswith('tblBorders'):
            tblPr.remove(child)
    tblBorders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>\n'
        f'  <w:top w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:left w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:bottom w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:right w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:insideH w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'  <w:insideV w:val="{val}" w:sz="{sz}" w:space="0" w:color="{color}"/>\n'
        f'</w:tblBorders>'
    )
    tblPr.append(tblBorders)


def make_row_header(row):
    """Mark row as repeating table header on every page break (tblHeader) and cantSplit."""
    trPr = row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))


def prevent_row_split(row):
    """Prevent mid-row page splits across pages."""
    trPr = row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))


def format_cell(cell, text="", font_name=FONT_FAMILY, font_size=9.5, bold=False, italic=False, 
                align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=None, v_align="center",
                space_before=0, space_after=0, line_spacing=1.0, 
                pad_tb=TABLE_CELL_MAR_TOP_DXA, pad_lr=TABLE_CELL_MAR_LEFT_DXA, width_in=None):
    """
    Format cell text, margins, background, and alignment leveraging doc_forge conventions.
    """
    if width_in is not None:
        width_dxa = int(width_in * 1440)
        doc_forge_format_cell(cell, width_dxa=width_dxa, bg_hex=bg_color, v_align=v_align)
    else:
        if bg_color:
            set_cell_background(cell, bg_color)
        set_cell_vertical_alignment(cell, v_align)
        set_cell_margins(cell, top=pad_tb, bottom=pad_tb, left=pad_lr, right=pad_lr)
    
    p = cell.paragraphs[0]
    p.text = ""
    p.alignment = align
    p.paragraph_format.space_before = Pt(space_before)
    p.paragraph_format.space_after = Pt(space_after)
    p.paragraph_format.line_spacing = line_spacing
    
    # Clean text: convert None to blank string, convert numbers to string preserving exact precision
    str_text = "" if text is None else str(text)
    
    if str_text != "":
        lines = str_text.split("\n")
        for i, line in enumerate(lines):
            run = p.add_run(line)
            run.font.name = font_name
            run.font.size = Pt(font_size)
            run.font.bold = bold
            run.font.italic = italic
            run.font.color.rgb = RGBColor(0, 0, 0)
            if i < len(lines) - 1:
                p.add_run("\n")
    return p


def add_heading_with_keep(doc, text, level=1, bullet=False):
    """Add a section heading and ensure it keeps with the next paragraph/table."""
    p = doc.add_paragraph()
    p.paragraph_format.keep_with_next = True
    
    if level == 0: # Main document title
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(12)
        run = p.add_run(text)
        run.font.name = FONT_FAMILY
        run.font.size = Pt(12)
        run.font.bold = True
    elif level == 1: # Major section bullet (e.g.  Waste water pollution Load:)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(4)
        p.paragraph_format.left_indent = Inches(0.25)
        if bullet:
            b_run = p.add_run("  ")
            b_run.font.name = "Wingdings 2"
            b_run.font.size = Pt(10)
        run = p.add_run(text)
        run.font.name = FONT_FAMILY
        run.font.size = Pt(11)
        run.font.bold = True
    elif level == 2: # Subsection (e.g. 1. From Process: or Qualitative:)
        p.alignment = WD_ALIGN_PARAGRAPH.LEFT
        p.paragraph_format.space_before = Pt(4)
        p.paragraph_format.space_after = Pt(6)
        p.paragraph_format.left_indent = Inches(0.25)
        run = p.add_run(text)
        run.font.name = FONT_FAMILY
        run.font.size = Pt(11)
        run.font.bold = True
    return p


def add_not_applicable(doc):
    """Render 'Not Applicable' notice when a section has no data."""
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.5)
    p.paragraph_format.space_before = Pt(2)
    p.paragraph_format.space_after = Pt(8)
    run = p.add_run("Not Applicable")
    run.font.name = FONT_FAMILY
    run.font.size = Pt(10)
    run.font.italic = True
    return p


def format_value(val):
    """Preserve exact string or number representation without modification."""
    if val is None:
        return ""
    return str(val)


# --- Section Generators ---

def calculate_wastewater_grand_total(products, utilities):
    """
    Deterministically calculates the Grand Total for Wastewater Pollution Load
    by summing daily flow (KL/Day) and pollution load (KG/Day) across all products and utilities.
    """
    total_flow = 0.0
    total_load = 0.0
    has_flow = False
    has_load = False

    for item in (products or []) + (utilities or []):
        flow_val = item.get("ww_generation_kl_per_day")
        if flow_val is not None and str(flow_val).strip() not in ["", "--", "None"]:
            try:
                total_flow += float(str(flow_val).strip())
                has_flow = True
            except ValueError:
                pass

        load_val = item.get("pollution_load_kg_per_day")
        if load_val is not None and str(load_val).strip() not in ["", "--", "None"]:
            try:
                total_load += float(str(load_val).strip())
                has_load = True
            except ValueError:
                pass

    if not has_flow and not has_load:
        return None

    return {
        "ww_generation_kl_per_mt": "--",
        "ww_generation_kl_per_day": f"{total_flow:.2f}" if has_flow else "--",
        "total_hardness_mg_per_l": "--",
        "pollution_load_kg_per_day": f"{total_load:.2f}" if has_load else "--"
    }


def generate_wastewater_section(doc, data):
    """Renders Section: Waste water pollution Load:"""
    heading_text = data.get("heading", "Waste water pollution Load:")
    add_heading_with_keep(doc, heading_text, level=1, bullet=True)
    
    is_applicable = data.get("applicable", True)
    products = data.get("products", [])
    utilities = data.get("utilities", [])
    grand_total = data.get("grand_total")
    
    # Calculate Grand Total dynamically if not explicitly provided
    if grand_total is None and (products or utilities):
        grand_total = calculate_wastewater_grand_total(products, utilities)
    
    if not is_applicable or (not products and not utilities and not grand_total):
        add_not_applicable(doc)
        return

    # Total width = 6.77 inches (Exact fit to usable width)
    col_widths = [Inches(0.45), Inches(1.72), Inches(1.00), Inches(1.00), Inches(1.00), Inches(0.80), Inches(0.80)]
    headers = [
        "Sr.\nNo.",
        "Products & Utilities",
        "Production\n(MT/Month)",
        "WW\nGeneration\n(KL/MT)",
        "WW\nGeneration\n(KL/Day)",
        "Total\nHardness\n(mg/L)",
        "Pollution\nLoad\n(KG/Day)"
    ]
    
    table = doc.add_table(rows=0, cols=7)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    
    # 1. Header Row
    hdr_row = table.add_row()
    make_row_header(hdr_row)
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.width = col_widths[j]
        format_cell(cell, h, font_size=9.5, bold=True, bg_color=HEADER_BG, pad_tb=70, pad_lr=40)
        
    sr_counter = 1
    
    # 2. Products entries
    for prod in products:
        row = table.add_row()
        prevent_row_split(row)
        sr = prod.get("sr_no")
        if sr is None:
            sr = f"{sr_counter}."
            sr_counter += 1
            
        row_vals = [
            format_value(sr),
            format_value(prod.get("name")),
            format_value(prod.get("production_mt_per_month")),
            format_value(prod.get("ww_generation_kl_per_mt")),
            format_value(prod.get("ww_generation_kl_per_day")),
            format_value(prod.get("total_hardness_mg_per_l")),
            format_value(prod.get("pollution_load_kg_per_day"))
        ]
        for j, val in enumerate(row_vals):
            cell = row.cells[j]
            cell.width = col_widths[j]
            align = WD_ALIGN_PARAGRAPH.LEFT if j == 1 else WD_ALIGN_PARAGRAPH.CENTER
            format_cell(cell, val, font_size=9.5, align=align, pad_tb=50, pad_lr=40)

    # 3. Utilities entries
    if utilities:
        u_hdr_row = table.add_row()
        prevent_row_split(u_hdr_row)
        u_cell_start = u_hdr_row.cells[0]
        u_cell_end = u_hdr_row.cells[6]
        u_cell_start.merge(u_cell_end)
        format_cell(u_cell_start, "Utilities", font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, pad_tb=40, pad_lr=60)
        
        for util in utilities:
            row = table.add_row()
            prevent_row_split(row)
            sr = util.get("sr_no")
            if sr is None:
                sr = f"{sr_counter}."
                sr_counter += 1
                
            row_vals = [
                format_value(sr),
                format_value(util.get("name")),
                format_value(util.get("production_mt_per_month", "--")),
                format_value(util.get("ww_generation_kl_per_mt", "--")),
                format_value(util.get("ww_generation_kl_per_day")),
                format_value(util.get("total_hardness_mg_per_l")),
                format_value(util.get("pollution_load_kg_per_day"))
            ]
            for j, val in enumerate(row_vals):
                cell = row.cells[j]
                cell.width = col_widths[j]
                align = WD_ALIGN_PARAGRAPH.LEFT if j == 1 else WD_ALIGN_PARAGRAPH.CENTER
                format_cell(cell, val, font_size=9.5, align=align, pad_tb=40, pad_lr=40)

    # 4. Grand Total Row (Only if provided)
    if grand_total is not None and isinstance(grand_total, dict):
        row_gt = table.add_row()
        prevent_row_split(row_gt)
        cell_gt_start = row_gt.cells[0]
        cell_gt_mid = row_gt.cells[2]
        cell_gt_start.merge(cell_gt_mid)
        
        format_cell(cell_gt_start, "Grand Total", font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=60)
        format_cell(row_gt.cells[3], format_value(grand_total.get("ww_generation_kl_per_mt", "--")), font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=40)
        format_cell(row_gt.cells[4], format_value(grand_total.get("ww_generation_kl_per_day")), font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=40)
        format_cell(row_gt.cells[5], format_value(grand_total.get("total_hardness_mg_per_l", "--")), font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=40)
        format_cell(row_gt.cells[6], format_value(grand_total.get("pollution_load_kg_per_day")), font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=40)


def generate_air_section(doc, data):
    """Renders Section: Air Pollution Load:"""
    heading_text = data.get("heading", "Air Pollution Load:")
    add_heading_with_keep(doc, heading_text, level=1, bullet=True)
    
    is_applicable = data.get("applicable", True)
    sources = data.get("sources", [])
    
    if not is_applicable or not sources:
        add_not_applicable(doc)
        return
        
    subheading = data.get("subheading", "Qualitative:")
    if subheading:
        add_heading_with_keep(doc, subheading, level=2)
        
    # Total width = 6.77 inches (Exact fit to usable width)
    col_widths = [Inches(0.38), Inches(1.25), Inches(0.55), Inches(0.55), Inches(0.70), Inches(1.34), Inches(0.65), Inches(0.65), Inches(0.70)]
    headers = [
        "Sr.\nNo.",
        "Stack/vent\nattached to",
        "Stack\nheight\n(m)",
        "working\nhrs.",
        "Pollutant",
        "Air Pollution Control\nMeasure",
        "Emission\n(mg/Nm³)",
        "Flow Rate\n(m³/Sec)",
        "Emission\nLoad\n(Kg/day)"
    ]
    
    table = doc.add_table(rows=0, cols=9)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    
    # Header Row
    hdr_row = table.add_row()
    make_row_header(hdr_row)
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.width = col_widths[j]
        format_cell(cell, h, font_size=9, bold=True, bg_color=HEADER_BG, pad_tb=70, pad_lr=25)
        
    sr_counter = 1
    current_row_idx = 1
    
    for src in sources:
        pollutants = src.get("pollutants", [])
        num_pollutants = max(1, len(pollutants))
        start_row_idx = current_row_idx
        sr = src.get("sr_no")
        if sr is None:
            sr = f"{sr_counter}"
            sr_counter += 1
            
        for p_idx in range(num_pollutants):
            row = table.add_row()
            prevent_row_split(row)
            p_data = pollutants[p_idx] if p_idx < len(pollutants) else {}
            
            if p_idx == 0:
                format_cell(row.cells[0], format_value(sr), font_size=9.5)
                format_cell(row.cells[1], format_value(src.get("source_name")), font_size=9)
                format_cell(row.cells[2], format_value(src.get("stack_height_m")), font_size=9.5)
                format_cell(row.cells[3], format_value(src.get("working_hours")), font_size=9.5)
                format_cell(row.cells[5], format_value(src.get("apcm")), font_size=9)
                format_cell(row.cells[7], format_value(src.get("flow_rate_m3_per_sec")), font_size=9.5)
            
            format_cell(row.cells[4], format_value(p_data.get("pollutant_name")), font_size=9.5)
            format_cell(row.cells[6], format_value(p_data.get("emission_mg_per_nm3")), font_size=9.5)
            format_cell(row.cells[8], format_value(p_data.get("emission_load_kg_per_day")), font_size=9.5)
            
            for j in range(9):
                row.cells[j].width = col_widths[j]
                
            current_row_idx += 1
            
        end_row_idx = current_row_idx - 1
        
        # Merge vertical cells if multiple pollutants exist
        if num_pollutants > 1:
            for merge_col in [0, 1, 2, 3, 5, 7]:
                cell_top = table.cell(start_row_idx, merge_col)
                cell_bottom = table.cell(end_row_idx, merge_col)
                cell_top.merge(cell_bottom)


def generate_hazardous_waste_section(doc, data):
    """Renders Section: Hazardous waste Pollution Load:"""
    heading_text = data.get("heading", "Hazardous waste Pollution Load:")
    add_heading_with_keep(doc, heading_text, level=1, bullet=True)
    
    is_applicable = data.get("applicable", True)
    subsections = data.get("subsections", [])
    
    if not is_applicable or not subsections:
        add_not_applicable(doc)
        return
        
    for sub in subsections:
        sub_title = sub.get("title", "")
        if sub_title:
            add_heading_with_keep(doc, sub_title, level=2)
            
        sub_applicable = sub.get("applicable", True)
        records = sub.get("records", [])
        
        if not sub_applicable or not records:
            add_not_applicable(doc)
            continue
            
        sub_type = sub.get("type", "process")
        
        if sub_type == "process":
            # Total width = 6.77 inches (Exact fit to usable width)
            col_widths = [Inches(0.45), Inches(1.30), Inches(1.00), Inches(1.10), Inches(1.20), Inches(0.85), Inches(0.87)]
            headers = [
                "Sr.\nNo.",
                "Product",
                "Production\n(MT/Month)",
                "Name of\nHazardous\nwaste",
                "Category\nAnd Schedule\nas per\nHW Rules",
                "Qty. of\nHW.\n(MT/MT)",
                "Qty. of HW\n(MT/Annum)"
            ]
            table = doc.add_table(rows=0, cols=7)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(table)
            
            hdr_row = table.add_row()
            make_row_header(hdr_row)
            for j, h in enumerate(headers):
                cell = hdr_row.cells[j]
                cell.width = col_widths[j]
                format_cell(cell, h, font_size=9.5, bold=True, bg_color=HEADER_BG, pad_tb=70, pad_lr=30)
                
            sr_counter = 1
            for rec in records:
                row = table.add_row()
                prevent_row_split(row)
                sr = rec.get("sr_no")
                if sr is None:
                    sr = f"{sr_counter}"
                    sr_counter += 1
                row_vals = [
                    format_value(sr),
                    format_value(rec.get("product")),
                    format_value(rec.get("production_mt_per_month")),
                    format_value(rec.get("hazardous_waste_name")),
                    format_value(rec.get("category_schedule")),
                    format_value(rec.get("qty_hw_mt_per_mt")),
                    format_value(rec.get("qty_hw_mt_per_annum"))
                ]
                for j, val in enumerate(row_vals):
                    cell = row.cells[j]
                    cell.width = col_widths[j]
                    align = WD_ALIGN_PARAGRAPH.LEFT if j == 1 else WD_ALIGN_PARAGRAPH.CENTER
                    format_cell(cell, val, font_size=9.5, align=align, pad_tb=50, pad_lr=35)
                    
        elif sub_type == "etp":
            # Total width = 6.77 inches (Exact fit to usable width)
            col_widths = [Inches(0.42), Inches(0.90), Inches(0.95), Inches(1.05), Inches(0.85), Inches(0.75), Inches(0.75), Inches(1.10)]
            headers = [
                "Sr.\nNo.",
                "Name of\nTreatment",
                "Name of\nHazardous\nwaste",
                "Category\nAnd Schedule\nas per HW\nRules",
                "Qty of\nWastewater\n(KLD)",
                "Sludge\nQty.\n(MT/Day)",
                "Sludge\nQty.\n(MT/KL)",
                "Sludge Qty.\n(MT/YEAR)"
            ]
            table = doc.add_table(rows=0, cols=8)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(table)
            
            hdr_row = table.add_row()
            make_row_header(hdr_row)
            for j, h in enumerate(headers):
                cell = hdr_row.cells[j]
                cell.width = col_widths[j]
                format_cell(cell, h, font_size=9.5, bold=True, bg_color=HEADER_BG, pad_tb=70, pad_lr=25)
                
            sr_counter = 1
            for rec in records:
                row = table.add_row()
                prevent_row_split(row)
                sr = rec.get("sr_no")
                if sr is None:
                    sr = f"{sr_counter}"
                    sr_counter += 1
                row_vals = [
                    format_value(sr),
                    format_value(rec.get("treatment_name")),
                    format_value(rec.get("hazardous_waste_name")),
                    format_value(rec.get("category_schedule")),
                    format_value(rec.get("wastewater_qty_kld")),
                    format_value(rec.get("sludge_qty_mt_per_day")),
                    format_value(rec.get("sludge_qty_mt_per_kl")),
                    format_value(rec.get("sludge_qty_mt_per_year"))
                ]
                for j, val in enumerate(row_vals):
                    cell = row.cells[j]
                    cell.width = col_widths[j]
                    format_cell(cell, val, font_size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER, pad_tb=50, pad_lr=30)
                    
        else:
            # Custom generic table for future extensions
            custom_columns = sub.get("columns", [])
            if not custom_columns:
                continue
                
            col_widths = [Inches(c.get("width_in", 1.0)) for c in custom_columns]
            headers = [c.get("title", "") for c in custom_columns]
            num_cols = len(custom_columns)
            
            table = doc.add_table(rows=0, cols=num_cols)
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            set_table_borders(table)
            
            hdr_row = table.add_row()
            make_row_header(hdr_row)
            for j, h in enumerate(headers):
                cell = hdr_row.cells[j]
                cell.width = col_widths[j]
                format_cell(cell, h, font_size=9.5, bold=True, bg_color=HEADER_BG, pad_tb=70, pad_lr=30)
                
            sr_counter = 1
            for rec in records:
                row = table.add_row()
                prevent_row_split(row)
                for j, c in enumerate(custom_columns):
                    c_id = c.get("id")
                    align_str = c.get("align", "center")
                    align = WD_ALIGN_PARAGRAPH.LEFT if align_str == "left" else WD_ALIGN_PARAGRAPH.CENTER
                    
                    if c_id == "sr_no":
                        sr = rec.get("sr_no")
                        if sr is None:
                            sr = f"{sr_counter}"
                            sr_counter += 1
                        val = sr
                    else:
                        val = rec.get(c_id, "")
                        
                    cell = row.cells[j]
                    cell.width = col_widths[j]
                    format_cell(cell, format_value(val), font_size=9.5, align=align, pad_tb=50, pad_lr=35)


def generate_custom_section(doc, sec_data):
    """Renders top-level future extension sections."""
    heading_text = sec_data.get("heading", "Additional Pollution Load:")
    add_heading_with_keep(doc, heading_text, level=1, bullet=True)
    
    is_applicable = sec_data.get("applicable", True)
    records = sec_data.get("records", [])
    columns = sec_data.get("columns", [])
    
    if not is_applicable or not records or not columns:
        add_not_applicable(doc)
        return
        
    col_widths = [Inches(c.get("width_in", 1.0)) for c in columns]
    headers = [c.get("title", "") for c in columns]
    num_cols = len(columns)
    
    table = doc.add_table(rows=0, cols=num_cols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table)
    
    hdr_row = table.add_row()
    make_row_header(hdr_row)
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        cell.width = col_widths[j]
        format_cell(cell, h, font_size=9.5, bold=True, bg_color=HEADER_BG, pad_tb=70, pad_lr=30)
        
    sr_counter = 1
    for rec in records:
        row = table.add_row()
        prevent_row_split(row)
        for j, c in enumerate(columns):
            c_id = c.get("id")
            align_str = c.get("align", "center")
            align = WD_ALIGN_PARAGRAPH.LEFT if align_str == "left" else WD_ALIGN_PARAGRAPH.CENTER
            
            if c_id == "sr_no":
                sr = rec.get("sr_no")
                if sr is None:
                    sr = f"{sr_counter}"
                    sr_counter += 1
                val = sr
            else:
                val = rec.get(c_id, "")
                
            cell = row.cells[j]
            cell.width = col_widths[j]
            format_cell(cell, format_value(val), font_size=9.5, align=align, pad_tb=50, pad_lr=35)


# --- Master Document Generator ---

def generate_report_from_json(json_input, output_path, validate=True, overwrite=True):
    """
    Main entry point for generating the Pollution Load Report DOCX.
    Powered by doc_forge primitives and finalization.
    """
    if isinstance(json_input, str):
        if not os.path.exists(json_input):
            raise FileNotFoundError(f"Input JSON file not found: {json_input}")
        with open(json_input, 'r', encoding='utf-8') as f:
            try:
                data = json.load(f)
            except json.JSONDecodeError as e:
                raise ValueError(f"Invalid JSON syntax in file '{json_input}': {str(e)}")
    elif isinstance(json_input, dict):
        data = json_input
    else:
        raise TypeError("json_input must be a file path string or a dictionary.")
        
    # Run validation
    if validate:
        is_valid, error_list = validate_pollution_report_json(data)
        if not is_valid:
            error_details = "\n  - " + "\n  - ".join(error_list)
            raise ValidationError(f"JSON validation failed with {len(error_list)} error(s):{error_details}")
            
    # Output file handling
    out_dir = os.path.dirname(os.path.abspath(output_path))
    if out_dir and not os.path.exists(out_dir):
        os.makedirs(out_dir, exist_ok=True)
        
    if os.path.exists(output_path) and not overwrite:
        raise FileExistsError(f"Output file already exists and overwrite=False: {output_path}")

    # Build Document
    doc = Document()
    
    # Page setup - Margins & A4 Portrait
    for section in doc.sections:
        section.top_margin = Inches(MARGIN_INCHES)
        section.bottom_margin = Inches(MARGIN_INCHES)
        section.left_margin = Inches(MARGIN_INCHES)
        section.right_margin = Inches(MARGIN_INCHES)
        section.page_width = Inches(PAGE_WIDTH_INCHES)
        section.page_height = Inches(PAGE_HEIGHT_INCHES)
        
    # Main Title
    title = data.get("report_title", "POLLUTION LOAD ESTIMATION")
    add_heading_with_keep(doc, title, level=0)
    
    # Subtitle / Preamble description
    description = data.get(
        "report_description", 
        "The pollution load for water, Air and Hazardous waste is estimated considering worst-case scenario."
    )
    if description:
        p_desc = doc.add_paragraph()
        p_desc.paragraph_format.space_before = Pt(0)
        p_desc.paragraph_format.space_after = Pt(8)
        run_desc = p_desc.add_run(description)
        run_desc.font.name = FONT_FAMILY
        run_desc.font.size = Pt(11)
        
    # Section 1: Wastewater
    if "wastewater_load" in data:
        generate_wastewater_section(doc, data["wastewater_load"])
        
    # Section 2: Air
    if "air_pollution_load" in data:
        generate_air_section(doc, data["air_pollution_load"])
        
    # Section 3: Hazardous Waste
    if "hazardous_waste_load" in data:
        generate_hazardous_waste_section(doc, data["hazardous_waste_load"])
        
    # Section 4+: Additional extensible sections
    if "additional_sections" in data and isinstance(data["additional_sections"], list):
        for add_sec in data["additional_sections"]:
            generate_custom_section(doc, add_sec)
            
    # doc_forge post-processing and document finalization
    _finalize_document(doc)
            
    # Save document
    doc.save(output_path)
    return os.path.abspath(output_path)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python report_generator.py <input.json> <output.docx>")
        sys.exit(1)
        
    in_file = sys.argv[1]
    out_file = sys.argv[2]
    try:
        res = generate_report_from_json(in_file, out_file)
        print(f"Report successfully generated at: {res}")
    except Exception as err:
        print(f"Error generating report: {err}", file=sys.stderr)
        sys.exit(1)
