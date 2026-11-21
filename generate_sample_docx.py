import os
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    """Set cell padding in twips (1 pt = 20 twips)."""
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def set_cell_background(cell, fill_hex):
    """Set background color of a cell."""
    tcPr = cell._tc.get_or_add_tcPr()
    # Remove existing shd if any
    for child in list(tcPr):
        if child.tag.endswith('shd'):
            tcPr.remove(child)
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)

def set_cell_vertical_alignment(cell, align='center'):
    val_map = {
        'top': 'top',
        'center': 'center',
        'bottom': 'bottom'
    }
    tcPr = cell._tc.get_or_add_tcPr()
    for child in list(tcPr):
        if child.tag.endswith('vAlign'):
            tcPr.remove(child)
    vAlign = parse_xml(f'<w:vAlign {nsdecls("w")} w:val="{val_map.get(align, "center")}"/>')
    tcPr.append(vAlign)

def set_table_borders(table, color="000000", sz="4", val="single"):
    """Set black borders for all cells in table."""
    tblPr = table._tbl.tblPr
    # Remove existing tblBorders if any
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

def format_cell(cell, text="", font_name="Times New Roman", font_size=10, bold=False, italic=False, 
                align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=None, v_align="center",
                space_before=0, space_after=0, line_spacing=1.0, pad_tb=100, pad_lr=120):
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
    
    if text:
        # Handle multiple lines
        lines = text.split("\n")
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

def set_row_height(row, height_pt):
    trPr = row._tr.get_or_add_trPr()
    trHeight = parse_xml(f'<w:trHeight {nsdecls("w")} w:val="{int(height_pt * 20)}" w:hRule="atLeast"/>')
    trPr.append(trHeight)

