"""Render Test Case Document v1.1 (.docx + .xlsx) with revision column,
highlighted changed fields, visible retired test cases, change log and an
updated traceability matrix."""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook

from .common import GREEN, GREY, YELLOW, add_table, banner, bullet, j, new_document, xl_sheet

COLS = ["id", "req_ids", "area", "type", "priority", "title", "preconditions", "steps", "test_data", "expected",
        "test_ref", "status", "revision", "action", "changed_fields", "change_ref", "chg_ids"]
HEAD = ["TC ID", "Requirement ID(s)", "Area", "Type", "Priority", "Title", "Preconditions", "Steps", "Test Data",
        "Expected Result", "Automated Test Reference", "Status", "Revision", "Action", "Changed Fields",
        "Change Ref (impact ID)", "CHG"]
FIELD_COL = {"title": 5, "preconditions": 6, "steps": 7, "test_data": 8, "expected": 9}


def _fills(t: dict) -> list[str | None]:
    fills = [None] * len(COLS)
    if t["origin"] == "new":
        return [GREEN] * len(COLS)
    if t["status"] != "Active":
        return [GREY] * len(COLS)
    for f in t["changed_fields"]:
        if f in FIELD_COL:
            fills[FIELD_COL[f]] = YELLOW
    if t["changed_fields"]:
        fills[12] = YELLOW
        fills[13] = YELLOW
    return fills


def render_tcd_xlsx(doc: dict, path: Path) -> Path:
    wb = Workbook()
    cases = doc["test_cases"]
    xl_sheet(wb, "Test Cases", HEAD, [[t.get(c, "") for c in COLS] for t in cases],
             [8, 14, 6, 11, 8, 36, 30, 45, 30, 45, 45, 16, 8, 11, 18, 12, 14],
             cell_fills=[_fills(t) for t in cases], first=True)
    xl_sheet(wb, "Change Log", ["Change ID", "TC ID", "Change", "Fields", "Reason", "Impact ID", "CHG", "CR"],
             [[c["change_id"], c["tc_id"], c["change"], c["fields"], c["reason"], c["impact_id"], c["chg_ids"], c["cr_id"]]
              for c in doc["change_log"]], [10, 8, 13, 30, 70, 10, 14, 8])
    xl_sheet(wb, "Traceability Matrix", ["Requirement ID", "Title", "v1.1 change", "Active test cases", "Retired test cases", "Coverage"],
             [[t["req_id"], t["title"], t["change_type"], t["active_test_cases"], t["retired_test_cases"], t["coverage"]]
              for t in doc["traceability"]], [12, 34, 20, 60, 20, 10])
    old = [t for t in cases if t["origin"] == "baseline" and t["changed_fields"]]
    xl_sheet(wb, "v1.0 vs v1.1", ["TC ID", "Field", "v1.0", "v1.1"],
             [[t["id"], f, t["v10"][f], t[f]] for t in old for f in t["changed_fields"]], [8, 14, 70, 70])
    s = doc["summary"]
    xl_sheet(wb, "Summary", ["Metric", "Value"], [
        ["Document", doc["document"]], ["Mode", doc["demo_label"] or "live LLM"], ["Baseline", f"v{doc['baseline_version']}"],
        ["Change request", doc["cr_id"]], ["Approved report", f"{doc['approved_report']['report_id']} by "
                                                              f"{doc['approved_report']['approver']} at {doc['approved_report']['approved_at']}"],
        ["Total test cases", s["total"]], ["Active", s["active"]], ["Retired (kept, not deleted)", s["retired"]],
        ["Kept unchanged", s["kept"]], ["Modified", s["modified"]], ["Re-baselined", s["rebaselined"]], ["New", s["new"]],
        ["Legend", "Yellow = changed field; green = new test case; grey = retired"],
    ], [30, 80])
    wb.save(str(path))
    return path


