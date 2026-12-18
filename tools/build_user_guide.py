"""Validate the user-maintained routing Word manual without rewriting it.

The embedded original content is historical, not the authoritative guide.
Use --rebuild --output NEW_FILE only to export that original content separately;
it does not contain the user's deletions or the revised navigation.

Provenance (not included in the document): reviewed 2026-12-16 against cli.py;
model/requests.py, entities.py, enums.py, result.py; pipelines/run.py, recipes.py,
workbook.py, change.py, change_import.py, cycle_time_columns.py; layouts/catalog.py
and select.py; steps/routing.py, components.py, production_version.py;
sap/session.py and screens/operations.py, ca02.py, mm02.py; opc/cycle_time.py;
docs/operation_layouts.md, operation_values.md, idealcycletime.md.
Current behavior takes precedence over historical documentation. No application
modules are imported and no database, SAP session, or credentials are accessed.
The portable executable is delivered separately; commands describe its CLI contract,
not an executable validated by this document build. IE acceptance remains outstanding.
"""

from pathlib import Path
import argparse
import re
from zipfile import ZipFile

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "docs" / "Routing_User_Guide.docx"
STATUS = "DRAFT FOR IE REVIEW"
CHECKED = "2026-12-16"
NAVY = "17365D"
TEAL = "146C78"
EXPECTED_SECTIONS = []


def shade(cell, fill):
    element = OxmlElement("w:shd")
    element.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(element)


def field(paragraph, instruction):
    element = OxmlElement("w:fldSimple")
    element.set(qn("w:instr"), instruction)
    paragraph._p.append(element)


def paragraph(document, text, style=None):
    return document.add_paragraph(text, style)


def note(document, title, text):
    block = document.add_paragraph()
    block.paragraph_format.space_before = Pt(7)
    block.paragraph_format.space_after = Pt(9)
    block.add_run(title + "  ").bold = True
    block.add_run(text)
    properties = block._p.get_or_add_pPr()
    fill = OxmlElement("w:shd")
    fill.set(qn("w:fill"), "EAF3F5")
    properties.append(fill)


