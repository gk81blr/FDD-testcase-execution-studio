"""Export test cases to Excel, in the column layout from the team rules (RULES.docx):

  Sheet "Test cases":   Product /Feature | Test case number | Requirement in FDD | Test scenario |
                        Test steps | Expected results   (+ Type, Priority, Test data, Review status)
  Sheet "Traceability": FDD requirement -> test cases that cover it (gaps highlighted)

Written as .xlsx (current Excel format; opens in any Excel version since 2007).
"""

import json

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import config, store

EXCEL_DIR = config.ROOT / "generated" / "excel"
HEADER_FILL = PatternFill("solid", fgColor="1F4E78")
GAP_FILL = PatternFill("solid", fgColor="F8CBAD")
WRAP = Alignment(wrap_text=True, vertical="top")


def _sheet(ws, headers: list[str], rows: list[list], widths: list[int]) -> None:
    ws.append(headers)
    for cell in ws[1]:
        cell.font, cell.fill, cell.alignment = Font(bold=True, color="FFFFFF"), HEADER_FILL, WRAP
    for row in rows:
        ws.append(row)
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.alignment = WRAP
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions


def export(req_id: str) -> str:
    doc = store.load_cases(req_id)
    wb = Workbook()

    ws = wb.active
    ws.title = "Test cases"
    rows = []
    for c in doc["cases"]:
        steps = "\n".join(f"{i}. {s['action']}" for i, s in enumerate(c["steps"], start=1))
        expected = "\n".join(f"{i}. {s['expected']}" for i, s in enumerate(c["steps"], start=1) if s.get("expected"))
        expected = f"{expected}\nOverall: {c['expected_result']}" if expected else c["expected_result"]
        data = ", ".join(f"{f['name']}={f.get('value') if f.get('value') is not None else f.get('rule', 'valid')}"
                         for f in c.get("data_fields", []))
        req = c.get("requirement_ref") or ", ".join(c.get("covers", []))
        if c.get("source_section"):
            req = f"{req} ({c['source_section']})" if req else c["source_section"]
        rows.append([c.get("product", ""), c["id"], req, c["title"], steps, expected,
                     c["type"], c["priority"], data, c.get("review", "draft")])
    _sheet(ws, ["Product /Feature", "Test case number", "Requirement in FDD", "Test scenario", "Test steps",
                "Expected results", "Type", "Priority", "Test data", "Review status"],
           rows, [24, 18, 26, 40, 60, 50, 11, 10, 40, 13])

    tr = wb.create_sheet("Traceability")
    trace = []
    for ac in doc["acceptance_criteria"]:
        covering = [c["id"] for c in doc["cases"] if ac["id"] in c.get("covers", [])]
        trace.append([ac["id"], ac["text"], "\n".join(covering), "Yes" if covering else "NO - gap"])
    _sheet(tr, ["Requirement", "FDD requirement text", "Test cases", "Covered"], trace, [14, 70, 20, 12])
    for row in tr.iter_rows(min_row=2):
        if row[3].value != "Yes":
            for cell in row:
                cell.fill = GAP_FILL

    info = wb.create_sheet("About")
    for k in ("requirement_id", "source", "generated_at", "model", "prompt"):
        info.append([k, str(doc.get(k, ""))])
    info.append(["knowledge_base", json.dumps(doc.get("knowledge_base", ""))])
    info.column_dimensions["A"].width, info.column_dimensions["B"].width = 18, 90

    EXCEL_DIR.mkdir(parents=True, exist_ok=True)
    path = EXCEL_DIR / f"{req_id}_testcases.xlsx"
    wb.save(path)
    print(f"Excel written: {path}  ({len(rows)} cases, {len(trace)} requirements)")
    return str(path)