def render_tcd_docx(doc: dict, path: Path) -> Path:
    d = new_document(True, f"{doc['product']} | {doc['document']} | {doc['demo_label'] or 'live LLM run'}")
    d.add_paragraph(f"{doc['product']} — Test Case Document v{doc['version']}", style="Title")
    if doc["demo_mode"]:
        banner(d, f"{doc['demo_label']}. Generated from the approved impact report by replaying curated agent output.")
    s = doc["summary"]
    ap = doc["approved_report"]
    add_table(d, ["Field", "Value"], [
        ["Version", f"v{doc['version']} (supersedes v{doc['baseline_version']})"], ["Change request", doc["cr_id"]],
        ["Based on approved report", f"{ap['report_id']} (approved by {ap['approver']} at {ap['approved_at']})"],
        ["Test cases", f"{s['total']} total: {s['active']} active, {s['retired']} retired, {s['kept']} unchanged, "
                       f"{s['modified']} modified, {s['rebaselined']} re-baselined, {s['new']} new"],
        ["Legend", "Yellow = changed field (revision 1.1); green = new test case; grey = retired (kept for history)"],
    ], widths=[2.2, 7.3])

    d.add_heading("1. Change log", 1)
    add_table(d, ["Change", "TC", "Type", "Fields", "Reason", "Impact ID", "CHG"],
              [[c["change_id"], c["tc_id"], c["change"], j(c["fields"]), c["reason"], c["impact_id"], j(c["chg_ids"])]
               for c in doc["change_log"]], widths=[0.6, 0.6, 0.9, 1.4, 4.4, 0.8, 0.9], font_size=7)

    d.add_heading("2. Test cases", 1)
    for t in doc["test_cases"]:
        label = {"new": "NEW", "baseline": ""}[t["origin"]]
        status = t["status"] if t["status"] != "Active" else ""
        d.add_heading(f"{t['id']} — {t['title']}  {label} {status}".strip(), 3)
        fills = _fills(t)
        rows = [
            ["Requirement(s)", j(t["req_ids"])], ["Area / type / priority", f"{t['area']} / {t['type']} / {t['priority']}"],
            ["Revision / action", f"{t['revision']} / {t['action']}{' — ' + t['change_ref'] if t['change_ref'] else ''}"],
            ["Preconditions", t["preconditions"]], ["Steps", t["steps"]], ["Test data", t["test_data"]],
            ["Expected result", t["expected"]], ["Automated test", t["test_ref"]],
        ]
        cf = [None, None, fills[12], fills[6], fills[7], fills[8], fills[9], None]
        if t["status"] != "Active":
            rows.append(["Retired reason", t["retired_reason"]])
            cf.append(GREY)
        if t["origin"] == "new":
            rows.append(["Design technique", t.get("technique", "")])
            cf.append(GREEN)
            cf = [GREEN] * len(rows)
        add_table(d, ["Field", "Value"], rows, widths=[1.8, 7.7], cell_fills=[[None, c] for c in cf], font_size=7.5)
        if t["origin"] == "baseline" and t["changed_fields"]:
            p = d.add_paragraph()
            p.add_run("Was (v1.0): ").bold = True
            p.add_run("; ".join(f"{f}: {t['v10'][f]}" for f in t["changed_fields"]))

    d.add_heading("3. Traceability matrix (v1.1)", 1)
    add_table(d, ["Requirement", "Title", "v1.1 change", "Active test cases", "Retired", "Coverage"],
              [[t["req_id"], t["title"], t["change_type"], j(t["active_test_cases"]), j(t["retired_test_cases"]), t["coverage"]]
               for t in doc["traceability"]], widths=[0.8, 2.2, 1.4, 3.6, 0.8, 0.7], font_size=7.5)
    uncovered = [t["req_id"] for t in doc["traceability"] if t["coverage"] == 0]
    bullet(d, f"Requirements without an active test case: {', '.join(uncovered) if uncovered else 'none'}.")
    d.save(str(path))
    return path