def table(document, headers, rows, widths=None):
    grid = document.add_table(rows=1, cols=len(headers))
    grid.alignment = WD_TABLE_ALIGNMENT.CENTER
    grid.autofit = False
    grid.style = "Table Grid"
    widths = widths or ([2.0, 4.9] if len(headers) == 2 else [1.8, 1.05, 4.05])
    for column, width in zip(grid.columns, widths):
        column.width = Inches(width)
    for cell, label in zip(grid.rows[0].cells, headers):
        cell.text = label
        shade(cell, NAVY)
        for run in cell.paragraphs[0].runs:
            run.font.color.rgb = RGBColor.from_string("FFFFFF")
            run.bold = True
    repeat = OxmlElement("w:tblHeader")
    grid.rows[0]._tr.get_or_add_trPr().append(repeat)
    for index, values in enumerate(rows):
        row = grid.add_row()
        for cell, text in zip(row.cells, values):
            cell.text = str(text)
            if index % 2 == 0:
                shade(cell, "F1F5F9")
    for row in grid.rows:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for cell, width in zip(row.cells, widths):
            cell.width = Inches(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            properties = cell._tc.get_or_add_tcPr()
            margins = OxmlElement("w:tcMar")
            for edge in ("top", "bottom", "left", "right"):
                margin = OxmlElement("w:" + edge)
                margin.set(qn("w:w"), "85")
                margin.set(qn("w:type"), "dxa")
                margins.append(margin)
            properties.append(margins)
            for block in cell.paragraphs:
                block.paragraph_format.space_after = Pt(3)
                block.paragraph_format.space_before = Pt(2)
                block.paragraph_format.line_spacing = 1.04
                for run in block.runs:
                    run.font.size = Pt(9.5)
    document.add_paragraph().paragraph_format.space_after = Pt(0)
    return grid


def page(document, title, subtitle=""):
    EXPECTED_SECTIONS.append(title)
    heading = document.add_heading(title, 1)
    heading.paragraph_format.page_break_before = True
    if subtitle:
        paragraph(document, subtitle, "Subtitle")


def command(document, text):
    block = paragraph(document, text)
    block.paragraph_format.space_before = Pt(4)
    block.paragraph_format.space_after = Pt(7)
    for run in block.runs:
        run.font.name = "Consolas"
        run.font.size = Pt(9)


def configure(document):
    section = document.sections[0]
    section.page_width, section.page_height = Inches(8.27), Inches(11.69)
    section.top_margin, section.bottom_margin = Inches(0.78), Inches(0.72)
    section.left_margin, section.right_margin = Inches(0.68), Inches(0.69)
    section.header_distance, section.footer_distance = Inches(0.3), Inches(0.3)
    styles = document.styles
    normal = styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(10.5)
    normal.paragraph_format.space_after = Pt(7)
    normal.paragraph_format.line_spacing = 1.08
    for name, size, color in (("Title", 34, NAVY), ("Heading 1", 21, NAVY),
                              ("Heading 2", 13, TEAL), ("Subtitle", 12, TEAL)):
        styles[name].font.name = "Calibri"
        styles[name].font.size = Pt(size)
        styles[name].font.color.rgb = RGBColor.from_string(color)
    header = section.header.paragraphs[0]
    header.text = "ROUTING  |  SAP OPERATIONS                                      " + STATUS
    header.runs[0].font.size = Pt(8)
    header.runs[0].font.color.rgb = RGBColor.from_string(NAVY)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("Facts checked " + CHECKED + "  |  Page ")
    field(footer, "PAGE")
    footer.add_run(" of ")
    field(footer, "NUMPAGES")
    for run in footer.runs:
        run.font.size = Pt(8)
    document.core_properties.title = "Routing User Guide - SAP Main Operations"
    document.core_properties.subject = STATUS
    document.core_properties.author = "Routing Operations"
    document.core_properties.keywords = "Routing, SAP, IE review, business manual"


def build(output):
    output = Path(output).resolve()
    if output == OUTPUT.resolve() or output.exists():
        raise FileExistsError("Historical rebuild requires a new, separate output file")
    EXPECTED_SECTIONS.clear()
    document = Document()
    configure(document)
    paragraph(document, "BUSINESS USER MANUAL", "Subtitle")
    document.add_heading("Routing\nUser Guide", 0)
    paragraph(document, "SAP main operations", "Subtitle")
    paragraph(document, "Add  |  Delete  |  Assign Components  |  Change")
    note(document, STATUS, "Facts checked 2026-12-16 against current application behavior and existing operating records. This is not an IE approval or a live SAP acceptance-test certificate.")
    paragraph(document, "For Industrial Engineering (IE), routing request owners, and authorized SAP operators using the portable Windows delivery.")
    document.add_heading("Read this first", 2)
    paragraph(document, "Use the guide to prepare a request, review a plan, perform approved SAP work, and reconcile results. A dry run changes the workbook but not SAP. An execution can save some work before a later step fails.")
    table(document, ["Find what you need", "Section"], [
        ("Safe start and command selection", "1-3"),
        ("Add, Delete and Assign Components", "4-7"),
        ("Change and request-form import", "8-10"),
        ("Exact layouts, quantities and reference rates", "11-16"),
        ("Results, retry, fictional examples and review gates", "17-20"),
    ])
    paragraph(document, "Scope: run, run-change, import-change and change-template. Standalone checking and external-system maintenance workflows are outside this manual. No separate Excel guide is included.")

    page(document, "1. Safe start", "Before every approved SAP run")
    for text in [
        "Confirm IE approval for the request, department, material, resource, tool, BOM choice and exact routing layout. Delete requires explicit business approval for both inactivation and production-version removal.",
        "Keep a dated backup of the request workbook. Use a local, writable .xlsx copy. Close it in Excel and keep it closed for planning and execution. A save failure can leave SAP work completed without a matching workbook record.",
        "Confirm the intended SAP system, client, user and plant. Leave only the intended session available: the application uses the first session of the first open connection, not necessarily the window in front. If uncertain, stop and ask support.",
        "Start from a clean SAP screen with no pending changes or unexpected dialogs. Do not type, navigate, open another transaction or share the selected SAP session while the run is working.",
        "Confirm the operator's SAP number format accepts a decimal point. Use literal numeric workbook values and fractions for ME/MU. Do not assume invalid or implausible values will always be rejected.",
        "Plan first, review the workbook, then close it again before execution. Use a small approved row selection for first use of a layout. A layout match is not proof of business correctness.",
    ]:
        paragraph(document, text, "List Number")
    note(document, "Planning is not offline.", "A dry run reads planning/reference information and updates the workbook. It does not operate SAP GUI. Data availability and freshness still matter; the plan may differ when execution replans.")
    note(document, "No all-or-nothing guarantee.", "Routing, component allocation and production versions save separately. A reset discards pending edits only; it does not undo earlier saves. Always reconcile partial results before retrying.")

    page(document, "2. Commands", "Windows PowerShell in the delivered routing folder")
    paragraph(document, "Use the delivered routing.exe. Quotes are required around file or sheet names containing spaces. Replace the fictional filenames below with your approved workbook. Removing --dry-run authorizes SAP execution for the selected rows.")
    table(document, ["Command", "Business purpose"], [
        ("run", "Plan or execute Add, Delete and Assign Components requests."),
        ("run-change", "Plan or execute Change requests; also write reference-rate columns."),
        ("import-change", "Convert a Before/After request form to a separate flat Change workbook. No SAP work."),
        ("change-template", "Create a blank Change workbook. Choose a new filename; an existing destination can be overwritten."),
    ])
    command(document, r'.\routing.exe run ".\Approved requests.xlsx" --dry-run')
    command(document, r'.\routing.exe run ".\Approved requests.xlsx" --rows 2-4 --slow')
    command(document, r'.\routing.exe run-change ".\Approved change.xlsx" --dry-run')
    command(document, r'.\routing.exe run-change ".\Approved change.xlsx" --rows 2')
    table(document, ["Option", "Meaning / caution"], [
        ("--rows 2-4 or --rows 2,5,8", "Physical Excel row numbers; row 1 is the header. No row selection means all request rows."),
        ("--sheet \"Requests\"", "Select the exact request sheet. Default: first sheet other than Plan or Run log."),
        ("--only add / delete /\n\"assign components\"", "run only: restrict the action. Prefer a separately reviewed Change workbook for changes."),
        ("--phase routing / components / pv", "run only: restrict work. Repeat --phase as needed; order remains routing, components, pv. Use only for an approved recovery or staged run."),
        ("--slow", "Adds a short delay after SAP actions. It does not request approval before each action."),
        ("--dry-run", "Plan and write workbook outputs without operating SAP. Review Plan; do not treat old RESULT cells as results of the dry run."),
    ])
    paragraph(document, "Without a filename, run, run-change and import-change prompt for a path. Always review row results and Run log, even if the command returns normally.")

    page(document, "3. Workbook rules", "Use exact headers; keep the request contiguous")
    table(document, ["Rule", "How to prepare"], [
        ("Header row", "Flat run and run-change workbooks: exact column names on row 1, data from row 2. No title rows, merged headers or duplicate headers."),
        ("No blank gaps", "A completely blank request row ends reading. Do not leave blank rows inside the request area. The original import form has a different two-row header; see section 10."),
        ("Literal numbers only", "Enter numeric values, not Excel formulas. Paste approved calculation results as values. A formula cell is not a supported routing input."),
        ("Identifiers", "Keep Material, Resource, Tool, group and reference identifiers as text. Preserve spelling and meaningful characters. Use actual SAP work-center identifiers, not descriptions."),
        ("Departments", "Use AS (assembly), PLT (plating), STP (stamping), MD (molding). MD_SORTING is a selected layout, not a Dept value."),
        ("ME / MU", "Efficiency = ME; Utilization = MU. Enter 0.85 for 85%, never 85. An imported percent-formatted cell must actually store 0.85."),
        ("Positive quantities", "Business review must confirm positive Capacity and sorting capacity, and a positive whole-number Tool Cavity where used. Do not rely on automatic validation alone."),
        ("Output columns", "Keep result and routing-key columns for continuation. Do not copy Done cells into a new business request. Do not use the old progress column to control retries."),
        ("Plan and Run log", "Plan is replaced on each run; Run log is appended. Save a dated copy when a reviewed plan or history must be retained."),
    ])
    document.add_heading("Header classifications used below", 2)
    paragraph(document, "Required: fill for every row of that action. Conditional: fill when the stated business condition applies. Optional: a stated default or unchanged behavior applies. Output: written by the application; do not use it as an instruction.")
    note(document, "Target is not reference.", "group + group counter identify the routing being worked on. refer_material + refer_group + refer_gc identify a routing to copy for Add. Do not interchange them.")

    page(document, "4. Add: headers", "Action = Add; one row per requested routing")
    table(document, ["Header", "Category", "Meaning / rule"], [
        ("Action", "Required", "Add."),
        ("Dept", "Required", "AS, PLT, STP or MD."),
        ("Material", "Required", "Target material to receive the routing."),
        ("Resource", "Required", "Target production machine / work center."),
        ("Capacity", "Required", "Approved hourly base quantity. MD/STP: shots per hour; AS/PLT: agreed operation quantity per hour. See section 15."),
        ("Tool", "Conditional", "Required for MD, MD_SORTING and STP. Optional for PLT; no tool row is written in AS/PLT layouts."),
        ("Tool Cavity", "Conditional", "Required positive integer for MD, MD_SORTING and STP. For AS/PLT, use blank or 1 unless IE approves the reference-rate interpretation."),
        ("Sorting/ Lubricant", "Conditional", "For MD sorting/lubricant routing, the actual YMHI work center. Blank selects the no-sorting shape."),
        ("Sorting/ Lubricant Capacity", "Conditional", "Required if Sorting/ Lubricant is filled; sorting pieces per hour."),
        ("refer_material", "Conditional", "Explicitly selected source material, especially when the target has no task list. Blank uses the target material."),
        ("refer_group; refer_gc", "Conditional", "Fill both to select one exact source routing. Never fill only one. With refer_material blank, these refer to the target material."),
        ("Efficiency; Utilization", "Optional", "ME/MU fractions. MD/STP: nonblank values are written to machine and tool details; blanks keep copied values. AS/PLT: not written to SAP by these layouts."),
        ("Alt Bom", "Optional", "Blank defaults to 1. Use an approved number (also B2 / 02) or ALL BOM for all active alternatives."),
        ("Assign Components", "Optional", "Blank = yes. No disables allocation for this Add row. PLT Add does not allocate components even when yes."),
        ("group; group counter", "Optional /\noutput", "Normally blank on a new Add; returned target key is written after results. Existing keys affect targeting; never enter the copy-source key here."),
        ("RESULT_ROUTING;\nRESULT_COMPALLOC; RESULT_MM02", "Output", "Separate routing, component and production-version outcomes. Other outputs are listed in section 17."),
    ])

    page(document, "5. Add: workflow and references", "Copy only a reviewed, compatible routing")
    for text in [
        "Prepare the row and run --dry-run. The target is matched by material and the requested work centers, or by an explicit target key. Blank Sorting/ Lubricant means no sorting step for Add.",
        "If a matching routing already exists, creation is skipped and later eligible component / production-version work can still be planned. An inactive match is not automatically reactivated; resolve the deletion flag with IE before proceeding.",
        "Review the selected source in Plan and COPY_FROM_PLANNED. A normal source must be status 4, not deletion-flagged, non-trial, and an exact match to the requested layout and sorting shape.",
        "Execute only the reviewed rows. CA01 copies the source, changes the target fields, sets routing status 4 and saves. It then performs eligible component allocation in CA02 and production-version work in MM02.",
        "Check all applicable result columns and the resulting SAP routing / versions. Add can finish only some of its business work; do not read RESULT_ROUTING alone as whole-row completion.",
    ]:
        paragraph(document, text, "List Number")
    document.add_heading("When the material has no task list", 2)
    paragraph(document, "The row waits with 'no task list' unless you explicitly choose another source material in refer_material. Do not guess a related material. Ask IE to select and verify a compatible source; add refer_group and refer_gc together when a specific source is required. refer_material alone allows selection within that chosen material, not a search of other materials.")
    paragraph(document, "The first target group is proposed as the department letter (A/P/S/M) plus the first seven characters of the target Material. Review that proposal before SAP execution. With an existing target and a different source material, several target groups cause a skip rather than a guessed group.")
    document.add_heading("Production-version behavior", 2)
    paragraph(document, "Add plans missing versions for the target routing and selected BOM alternatives. ALL BOM uses active alternatives. A single inactive BOM choice raises a warning for version creation rather than always blocking it: stop for review. Existing trial targets are skipped for version creation. Do not assume the same protection for a newly created trial routing; obtain IE/support confirmation before executing that workflow.")
    paragraph(document, "Version text is the routing description plus Bn (for example B1), except STP, which has no BOM suffix. Text is limited to 40 characters; the material segment may be removed to fit. If still too long, resolve with IE. Version numbering is automatic.")
    note(document, "Repeated Add rows", "Later rows with the same Material, Resource, Tool and sorting work center are skipped as duplicate requests, even when other values differ. Consolidate the approved BOM choice rather than using duplicate Add rows for different alternatives.")

    page(document, "6. Delete", "Inactivate a routing and remove its linked production versions")
    table(document, ["Header", "Category", "Meaning / rule"], [
        ("Action", "Required", "Delete."),
        ("Dept; Material; Resource", "Required", "Approved department, material and resource. Resource is still required with an explicit routing key."),
        ("Tool", "Conditional", "Fill to distinguish the intended tool-specific routing."),
        ("Sorting/ Lubricant", "Conditional", "Fill for the intended sorting routing. Blank matches only a routing without a sorting step when no key is given."),
        ("group; group counter", "Conditional /\noutput", "Fill both when matching is ambiguous; recommended for controlled deletion. An explicit key takes precedence over work-center matching."),
        ("Capacity; Alt Bom;\nAssign Components", "Not used", "Not Delete controls. Delete targets all linked production versions of the selected routing, not just an Alt Bom choice."),
        ("RESULT_ROUTING", "Output", "Outcome of setting deletion flag and status 1."),
        ("RESULT_MM02", "Output", "Outcome of removing linked production versions."),
        ("ACTIVE_ALT_BOMS; RESULT_INPUT", "Output", "Reference alternatives and input problems, if present. See section 17."),
    ])
    paragraph(document, "Optional business inputs beyond the listed identifiers are not needed for Delete. Do not use reference-copy fields to select a deletion target.")
    for text in [
        "Confirm the exact material, group and counter with IE and obtain approval for version removal. Run a dry run and inspect Target routing and Existing versions in Plan.",
        "Execute approved rows. CA02 ticks the deletion flag and sets status 1; this is inactivation, not physical erasure of the routing.",
        "MM02 removes the versions linked to that routing by version number. A text mismatch or unexpected deletion result stops that step for review. Other routing versions are not intended targets.",
        "Verify both results. An already-inactive routing may still have versions to remove. A failed routing step blocks later version work, but an inactivation save is not rolled back if MM02 fails.",
    ]:
        paragraph(document, text, "List Number")
    note(document, "No automatic undo", "Restoring a routing and its production versions requires a separately reviewed recovery. Do not switch a completed Delete row to Add or clear its Done cells as an undo method.")

    page(document, "7. Assign Components", "Allocate currently unassigned BOM components in CA02")
    table(document, ["Header", "Category", "Meaning / rule"], [
        ("Action", "Required", "Assign Components."),
        ("Dept; Material; Resource", "Required", "Approved department, material and target resource."),
        ("Tool", "Conditional", "Fill for tool-specific targeting."),
        ("Sorting/ Lubricant", "Conditional", "Fill for sorting routing. Blank means no sorting step when matching without a key."),
        ("group; group counter", "Conditional /\noutput", "Fill both to resolve several matches. Confirm the key belongs to the intended material and routing."),
        ("Alt Bom", "Optional", "Blank = 1; approved alternative number or ALL BOM. Allocation requires active alternatives."),
        ("Assign Components", "Not used", "This switch controls Add only; setting No does not disable an Assign Components action."),
        ("RESULT_COMPALLOC", "Output", "BOM alternatives completed; detailed counts are in Run log."),
        ("ACTIVE_ALT_BOMS; RESULT_INPUT", "Output", "Active alternatives and input problems. Other common outputs: section 17."),
    ])
    paragraph(document, "Plan the target and alternatives, then execute the approved rows. This action neither creates a routing nor creates production versions. Inactive targets are skipped. Already allocated components are not reassigned.")
    table(document, ["Unassigned component description", "Destination operation"], [
        ("Contains carton, sheet, bag, silica, bubble or box", "0030. Text matching is case-insensitive and keyword-based; review unusual descriptions."),
        ("Contains lubricant AND operation 0030 is YMHI or YMHI-1", "0030."),
        ("Everything still unassigned", "0020."),
    ])
    note(document, "0030 is a fixed rule", "On MD_SORTING, 0030 is sorting and final packing is 0040. Packaging still goes to 0030 under the current allocation rule; other YMHI variants do not trigger the special lubricant rule. Obtain IE approval rather than assuming allocation follows the final packing operation.")
    paragraph(document, "Each BOM alternative is saved separately. Failure on a later alternative may leave earlier alternatives saved. For Add, component failure does not itself block MM02; a failed SAP reset stops the run. PLT Add excludes allocation, but an explicit Assign Components request can still plan it: use only after IE confirms BOM readiness.")

    page(document, "8. Change: headers", "Action = Change; preserve the original identity")
    table(document, ["Header", "Category", "Meaning / rule"], [
        ("Action", "Required", "Change."),
        ("Dept; Material; Resource", "Required", "Current department, material and production resource."),
        ("Tool", "Conditional", "Current tool: required for MD, MD_SORTING and STP."),
        ("group; group counter", "Conditional /\noutput", "Fill both to identify an ambiguous target. Change also checks the production resource and tool against the target operations."),
        ("Unit", "Optional", "Blank = Shot/H. Shot/H, Shot/HR, Shots/H or Pcs/H, Pcs/HR, PC/H accepted. Controls the reference-rate multiplier, not SAP quantity conversion."),
        ("After Resource; After Tool", "Optional", "Blank retains current identity. A different value is not supported and causes a skip, not a move."),
        ("Before Capacity; After Capacity", "Conditional", "Effective After Capacity is required. Blank After takes Before. Fill Before from the approved current state for comparison."),
        ("Before Tool Cavity;\nAfter Tool Cavity", "Conditional", "Effective After cavity is required for MD/STP layouts; positive whole-number pieces per shot."),
        ("Before Efficiency;\nAfter Efficiency", "Optional", "ME fractions. Blank After takes Before; both blank omit that value. Written to MD/STP details, not AS/PLT details."),
        ("Before Utilization;\nAfter Utilization", "Optional", "MU fractions. Same fallback and layout rules as Efficiency."),
        ("Sorting/ Lubricant", "Conditional", "Use to target a specific sorting resource. Actual MD target operations determine MD or MD_SORTING. Blank does not exclude sorting for Change."),
        ("Before Sorting Capacity;\nAfter Sorting Capacity", "Conditional", "Effective After sorting capacity required if Sorting/ Lubricant is filled. If sorting capacity is omitted on a detected MD_SORTING target, that quantity is left unchanged."),
        ("Form No.", "Optional", "Request traceability; not a SAP routing identifier."),
        ("RESULT_ROUTING; RESULT_INPUT", "Output", "Routing outcome and input errors."),
        ("OPC_CURRENT_CYCLE_TIME; OPC_AFTER_CYCLE_TIME", "Output", "Reference rates only, not a standard time formula. See section 16."),
    ])

    page(document, "9. Change: workflow", "Change quantities and supported factors, not resource or tool")
    for text in [
        "Start from a Change template or import the approved form. Keep the current Resource and Tool. Fill Before values from a reviewed current-state record and After values for the authorized changes.",
        "Run run-change with --dry-run. Review target, layout, Before comparison and effective After values. The comparison uses available planning data, not a fresh field-by-field read of SAP immediately before saving.",
        "Resolve 'before ...' mismatches with IE; do not change Before merely to bypass the safeguard. A value difference of 0.001 or more counts as a mismatch. Blank Before values are not compared, reducing the protection.",
        "Execute the approved selection. CA02 updates supported base quantities, cavity and ME/MU fields for that layout. It does not intentionally change work centers, operation texts or setup values. SAP-mandated missing setup prompts can still be filled.",
        "Review RESULT_ROUTING and Run log, and verify quantities and conversion in SAP. Reference-rate columns can be populated even when SAP was not changed; they are not proof of success.",
    ]:
        paragraph(document, text, "List Number")
    table(document, ["Condition", "Expected behavior / decision"], [
        ("After blank, Before filled", "Before value is reused. Blank After does not mean erase the SAP value."),
        ("Both optional sides blank", "That value is not written. Complete approved Before information where protection is required."),
        ("After equals Before", "Skipped: nothing to change."),
        ("Planning data already equals After", "Skipped: already changed. Verify freshness before concluding the request is complete."),
        ("Different After Resource or Tool", "Skipped. Ask IE for a separately approved Add/Delete replacement; do not treat it as an in-place move."),
        ("Unsupported layout / inactive target", "Skipped for review. Do not force a different department to bypass the condition."),
    ])
    note(document, "Selection scope", "--rows limits the SAP work and plan. run-change can refresh reference-rate columns for all valid Change rows on the selected sheet, including rows outside --rows. Preserve a backup when comparing outputs.")
    paragraph(document, "run-change performs routing work only: no component allocation or production-version changes. Descriptions and production-version text are not renamed by this command.")

    page(document, "10. Change forms and templates", "Prepare a flat Change workbook without SAP work")
    document.add_heading("Start with a blank template", 2)
    command(document, r'.\routing.exe change-template ".\New change.xlsx"')
    paragraph(document, "The new workbook contains the Change sheet and exact headers in section 8, with no request rows. Choose a new destination name; this command can overwrite an existing workbook.")
    document.add_heading("Import an approved Before/After form", 2)
    command(document, r'.\routing.exe import-change ".\Request form.xlsx" --dept MD')
    command(document, r'.\routing.exe import-change ".\Request form.xlsx" --sheet "Request A" --dept MD -o ".\Reviewed change.xlsx"')
    paragraph(document, "Supported form: Routing, Work Center, Packing update request (4-OE-0001-04), with a Before/After label row directly above headers including No. and Material. The header must be within the first 30 rows. Import stops at the first blank Material; no gaps are allowed.")
    table(document, ["Import rule", "What to review"], [
        ("Sheet selection", "Without --sheet there must be exactly one form sheet containing request rows. Otherwise select the intended sheet explicitly."),
        ("Destination", "Default: <form name> - change.xlsx beside the form. The source is left unchanged when a separate destination is used. Never choose the source as -o."),
        ("Department", "--dept assigns the same department to every imported row. Without it, fill Dept afterward. Split mixed-department requests or review each row manually."),
        ("Fields retained", "Material, current and After Resource/Tool, Capacity, Unit, ME, MU, Tool Cavity; No. becomes Form No.; Action becomes Change."),
        ("Fields not imported", "Packing / SPQ, MM Ratio, breaks, maintenance, print queue, expected completion date and reason. Sorting details and routing keys require manual review and entry when needed."),
        ("Unit and percent review", "One Unit column is retained, preferring the first nonblank unit. Do not use different Before/After units. Confirm ME/MU are numeric fractions and paste literal values."),
    ])
    note(document, "Import is not approval", "Inspect every converted row, especially resource/tool changes, units and Before values. Run a dry run, review Plan, then close the workbook before any SAP execution.")

    page(document, "11. AS and PLT layouts", "Exact overview sequence: three operation rows")
    paragraph(document, "These tables show the accepted operation numbers, control keys and fixed work centers. Resource is the requested production work center; fixed centers are retained from the source. Add and Change require an exact layout match.")
    document.add_heading("AS - assembly", 2)
    table(document, ["Operation", "Control / work center", "Values applied"], [
        ("0010", "PPQM / XQA", "Inspection; copied values retained."),
        ("0020", "PP01 / Resource", "Base quantity = Capacity; Add replaces work center."),
        ("0030", "PP94 / AS_PKGA", "Final base quantity = Capacity."),
    ], [0.9, 2.0, 4.0])
    paragraph(document, "Add description: Resource - Material. Components are eligible unless Assign Components = No. No tool sub-operation is created by this layout.")
    document.add_heading("PLT - plating", 2)
    table(document, ["Operation", "Control / work center", "Values applied"], [
        ("0010", "PPQM / XQA", "Inspection; copied values retained."),
        ("0020", "PP01 / Resource", "Base quantity = Capacity; Add replaces work center."),
        ("0030", "PP94 / OPMINS", "Final base quantity = Capacity."),
    ], [0.9, 2.0, 4.0])
    paragraph(document, "Add description: Resource - Material - Tool, omitting a blank Tool. PLT Add omits component allocation because BOM readiness needs separate review. A filled Tool does not add or change a tool operation in this flat layout.")
    note(document, "ME/MU distinction", "Efficiency and Utilization in AS/PLT request rows can affect reference-rate calculations but are not written to SAP operation details by these layouts. Do not use a factor-only Change row to request an unsupported SAP update.")
    paragraph(document, "No automatic standard-time conversion is made. With Capacity = 3000 approved pieces/hour, 0020 and 0030 each receive base quantity 3000. Copied units and standard values require review; see section 15.")

    page(document, "12. STP layout", "Stamping: five overview rows, including the die sub-operation")
    table(document, ["Operation", "Control / work center", "Values applied"], [
        ("0005", "PP07 / TMC", "Toolroom setup; copied values retained."),
        ("0010", "PPQM / XQA", "Inspection; copied values retained."),
        ("0020", "PP01 / Resource", "Base quantity = Capacity; cavity = Tool Cavity; supplied ME and MU. Add replaces machine work center."),
        ("0020/0010", "PPSB / Tool", "Die sub-operation. Same Capacity, cavity, ME and MU as 0020. Add replaces Tool and uses its work-center text."),
        ("0030", "PP94 / OOOMINS\nor OOOOMINS", "Final base quantity = Capacity x Tool Cavity. Retain one of these exact packing centers."),
    ], [0.9, 2.0, 4.0])
    paragraph(document, "Required production inputs: Tool, Capacity in shots/hour and positive whole-number Tool Cavity in pieces/shot. ME/MU are optional fractions; blanks on Add retain copied values.")
    paragraph(document, "Add description: Resource - Material - Tool. The routing description must fit 40 characters. Production-version text uses that description without a Bn suffix for STP.")
    document.add_heading("Quantity example - fictional, not a live request", 2)
    paragraph(document, "Capacity 1000 shots/hour and cavity 4 pieces/shot: machine and die base quantity 1000; final base quantity 4000 pieces for the hourly basis. ME 0.90 and MU 0.80 are written as separate factors; they do not reduce these SAP base quantities.")
    note(document, "Sub-operation is mandatory", "0020/0010 means sub-operation 0010 under operation 0020. It is not the inspection operation 0010. Missing or additional overview rows are not interchangeable with this layout.")
    paragraph(document, "Change updates only supported quantities and factors. It does not replace the die, machine, descriptions or intended setup values. Trial/ZP04 final steps and alternative packing centers outside this table require IE review; they are not accepted substitutes for PP94.")

    page(document, "13. MD layout", "Molding without a sorting / lubricant step")
    table(document, ["Operation", "Control / work center", "Values applied"], [
        ("0005", "PP07 / TMC", "Toolroom setup; copied values retained."),
        ("0010", "PPQM / XQA", "Inspection; copied values retained."),
        ("0020", "PP01 / Resource", "Capacity, cavity and supplied ME/MU. Add also replaces the work center, uses the machine description and sets setup value to 1."),
        ("0020/0010", "PPSB / Tool", "Mold sub-operation: same Capacity, cavity and supplied ME/MU. Add replaces Tool and uses its work-center text."),
        ("0030", "PP94 / OMINS\nor OMMINS", "Final base quantity = Capacity x Tool Cavity. Retain an accepted packing work center."),
    ], [0.9, 2.0, 4.0])
    paragraph(document, "Dept = MD and blank Sorting/ Lubricant select this Add layout. Tool and positive whole-number Tool Cavity are required. Capacity is shots/hour; cavity is pieces/shot. For Change, the actual target operations determine whether MD or MD_SORTING applies.")
    paragraph(document, "Add description: Resource - Material - Tool. Production-version text normally adds Bn. Blank ME/MU on Add retain copied SAP factors; reference-rate defaults can differ, so review both.")
    document.add_heading("Quantity example - fictional, not a live request", 2)
    paragraph(document, "Capacity 900 shots/hour, cavity 8 pieces/shot, ME 0.85 and MU 0.80: machine and mold base quantity 900; final base quantity 7200. ME and MU remain separate SAP fields. The reference-rate calculation is different and is described in section 16.")
    note(document, "Setup and units", "Add sets the MD machine setup value to 1, but that is not a calculation of the standard time for one piece. Confirm the inherited time unit and machine/labor standard values. Missing setup prompts can be filled with 1 H; there is no blanket rewrite of all units.")
    paragraph(document, "Manual molding MC01 variants, extra operations, missing mold sub-operations, different packing centers and trial/ZP04 endings do not fit this exact layout. IE must approve a suitable process rather than bypassing the mismatch.")

    page(document, "14. MD_SORTING layout", "Molding followed by sorting / lubricant treatment")
    table(document, ["Operation", "Control / work center", "Values applied"], [
        ("0005", "PP07 / TMC", "Toolroom setup; copied values retained."),
        ("0010", "PPQM / XQA", "Inspection; copied values retained."),
        ("0020", "PP01 / Resource", "Capacity, cavity and supplied ME/MU. Add also uses machine description and sets setup value 1."),
        ("0020/0010", "PPSB / Tool", "Mold: same Capacity, cavity and supplied ME/MU. Add replaces Tool and uses its work-center text."),
        ("0030", "PP96 / YMHI...", "Sorting work center = Sorting/ Lubricant on Add. Base quantity = Sorting/ Lubricant Capacity (Change: effective After Sorting Capacity)."),
        ("0040", "PP94 / OMINS", "Final base quantity = Capacity x Tool Cavity. Only OMINS is accepted for this layout."),
    ], [0.9, 2.0, 4.0])
    paragraph(document, "Use Dept = MD, not MD_SORTING. Add selects this layout when Sorting/ Lubricant is filled, and requires its capacity. The sorting work center must have the YMHI prefix. Change derives the shape from the existing target; it does not add a sorting operation.")
    paragraph(document, "Add description: Resource - Tool - Sorting/ Lubricant (no Material segment). ME/MU apply to machine and tool details, not as automatic reductions of sorting or final base quantities.")
    document.add_heading("Quantity example - fictional, not a live request", 2)
    paragraph(document, "Capacity 900 shots/hour, cavity 8 pieces/shot and sorting capacity 100000 pieces/hour: 0020 and its mold sub-operation receive 900; 0030 receives 100000; 0040 receives 7200. Sorting capacity is independent, not Capacity x cavity.")
    note(document, "Do not confuse sorting with production", "A YMHI work center at 0020 alone is not a later sorting step. Regrinding, hi-coat, trial and other variants require IE review. Component allocation remains the fixed 0030/0020 rule in section 7, not a 0040 packing rule.")

    page(document, "15. Quantities, units and ME/MU", "SAP base quantities are not the reference-rate outputs")
    table(document, ["Business value", "Rule / unit"], [
        ("Capacity", "MD/STP production base quantity on the hourly basis: shots/hour. AS/PLT: approved operation quantity/hour, commonly pieces/hour; confirm the copied SAP units."),
        ("Tool Cavity", "Whole-number pieces produced per shot. On MD/STP, the operation conversion header quantity is set to the cavity count. Example: 8 PC per 1 CYL; verify the inherited denominator and unit labels."),
        ("MD/STP final base quantity", "Capacity x Tool Cavity: shots/hour x pieces/shot = pieces/hour on the hourly basis. The application writes the resulting quantity, not a per-piece time."),
        ("AS/PLT final base quantity", "Capacity, with no cavity multiplication in the SAP layout."),
        ("Sorting base quantity", "Approved sorting pieces/hour, used as supplied. No cavity, ME or MU multiplier is applied to this SAP quantity."),
        ("Efficiency (ME)", "Dimensionless fraction, for example 0.85 = 85%. Supplied fractions are written to supported machine/tool details as they stand."),
        ("Utilization (MU)", "Dimensionless fraction, for example 0.80 = 80%. Not a percentage number such as 80."),
        ("Standard values and units", "Review setup, machine and labor values and their H units against the approved source. MD Add explicitly sets machine setup to 1; missing setup prompts may be filled with 1 H. Other inherited fields are not universally corrected."),
    ])
    note(document, "Change Unit is not a SAP converter", "Pcs/H suppresses cavity multiplication only for the reference-rate calculation. MD/STP SAP final quantity still uses Capacity x Tool Cavity. Do not submit a pieces/hour Change to a shot-based SAP layout without IE confirming the intended quantities.")
    paragraph(document, "Example: 800 shots/hour x 4 pieces/shot = 3200 pieces/hour. With 1 H as the approved basis, that explains the final base quantity; it does not establish a universally approved standard-time formula. Do not enter 3600 / Capacity, minutes/piece, or an Excel formula in Capacity.")
    paragraph(document, "Neither ME nor MU is automatically multiplied into the SAP base quantities shown in sections 11-14. Reference-rate calculations use different rules and sometimes different fallback factors.")

    page(document, "16. Reference-rate fields", "Information only; business meaning still requires IE confirmation")
    paragraph(document, "IdealCycleTime (Add), OPC_CURRENT_CYCLE_TIME and OPC_AFTER_CYCLE_TIME (Change) can appear in the request workbook. Despite their names, the calculated values are capacity-based reference rates, not a standard time formula or verified seconds-per-piece values. These commands do not update the external system.")
    paragraph(document, "Let C = Capacity x multiplier. Add uses Tool Cavity, defaulting to 1 if blank. Change uses cavity (blank = 1) for Shot/H and multiplier 1 for Pcs/H. When capacity is shots/hour and cavity is pieces/shot, C is pieces/hour; multiplying fractions still gives a rate.")
    table(document, ["Department", "Calculated reference rate / factor source"], [
        ("MD", "C x ME. ME: supplied value, then work-center reference, then 1. Supplied zero counts as blank for this calculation only. MU is not used."),
        ("AS", "C x MU. MU: supplied value, then work-center reference, then 1. ME is not used."),
        ("STP / PLT with Tool", "C x ME x MU. Each factor: supplied value, otherwise 1."),
        ("STP / PLT without Tool", "C x work-center ME x work-center MU. Each missing reference factor defaults to 1; supplied row factors are not used for this case."),
    ])
    paragraph(document, "Results are rounded to whole numbers, with exact halves rounded to the nearest even number (2.5 becomes 2; 3.5 becomes 4). A missing reference factor can silently become 1; verify the business basis rather than accepting a high rate as validated capacity.")
    table(document, ["Field / message", "Interpretation"], [
        ("IdealCycleTime", "Calculated Add reference rate; may be written during a dry run or for a skipped row."),
        ("OPC_CURRENT_CYCLE_TIME", "Stored reference value when one can be identified; messages include not found, several values or OpCenter not read. Its stored unit/meaning is not verified here."),
        ("OPC_AFTER_CYCLE_TIME", "Rate calculated from effective After values; not proof that SAP saved or an external update occurred."),
        ("excluded resource", "Reference-rate exclusion for C_RFE, C_RE or C_FE. Does not certify anything about the SAP result. Previously populated neighboring output cells may remain; do not treat them as fresh."),
    ])
    paragraph(document, "Fictional example: STP, Tool filled, Capacity 1000, cavity 4, ME 0.90, MU 0.80 gives 2880. SAP final base quantity is 4000, not 2880. Obtain IE confirmation of the reference-rate meaning before using it downstream.")

    page(document, "17. Results and workbook outputs", "Read the whole action, not one cell")
    table(document, ["Output", "Business meaning"], [
        ("RESULT_INPUT", "Input problem such as missing Capacity or an unknown Action. Correct the request and review the new Plan; an old error cell may remain after correction."),
        ("RESULT_ROUTING", "Add creation, Delete inactivation or Change outcome."),
        ("RESULT_COMPALLOC", "Component allocation outcome for eligible Add or Assign Components rows."),
        ("RESULT_MM02", "Production-version creation (Add) or deletion (Delete)."),
        ("group; group counter", "Target routing identity returned / retained with results. Keep these for continuation."),
        ("COPY_FROM_PLANNED", "Add copy-source information only. Edit refer_* inputs, not this output, to request a source. Old text may remain if a later plan has no source."),
        ("ACTIVE_ALT_BOMS", "Active production BOM alternatives found for the material, or none. Informational; does not select the alternative."),
        ("IdealCycleTime; OPC_*", "Reference-rate outputs only; see section 16."),
        ("Plan sheet", "Excel row, action, layout, copy source, target, steps, skips, warnings, errors, component BOMs, new-version BOMs and existing versions. Replaced each run."),
        ("Run log sheet", "Timestamp, row, material, step, status and detailed message. Appended as work is recorded; use it to investigate a short RESULT message."),
    ])
    table(document, ["Status", "Meaning / next action"], [
        ("Done", "Treated as final for retry. Still review warnings and save confirmation; it is not an independent audit of SAP."),
        ("Skipped", "Not performed because a condition prevented or made it unnecessary. Replanned on the next run, not permanently final."),
        ("Failed", "Input, planning or execution problem. Some earlier SAP work may already be saved. Investigate before retry."),
        ("Not run / blank", "May indicate a blocked, excluded or not-applicable step. Not run is a summary count and may leave a blank or older cell; check Plan and Run log."),
    ])
    paragraph(document, "Planning handles rows before execution. SAP phases run routing first, then components, then production versions; Delete rows are ordered before other actions within the phase. The workbook is saved after changed rows within a phase, not as one atomic workbook-to-SAP transaction.")

    page(document, "18. Retry and exception decisions", "Reconcile SAP first when the save outcome is uncertain")
    table(document, ["Situation", "Safe business response"], [
        ("Done: save not confirmed", "Add/Delete can record Done without the expected save-success text. The step will not automatically retry. Inspect SAP and Run log; do not clear Done or assume the save failed."),
        ("Change / allocation / MM02 Done", "Review status text and warnings. These outcomes also do not provide a universal independent save confirmation. Verify SAP when any doubt remains."),
        ("Failed after Save / connection loss", "Treat the save as unknown until SAP is checked. A reset cannot reverse a save already accepted. Preserve the workbook and evidence for support."),
        ("Workbook could not save", "Close Excel, preserve the evidence, and compare SAP with the last recorded results before retrying. The latest completed SAP work may be absent from the workbook."),
        ("SAP reset failed / RUN STOPPED", "Run aborts to avoid typing into an unknown screen. Resolve the session and reconcile saved work before continuing."),
        ("Component allocation failed", "Earlier alternatives may be saved. MM02 can still run unless the SAP reset failed. Check both component and version outcomes."),
        ("Several routings match", "IE selects the exact group and group counter. Enter both; do not guess from similar descriptions."),
        ("No task list / no valid source", "Follow section 5: select an approved refer_material and, if needed, the exact reference key. Do not try unrelated materials."),
        ("Material status E...", "All planned work is skipped for E-prefixed status (including E1/E2/E3). Resolve status through the responsible business owner. S1/S2 warnings do not automatically block work."),
        ("Layout / Before mismatch", "IE reconciles the operation sequence or current values. Do not bypass by changing Dept or erasing Before values."),
    ])
    document.add_heading("Controlled continuation", 2)
    paragraph(document, "Keep the same workbook, target keys and Done results. Correct only reviewed inputs, close the file, rerun a dry run for the affected rows, review the new plan, close it again, then execute the same selection. Only Done is retained as final; Skipped and Failed work can be reconsidered. Unchanged skipped inputs normally produce the same reason.")
    note(document, "Changed business intent needs a new request", "Do not edit the meaning of a completed row and expect Done steps to run again. Do not clear results to force work until IE/support has reconciled SAP and authorized the precise recovery.")

    page(document, "19. Fictional worked examples", "Training only - none of these identifiers is a live request")
    paragraph(document, "All materials, machines, tools, reference keys and filenames in these examples are invented placeholders, not verified SAP records. Do not paste them into a production run. The numbers illustrate current behavior, not approved capacity.")
    table(document, ["Scenario", "Illustrative row and expected review"], [
        ("Add MD_SORTING", "Action Add; Dept MD; Material DEMO-MAT-A; Resource DEMO-MC; Tool DEMO-TOOL; Capacity 900; Tool Cavity 8; Efficiency 0.85; Utilization 0.80; Sorting/ Lubricant YMHI-DEMO; Sorting/ Lubricant Capacity 100000; Alt Bom 1. Expected quantities: 900 / 900 / 100000 / 7200. Review source, component 0030 rule and all three outcomes."),
        ("First task list", "For DEMO-MAT-A, IE explicitly chooses refer_material DEMO-REF, refer_group DEMOGRP, refer_gc 2. All must be replaced with real approved identifiers. With no chosen source, expect a no-task-list skip rather than an automatically guessed material."),
        ("Delete one routing", "Action Delete; Dept MD; Material DEMO-MAT-A; Resource DEMO-MC; Tool DEMO-TOOL; group DEMOGRP; group counter 3. Review inactivation plus all linked production versions. Alt Bom is not a deletion filter."),
        ("Assign Components", "Action Assign Components; same approved target identity; Alt Bom ALL BOM. Unassigned 'carton' goes to 0030; unassigned resin goes to 0020. Existing assignments remain. Review each alternative in Run log."),
        ("Change MD capacity", "Action Change; Dept MD; current identities; Unit Shot/H; Before Capacity 900; After Capacity 1000; Before Tool Cavity 8; After Tool Cavity blank; Before Efficiency 0.85; Before Utilization 0.80. Blank After factors and cavity retain Before. New final quantity 8000; calculated MD reference rate 6800."),
    ])
    document.add_heading("Illustrative review-to-run sequence", 2)
    command(document, r'.\routing.exe run-change ".\Approved change.xlsx" --rows 2 --dry-run')
    paragraph(document, "Open the workbook, inspect Plan, resolve issues and obtain the required release. Close the workbook again. Only then execute:")
    command(document, r'.\routing.exe run-change ".\Approved change.xlsx" --rows 2 --slow')
    paragraph(document, "Reopen the workbook only after completion. Confirm the expected SAP state and retain the evidence with the request. A calculated reference value alone is not completion evidence.")

    page(document, "20. IE review and release gates", "Outstanding decisions must stay visible")
    table(document, ["Review gate", "Required confirmation"], [
        ("Exact layouts", "Approve operation order, control keys, packing variants, copying behavior and quantity placement for AS, PLT, STP, MD and MD_SORTING. Current layout records still flag live SAP verification as outstanding; this guide does not declare every layout tested or approved."),
        ("Unsupported variants", "Decide the approved process for manual / multi-step assembly, MC01 molding, group I department ambiguity, extra or missing operations, trial/ZP04, regrinding, hi-coat and unusual packing centers. They are not covered as accepted Add/Change layouts."),
        ("No-task-list creation", "Approve source material and key, the first-group naming proposal and cross-material copying suitability. Never infer permission from similar material numbers."),
        ("Quantities and units", "Confirm the hourly basis, capacity unit, cavity conversion denominator, inherited units and standard values, plus Pcs/H Change behavior. Confirm ME/MU fractions and whether copied factors are appropriate."),
        ("Component allocation", "Approve keyword-based 0030/0020 assignment, including MD_SORTING packaging at 0030 rather than 0040 and lubricant handling limited to YMHI / YMHI-1."),
        ("Reference-rate meaning", "Resolve what IdealCycleTime and OPC_* values are intended to represent and their downstream unit. They currently behave as rates; they are not verified standard times. Approve factor fallbacks, especially missing values defaulting to 1."),
        ("Production versions", "Approve BOM alternatives, STP text without Bn, other text with Bn, warnings and linked-version removal on Delete. Confirm the appropriate organizational context in SAP."),
        ("Operational release", "Validate the delivered executable and intended SAP environment, then complete controlled acceptance and recovery checks. Documentation verification is not end-to-end business acceptance."),
    ])
    document.add_heading("Evidence to retain with a request", 2)
    paragraph(document, "Approved request and owner; reviewed target and source identities; dated plan copy; workbook after execution; relevant Run log entries; SAP confirmation for uncertain saves; IE decisions for any exception. Do not attach passwords or connection secrets.")
    paragraph(document, "Facts checked: 2026-12-16. Basis: current application behavior and existing operating records, reviewed without live SAP or data-system access. Future behavior or newly approved variants require a controlled revision of this manual.")
    note(document, "Release status", STATUS + ". Use only within the organization's approved operating and change-control process.")
    with output.open("xb") as stream:
        document.save(stream)
    validate(output, historical=True)
    return output


def validate(path, historical=False):
    reopened = Document(path)
    headings = [block.text for block in reopened.paragraphs if block.style.name == "Heading 1"]
    expected = EXPECTED_SECTIONS if historical else [
        "1. Open PowerShell/CMD and run the tool",
        "2. Command quick reference",
        "3. Read results and statuses",
        "4. Retry and troubleshooting",
        "5. Input-column explanations",
        "6. Department layouts and formulas",
    ]
    assert headings == expected, "Missing or reordered sections"
    section_ids = [match.group(1) for block in reopened.paragraphs
                   if block.style.name.startswith("Heading")
                   and (match := re.match(r"^(\d+(?:\.\d+)*)\.\s", block.text))]
    assert len(section_ids) == len(set(section_ids)), "Duplicate section numbers"
    texts = [block.text for block in reopened.paragraphs]
    texts.extend(cell.text for grid in reopened.tables for row in grid.rows for cell in row.cells)
    text = "\n".join(texts)
    for reference in re.finditer(r"\bsection\s+(\d+(?:\.\d+)*)(?!\d)", text, re.I):
        target = reference.group(1).rstrip(".")
        assert target in section_ids, f"Broken section reference: {target}"
    if not historical:
        navigation = [(row.cells[0].text, row.cells[1].text)
                      for row in reopened.tables[0].rows[1:]]
        assert navigation == [(title.split(". ", 1)[1], str(index))
                              for index, title in enumerate(headings, 1)], "Stale navigation"
    assert STATUS in text and CHECKED in text
    for required in ("refer_material", "refer_group", "refer_gc", "ALL BOM", "MD_SORTING",
                     "OOOOMINS", "OMMINS", "save not confirmed", "Skipped", "0.85", "Pcs/H"):
        assert required in text, required
    assert not re.search(r"\b(?:python|python-docx|class|pip|SQL)\b|src[/\\]|tools[/\\]", text, re.I)
    for name in ("run", "run-change", "import-change", "change-template"):
        assert ".\\routing.exe " + name in text, name
    for grid in reopened.tables:
        assert grid.rows[0]._tr.find("w:trPr/w:tblHeader", grid.rows[0]._tr.nsmap) is not None
        for row in grid.rows:
            assert row._tr.find("w:trPr/w:cantSplit", row._tr.nsmap) is not None
            assert row.height is None, "Fixed row heights can truncate text"
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        footer_xml = archive.read("word/footer1.xml").decode()
        assert "PAGE" in footer_xml and "NUMPAGES" in footer_xml
    print(f"Validated: {len(headings)} sections, {len(reopened.tables)} tables, {len(text.split())} words")


def validate_word(path):
    """Optional local Word layout check, without changing the saved document.

    This uses a separate Word instance and never touches SAP. It is a pagination
    check, not a screenshot-based visual review or proof of business acceptance.
    """
    import win32com.client

    application = win32com.client.DispatchEx("Word.Application")
    application.Visible = False
    application.DisplayAlerts = 0
    opened = None
    try:
        opened = application.Documents.Open(str(path), ReadOnly=True, AddToRecentFiles=False)
        opened.Repaginate()
        print("WORD_PAGES", opened.ComputeStatistics(2))
        print("WORD_TABLES", opened.Tables.Count)
        for block in opened.Paragraphs:
            if str(block.Style.NameLocal) in ("Heading 1", "Heading 2"):
                print("HEADING_PAGE", block.Range.Information(3), block.Range.Text.strip())
        split_rows = []
        for table_index in range(1, opened.Tables.Count + 1):
            grid = opened.Tables(table_index)
            for row_index in range(1, grid.Rows.Count + 1):
                row = grid.Rows(row_index)
                start = row.Range.Duplicate
                start.Collapse(1)
                end = row.Range.Duplicate
                end.End = end.End - 1
                end.Collapse(0)
                if start.Information(3) != end.Information(3):
                    split_rows.append((table_index, row_index))
        print("SPLIT_ROWS", split_rows)
        assert not split_rows, "A table row crosses a page boundary"
    finally:
        try:
            if opened is not None:
                opened.Close(False)
        finally:
            application.Quit()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--word", action="store_true", help="Check layout using installed Microsoft Word")
    parser.add_argument("--rebuild", action="store_true",
                        help="Export historical content, not the current user-maintained guide")
    parser.add_argument("--output", type=Path, help="New, separate file for a historical rebuild")
    arguments = parser.parse_args()
    if arguments.rebuild:
        if arguments.output is None:
            parser.error("--rebuild requires --output NEW_FILE; the current guide is never overwritten")
        output = build(arguments.output)
    else:
        if arguments.output is not None:
            parser.error("--output requires --rebuild")
        output = OUTPUT
        validate(output)
    print(output)
    if arguments.word:
        validate_word(output)