def generate_report(output_path):
    doc = Document()
    
    # Page setup - Margins
    sections = doc.sections
    for section in sections:
        section.top_margin = Inches(0.75)
        section.bottom_margin = Inches(0.75)
        section.left_margin = Inches(0.75)
        section.right_margin = Inches(0.75)
        section.page_width = Inches(8.27)  # A4 width
        section.page_height = Inches(11.69) # A4 height
        
    usable_width = 8.27 - 1.5 # 6.77 inches
    
    # Title: POLLUTION LOAD ESTIMATION
    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(12)
    run_title = p_title.add_run("POLLUTION LOAD ESTIMATION")
    run_title.font.name = "Times New Roman"
    run_title.font.size = Pt(12)
    run_title.font.bold = True
    
    # Sub-description
    p_desc = doc.add_paragraph()
    p_desc.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_desc.paragraph_format.space_before = Pt(0)
    p_desc.paragraph_format.space_after = Pt(10)
    run_desc = p_desc.add_run("The pollution load for water, Air and Hazardous waste is estimated considering worst-case scenario.")
    run_desc.font.name = "Times New Roman"
    run_desc.font.size = Pt(11)
    
    HEADER_BG = "D9E2F3"  # Soft steel blue / periwinkle
    TOTAL_BG = "E2EFDA"   # Soft sage green
    
    # -------------------------------------------------------------
    # SECTION 1: Waste water pollution Load:
    # -------------------------------------------------------------
    p_ww = doc.add_paragraph()
    p_ww.paragraph_format.space_before = Pt(6)
    p_ww.paragraph_format.space_after = Pt(6)
    p_ww.paragraph_format.left_indent = Inches(0.25)
    run_ww_bullet = p_ww.add_run("  ")
    run_ww_bullet.font.name = "Wingdings 2"
    run_ww_bullet.font.size = Pt(10)
    run_ww_text = p_ww.add_run("Waste water pollution Load:")
    run_ww_text.font.name = "Times New Roman"
    run_ww_text.font.size = Pt(11)
    run_ww_text.font.bold = True
    
    # Table 1: Wastewater
    # Cols: Sr. No., Products & Utilities, Production (MT/Month), WW Generation (KL/MT), WW Generation (KL/Day), Total Hardness (mg/L), Pollution Load (KG/Day)
    col_widths_1 = [Inches(0.45), Inches(1.72), Inches(1.0), Inches(1.0), Inches(1.0), Inches(0.8), Inches(0.8)]
    table1 = doc.add_table(rows=6, cols=7)
    table1.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table1)
    
    # Row 0: Header
    headers_1 = [
        "Sr.\nNo.",
        "Products & Utilities",
        "Production\n(MT/Month)",
        "WW\nGeneration\n(KL/MT)",
        "WW\nGeneration\n(KL/Day)",
        "Total\nHardness\n(mg/L)",
        "Pollution\nLoad\n(KG/Day)"
    ]
    for j, h in enumerate(headers_1):
        cell = table1.cell(0, j)
        format_cell(cell, h, font_size=9.5, bold=True, bg_color=HEADER_BG, pad_tb=80, pad_lr=60)
        
    # Row 1: Product row
    row1_data = ["1.", "Reactive Dyes -\nReactive Red ME6BL", "20", "3.41", "2.27", "10335", "23.46"]
    for j, val in enumerate(row1_data):
        cell = table1.cell(1, j)
        align = WD_ALIGN_PARAGRAPH.LEFT if j == 1 else WD_ALIGN_PARAGRAPH.CENTER
        format_cell(cell, val, font_size=9.5, align=align, pad_tb=60, pad_lr=60)
        
    # Row 2: Utilities Section Header (Merged across all columns)
    cell_u = table1.cell(2, 0)
    cell_u_end = table1.cell(2, 6)
    cell_u.merge(cell_u_end)
    format_cell(cell_u, "Utilities", font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, pad_tb=40, pad_lr=60)
    
    # Row 3: Boiler
    row3_data = ["2.", "Boiler", "--", "--", "0.62", "30", "0.02"]
    for j, val in enumerate(row3_data):
        cell = table1.cell(3, j)
        align = WD_ALIGN_PARAGRAPH.LEFT if j == 1 else WD_ALIGN_PARAGRAPH.CENTER
        format_cell(cell, val, font_size=9.5, align=align, pad_tb=40, pad_lr=60)
        
    # Row 4: Cooling
    row4_data = ["3.", "Cooling", "--", "--", "1.00", "48", "0.05"]
    for j, val in enumerate(row4_data):
        cell = table1.cell(4, j)
        align = WD_ALIGN_PARAGRAPH.LEFT if j == 1 else WD_ALIGN_PARAGRAPH.CENTER
        format_cell(cell, val, font_size=9.5, align=align, pad_tb=40, pad_lr=60)
        
    # Row 5: Washing
    row5_data = ["4.", "Washing", "--", "--", "1.50", "2400", "3.60"]
    for j, val in enumerate(row5_data):
        cell = table1.cell(5, j)
        align = WD_ALIGN_PARAGRAPH.LEFT if j == 1 else WD_ALIGN_PARAGRAPH.CENTER
        format_cell(cell, val, font_size=9.5, align=align, pad_tb=40, pad_lr=60)
        
    # Row 6: Grand Total
    row_gt = table1.add_row()
    # Merge cells 0 to 2 for "Grand Total"
    cell_gt_start = row_gt.cells[0]
    cell_gt_mid = row_gt.cells[2]
    cell_gt_start.merge(cell_gt_mid)
    
    format_cell(cell_gt_start, "Grand Total", font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=60)
    format_cell(row_gt.cells[3], "--", font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=60)
    format_cell(row_gt.cells[4], "5.39", font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=60)
    format_cell(row_gt.cells[5], "--", font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=60)
    format_cell(row_gt.cells[6], "27.13", font_size=9.5, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, bg_color=TOTAL_BG, pad_tb=40, pad_lr=60)
    
    # Set explicit column widths on all cells
    for row in table1.rows:
        for idx, width in enumerate(col_widths_1):
            # If cells are merged, width is handled by docx/xml, but setting on cells is good practice
            row.cells[idx].width = width

    # -------------------------------------------------------------
    # SECTION 2: Air Pollution Load:
    # -------------------------------------------------------------
    doc.add_paragraph().paragraph_format.space_before = Pt(4) # tiny spacer
    p_air = doc.add_paragraph()
    p_air.paragraph_format.space_before = Pt(8)
    p_air.paragraph_format.space_after = Pt(4)
    p_air.paragraph_format.left_indent = Inches(0.25)
    run_air_bullet = p_air.add_run("  ")
    run_air_bullet.font.name = "Wingdings 2"
    run_air_bullet.font.size = Pt(10)
    run_air_text = p_air.add_run("Air Pollution Load:")
    run_air_text.font.name = "Times New Roman"
    run_air_text.font.size = Pt(11)
    run_air_text.font.bold = True
    
    p_qual = doc.add_paragraph()
    p_qual.paragraph_format.space_before = Pt(2)
    p_qual.paragraph_format.space_after = Pt(6)
    run_qual = p_qual.add_run("Qualitative:")
    run_qual.font.name = "Times New Roman"
    run_qual.font.size = Pt(11)
    run_qual.font.bold = True
    
    # Table 2: Air Pollution
    # Cols: Sr. No., Stack/vent attached to, Stack height (m), working hrs., Pollutant, Air Pollution Control Measure, Emission (mg/Nm3), Flow Rate (m3/Sec), Emission Load (Kg/day)
    col_widths_2 = [Inches(0.4), Inches(1.2), Inches(0.65), Inches(0.65), Inches(0.75), Inches(1.4), Inches(0.8), Inches(0.8), Inches(0.8)]
    table2 = doc.add_table(rows=7, cols=9)
    table2.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table2)
    
    # Headers
    headers_2 = [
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
    for j, h in enumerate(headers_2):
        cell = table2.cell(0, j)
        format_cell(cell, h, font_size=9, bold=True, bg_color=HEADER_BG, pad_tb=70, pad_lr=40)
        
    # Data rows:
    # Row 1 (PM Boiler), Row 2 (SO2 Boiler), Row 3 (NOx Boiler)
    # Row 4 (PM Spray Dryer), Row 5 (SO2 Spray Dryer), Row 6 (NOx Spray Dryer)
    
    # Fill row 1
    format_cell(table2.cell(1, 0), "1", font_size=9.5)
    format_cell(table2.cell(1, 1), "Boiler\n(2.0 TPH)\n(Proposed)", font_size=9)
    format_cell(table2.cell(1, 2), "30", font_size=9.5)
    format_cell(table2.cell(1, 3), "24", font_size=9.5)
    format_cell(table2.cell(1, 4), "PM", font_size=9.5)
    format_cell(table2.cell(1, 5), "MCS + Bag filter,\nAdequate Stack\nHeight", font_size=9)
    format_cell(table2.cell(1, 6), "150", font_size=9.5)
    format_cell(table2.cell(1, 7), "0.589", font_size=9.5)
    format_cell(table2.cell(1, 8), "7.63", font_size=9.5)
    
    # Fill row 2
    format_cell(table2.cell(2, 4), "SO2", font_size=9.5)
    format_cell(table2.cell(2, 6), "262", font_size=9.5)
    format_cell(table2.cell(2, 8), "13.33", font_size=9.5)
    
    # Fill row 3
    format_cell(table2.cell(3, 4), "NOx", font_size=9.5)
    format_cell(table2.cell(3, 6), "92", font_size=9.5)
    format_cell(table2.cell(3, 8), "4.68", font_size=9.5)
    
    # Merge vertical cells for Boiler (rows 1 to 3)
    # Col 0 (Sr. No), Col 1 (Stack), Col 2 (Height), Col 3 (Working hrs), Col 5 (APCM), Col 7 (Flow Rate)
    table2.cell(1, 0).merge(table2.cell(3, 0))
    table2.cell(1, 1).merge(table2.cell(3, 1))
    table2.cell(1, 2).merge(table2.cell(3, 2))
    table2.cell(1, 3).merge(table2.cell(3, 3))
    table2.cell(1, 5).merge(table2.cell(3, 5))
    table2.cell(1, 7).merge(table2.cell(3, 7))
    
    # Fill row 4 (Spray Dryer PM)
    format_cell(table2.cell(4, 0), "2", font_size=9.5)
    format_cell(table2.cell(4, 1), "Hot Air\nGenerator for\nSpray Dryer\n(3 Lakh Kcal/hr.)\n(Proposed)", font_size=8.5)
    format_cell(table2.cell(4, 2), "11", font_size=9.5)
    format_cell(table2.cell(4, 3), "4", font_size=9.5)
    format_cell(table2.cell(4, 4), "PM", font_size=9.5)
    format_cell(table2.cell(4, 5), "MCS", font_size=9.5)
    format_cell(table2.cell(4, 6), "150", font_size=9.5)
    format_cell(table2.cell(4, 7), "0.141", font_size=9.5)
    format_cell(table2.cell(4, 8), "0.31", font_size=9.5)
    
    # Fill row 5 (Spray Dryer SO2)
    format_cell(table2.cell(5, 4), "SO2", font_size=9.5)
    format_cell(table2.cell(5, 6), "262", font_size=9.5)
    format_cell(table2.cell(5, 8), "0.53", font_size=9.5)
    
    # Fill row 6 (Spray Dryer NOx)
    format_cell(table2.cell(6, 4), "NOx", font_size=9.5)
    format_cell(table2.cell(6, 6), "92", font_size=9.5)
    format_cell(table2.cell(6, 8), "0.19", font_size=9.5)
    
    # Merge vertical cells for Spray Dryer (rows 4 to 6)
    table2.cell(4, 0).merge(table2.cell(6, 0))
    table2.cell(4, 1).merge(table2.cell(6, 1))
    table2.cell(4, 2).merge(table2.cell(6, 2))
    table2.cell(4, 3).merge(table2.cell(6, 3))
    table2.cell(4, 5).merge(table2.cell(6, 5))
    table2.cell(4, 7).merge(table2.cell(6, 7))
    
    for row in table2.rows:
        for idx, width in enumerate(col_widths_2):
            row.cells[idx].width = width

    # -------------------------------------------------------------
    # SECTION 3: Hazardous waste Pollution Load:
    # -------------------------------------------------------------
    p_hw = doc.add_paragraph()
    p_hw.paragraph_format.space_before = Pt(10)
    p_hw.paragraph_format.space_after = Pt(4)
    p_hw.paragraph_format.left_indent = Inches(0.25)
    run_hw_bullet = p_hw.add_run("  ")
    run_hw_bullet.font.name = "Wingdings 2"
    run_hw_bullet.font.size = Pt(10)
    run_hw_text = p_hw.add_run("Hazardous waste Pollution Load:")
    run_hw_text.font.name = "Times New Roman"
    run_hw_text.font.size = Pt(11)
    run_hw_text.font.bold = True
    
    # 1. From Process:
    p_hw1 = doc.add_paragraph()
    p_hw1.paragraph_format.space_before = Pt(2)
    p_hw1.paragraph_format.space_after = Pt(6)
    p_hw1.paragraph_format.left_indent = Inches(0.25)
    run_hw1 = p_hw1.add_run("1.  From Process:")
    run_hw1.font.name = "Times New Roman"
    run_hw1.font.size = Pt(11)
    run_hw1.font.bold = True
    
    # Table 3: Hazardous waste From Process
    # Cols: Sr. No., Product, Production (MT/Month), Name of Hazardous waste, Category And Schedule as per HW Rules, Qty. of HW. (MT/MT), Qty. of HW (MT/Annum)
    col_widths_3 = [Inches(0.45), Inches(1.3), Inches(1.0), Inches(1.1), Inches(1.2), Inches(0.85), Inches(0.87)]
    table3 = doc.add_table(rows=2, cols=7)
    table3.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table3)
    
    headers_3 = [
        "Sr.\nNo.",
        "Product",
        "Production\n(MT/Month)",
        "Name of\nHazardous\nwaste",
        "Category\nAnd Schedule\nas per\nHW Rules",
        "Qty. of\nHW.\n(MT/MT)",
        "Qty. of HW\n(MT/Annum)"
    ]
    for j, h in enumerate(headers_3):
        cell = table3.cell(0, j)
        format_cell(cell, h, font_size=9.5, bold=True, bg_color=HEADER_BG, pad_tb=70, pad_lr=40)
        
    row1_t3 = ["1", "Auxiliaries &\nChemicals:\nDyeing\nAuxiliaries", "350.00", "Process\nWaste", "SCH.I/26.1", "0.005", "21.11"]
    for j, val in enumerate(row1_t3):
        cell = table3.cell(1, j)
        align = WD_ALIGN_PARAGRAPH.LEFT if j == 1 else WD_ALIGN_PARAGRAPH.CENTER
        format_cell(cell, val, font_size=9.5, align=align, pad_tb=60, pad_lr=40)
        
    for row in table3.rows:
        for idx, width in enumerate(col_widths_3):
            row.cells[idx].width = width

    # -------------------------------------------------------------
    # SECTION 4: 2. Hazardous waste from ETP
    # -------------------------------------------------------------
    p_hw2 = doc.add_paragraph()
    p_hw2.paragraph_format.space_before = Pt(14)
    p_hw2.paragraph_format.space_after = Pt(6)
    p_hw2.paragraph_format.left_indent = Inches(0.25)
    run_hw2 = p_hw2.add_run("2.  Hazardous waste from ETP")
    run_hw2.font.name = "Times New Roman"
    run_hw2.font.size = Pt(11)
    run_hw2.font.bold = True
    
    # Table 4: Hazardous waste from ETP
    # Cols: Sr. No., Name of Treatment, Name of Hazardous waste, Category And Schedule as per HW Rules, Qty of Wastewater (KLD), Sludge Qty. (MT/Day), Sludge Qty. (MT/KL), Sludge Qty. (MT/YEAR)
    col_widths_4 = [Inches(0.45), Inches(1.05), Inches(1.05), Inches(1.15), Inches(1.0), Inches(0.85), Inches(0.85), Inches(1.1)]
    table4 = doc.add_table(rows=2, cols=8)
    table4.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(table4)
    
    headers_4 = [
        "Sr.\nNo.",
        "Name of\nTreatment",
        "Name of\nHazardous\nwaste",
        "Category\nAnd Schedule\nas per HW\nRules",
        "Qty of\nWastewater\n(KLD)",
        "Sludge\nQty.\n(MT/Day)",
        "Sludge\nQty.\n(MT/KL)",
        "Sludge Qty.\n(MT/YEAR)"
    ]
    for j, h in enumerate(headers_4):
        cell = table4.cell(0, j)
        format_cell(cell, h, font_size=9.5, bold=True, bg_color=HEADER_BG, pad_tb=70, pad_lr=40)
        
    row1_t4 = ["1", "ETP", "ETP\nSludge", "SCH.I/\n35.3", "5.39", "0.11", "0.02", "40.15 ~ 41"]
    for j, val in enumerate(row1_t4):
        cell = table4.cell(1, j)
        format_cell(cell, val, font_size=9.5, align=WD_ALIGN_PARAGRAPH.CENTER, pad_tb=60, pad_lr=40)
        
    for row in table4.rows:
        for idx, width in enumerate(col_widths_4):
            row.cells[idx].width = width

    # Save
    doc.save(output_path)
    print(f"Successfully saved to {output_path}")

if __name__ == "__main__":
    out_dir = r"f:\EIA\PollutionLoad"
    os.makedirs(out_dir, exist_ok=True)
    out_file = os.path.join(out_dir, "Pollution_Load_Report_Reproduction.docx")
    generate_report(out_file)
