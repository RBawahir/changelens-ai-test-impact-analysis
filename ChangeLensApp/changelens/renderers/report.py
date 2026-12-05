"""Render the Test Impact Analysis Report as .docx and .xlsx."""
from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook

from .common import GREEN, GREY, RED, YELLOW, add_table, banner, bullet, j, new_document, xl_sheet

ACTION_FILL = {"Keep": None, "Modify": YELLOW, "Re-baseline": YELLOW, "Retire": GREY}
PRED_FILL = {"fail": RED, "uncertain": YELLOW, "pass": None}
TYPE_FILL = {"Modified": YELLOW, "New": GREEN, "Indirectly impacted": YELLOW, "Deprecated": GREY}


def render_report_docx(r: dict, path: Path) -> Path:
    d = new_document(True, f"{r['product']} | {r['report_id']} | {r['demo_label'] or r['provider'] + ' ' + str(r['model'])}")
    d.add_paragraph(r["title"], style="Title")
    d.add_paragraph(f"{r['cr_title']} — {r['product']} v{r['baseline_version']} → v{r['target_version']}")
    if r["demo_mode"]:
        banner(d, f"{r['demo_label']}. This report was produced by replaying curated agent outputs. Parsing, "
                  "validation, traceability and rendering ran for real; no language model was called and token usage is 0.")
    add_table(d, ["Field", "Value"], [
        ["Report ID", r["report_id"]], ["Change request", f"{r['cr_id']}: {r['cr_title']}"],
        ["Baseline", f"v{r['baseline_version']}"], ["Target", f"v{r['target_version']}"],
        ["Generated", r["generated_at"]], ["Run ID", r["run_id"]],
        ["Provider / model", f"{r['provider']} / {r['model']}"],
        ["Approval status", r["approval"]["status"]],
    ], widths=[2.0, 7.5])

    d.add_heading("1. Executive summary", 1)
    for para in r["executive_summary"].split("\n"):
        if para.strip():
            d.add_paragraph(para.strip())
    for m in r["key_messages"]:
        bullet(d, m)
    s = r["stats"]
    add_table(d, ["Measure", "Count"], [
        ["Change items (CHG)", s["change_items"]], ["Open questions for the product owner", s["ambiguities"]],
        ["Requirements assessed", s["requirements_total"]],
        ["…by impact", ", ".join(f"{k}: {v}" for k, v in s["requirements_by_type"].items())],
        ["Proposed new requirements", s["proposed_requirements"]],
        ["API changes (breaking)", f"{s['api_changes']} ({s['api_breaking']} breaking)"],
        ["New endpoints", s["new_endpoints"]],
        ["Existing test cases assessed", s["test_cases_total"]],
        ["…by action", ", ".join(f"{k}: {v}" for k, v in s["test_case_actions"].items())],
        ["New test cases", s["new_test_cases"]],
        ["Predicted result of unchanged v1.0 tests on v1.1", ", ".join(f"{k}: {v}" for k, v in s["predicted_v10_on_v11"].items())],
    ], widths=[4.0, 5.5])
    d.add_paragraph().add_run("Recommendation: ").bold = True
    d.paragraphs[-1].add_run(r["recommendation"])

    d.add_heading("2. Change request summary and change items", 1)
    d.add_paragraph(r["cr_summary"])
    add_table(d, ["CHG", "Type", "Title", "Description", "Priority"],
              [[c["id"], c["type"], c["title"], c["description"], c["priority"]] for c in r["change_items"]],
              widths=[0.6, 0.9, 1.8, 5.2, 0.9])

    d.add_heading("3. Requirement impact matrix", 1)
    rows, fills = [], []
    for i in r["requirement_impacts"]:
        rows.append([i["req_id"], i["v10_text"][:600], i["change_type"], j(i["chg_ids"]), i["v11_text"] or "—",
                     i["rationale"], f"{i['confidence']}{' (inferred)' if i['inferred'] else ''}"])
        fills.append(TYPE_FILL.get(i["change_type"]))
    add_table(d, ["Req", "v1.0 text", "Change type", "CHG", "v1.1 text (draft)", "Rationale", "Confidence"], rows,
              widths=[0.55, 2.4, 0.9, 0.6, 2.4, 1.9, 0.75], fills=fills, font_size=7)
    if r["proposed_requirements"]:
        d.add_heading("Proposed new requirements (not yet in the PRD)", 2)
        add_table(d, ["ID", "Title", "Text", "Acceptance criteria", "CHG"],
                  [[p["id"], p["title"], p["text"], "\n".join(p["acceptance_criteria"]), j(p["chg_ids"])]
                   for p in r["proposed_requirements"]], widths=[0.6, 1.4, 3.0, 3.6, 0.9], font_size=7.5)

    d.add_heading("4. API impact", 1)
    add_table(d, ["ID", "Endpoint", "Element", "Kind", "Before", "After", "Breaking", "CHG / Req"],
              [[c["impact_id"], f"{c['method']} {c['path']}", c["element"], c["kind"], c["before"], c["after"],
                "BREAKING" if c["breaking"] else "no", f"{j(c['chg_ids'])} / {j(c['req_ids'])}"] for c in r["api_changes"]],
              widths=[0.7, 1.8, 1.1, 0.7, 1.6, 1.8, 0.7, 1.2], fills=[RED if c["breaking"] else None for c in r["api_changes"]],
              font_size=7)
    if r["new_endpoints"]:
        d.add_heading("New endpoints (proposed)", 2)
        add_table(d, ["ID", "Endpoint", "Purpose", "Req", "CHG"],
                  [[n["impact_id"], f"{n['method']} {n['path']}", n["purpose"], j(n["req_ids"]), j(n["chg_ids"])]
                   for n in r["new_endpoints"]], widths=[0.7, 2.6, 4.0, 1.0, 1.2], fills=[GREEN] * len(r["new_endpoints"]))

    d.add_heading("5. Test case impact", 1)
    d.add_paragraph("Action is what happens to the test case in v1.1. 'Predicted' is whether the unchanged v1.0 "
                    "automated test is expected to pass or fail against the v1.1 application; it is scored in the "
                    "prediction check after implementation.")
    acts = r["test_case_actions"]
    add_table(d, ["TC", "Title", "Action", "Reason", "CHG / Req", "Predicted", "Conf."],
              [[a["tc_id"], a["title"], a["action"], a["reason"], f"{j(a['chg_ids'])} / {j(a['req_ids'])}",
                a["predicted_v10_on_v11"], a["confidence"]] for a in acts],
              widths=[0.55, 1.9, 0.8, 3.7, 1.3, 0.7, 0.6],
              cell_fills=[[None, None, ACTION_FILL.get(a["action"]), None, None, PRED_FILL.get(a["predicted_v10_on_v11"]), None]
                          for a in acts], font_size=7)

    d.add_heading("6. Test code impact", 1)
    add_table(d, ["File", "Function", "TC", "Action", "Detail", "Effort (h)"],
              [[i["file"], i["function"], j(i["tc_ids"]), i["action"], i["detail"], i["effort_hours"]]
               for i in r["test_code_impact"]], widths=[1.9, 2.0, 0.9, 1.0, 3.2, 0.6], font_size=7)

    d.add_heading("7. New test cases required", 1)
    add_table(d, ["New ID", "Title", "Technique", "Area", "Req / CHG", "Expected result", "Priority"],
              [[n["new_id"], n["title"], n["technique"], n["area"], f"{j(n['req_ids'])} / {j(n['chg_ids'])}",
                n["expected"], n["priority"]] for n in r["new_test_cases"]],
              widths=[0.6, 2.0, 1.2, 0.45, 1.3, 3.4, 0.6], fills=[GREEN] * len(r["new_test_cases"]), font_size=7)

    d.add_heading("8. Indirect and hidden impacts (not stated in the CR)", 1)
    add_table(d, ["ID", "Impact", "Description", "How it was found", "CHG", "Req", "TC"],
              [[h["id"], h["title"], h["description"], h["how_found"], j(h["chg_ids"]), j(h["req_ids"]), j(h["tc_ids"])]
               for h in r["indirect_impacts"]], widths=[0.55, 1.4, 3.0, 2.2, 0.7, 0.8, 0.9], font_size=7)

    d.add_heading("9. Regression suite selection", 1)
    rg = r["regression"]
    add_table(d, ["Tier", "Test cases"], [
        ["Must run", f"{len(rg['must_run'])}: {j(rg['must_run'])}"],
        ["Should run", f"{len(rg['should_run'])}: {j(rg['should_run'])}"],
        ["Full regression recommended", j(rg["full_regression_recommended"])],
        ["Rationale", rg["rationale"]],
    ], widths=[2.0, 7.5])

    d.add_heading("10. Risk and effort", 1)
    add_table(d, ["CHG", "Likelihood", "Impact", "Level", "Rationale", "Mitigation"],
              [[x["chg_id"], x["likelihood"], x["impact"], x["level"], x["rationale"], x["mitigation"]] for x in r["risks"]],
              widths=[0.6, 0.8, 0.7, 0.6, 3.6, 3.2], fills=[RED if x["level"] == "High" else (YELLOW if x["level"] == "Medium" else None)
                                                          for x in r["risks"]], font_size=7.5)
    e = r["effort"]
    add_table(d, ["Effort", "Hours"], [["Test design", e["design_hours"]], ["Test code", e["code_hours"]],
                                        ["Execution", e["execution_hours"]], ["Total", e["total_hours"]]], widths=[3, 2])
    for a in e["assumptions"]:
        bullet(d, a)

    d.add_heading("11. Ambiguities and open questions for the product owner", 1)
    add_table(d, ["ID", "CHG", "Question", "Why it matters", "Assumption used if unanswered"],
              [[a["id"], j(a["chg_ids"]), a["question"], a["why_it_matters"], a["default_assumption"]] for a in r["ambiguities"]],
              widths=[0.55, 0.8, 2.6, 2.6, 3.0], font_size=7.5)

    d.add_heading("12. Traceability chain: CR → CHG → Req → API → TC → test code", 1)
    add_table(d, ["CHG", "Requirements", "API", "Test cases (action)", "New TCs", "Test code"],
              [[f"{t['chg_id']}: {t['chg_title']}", j(t["requirements"]), j(t["api"]), j(t["test_cases"]),
                j(t["new_test_cases"]), j(t["test_code"])] for t in r["traceability"]],
              widths=[1.5, 1.2, 2.0, 1.8, 1.2, 2.0], font_size=6.5)

    d.add_heading("13. Validation", 1)
    v = r["validation"]
    d.add_paragraph(f"Validator fix loops used: {r['validation_loops']} (maximum 2). Final result: "
                    f"{'PASSED' if v.get('passed') else 'ISSUES REMAIN'}.")
    add_table(d, ["Rule", "Check", "Status", "Issues"],
              [[c["rule"], c["description"], c["status"].upper(), c["issues"]] for c in v.get("checks", [])],
              widths=[0.6, 6.5, 0.9, 0.8], fills=[None if c["status"] == "pass" else RED for c in v.get("checks", [])])
    for h in v.get("history", []):
        bullet(d, f"Loop {h['loop']}: {h['summary']}")
    if r["baseline_gaps"]:
        d.add_heading("Baseline traceability gaps found at ingestion", 2)
        add_table(d, ["Type", "ID", "Detail"], [[g["type"], g["id"], g["detail"]] for g in r["baseline_gaps"]],
                  widths=[2.2, 2.0, 5.3], font_size=7.5)
    else:
        d.add_paragraph("Baseline traceability gaps found at ingestion: none.")

    d.add_heading("14. Approval sign-off", 1)
    ap = r["approval"]
    d.add_paragraph("The Test Case Document is not changed until this report is approved (mandatory Gate 2).")
    add_table(d, ["Role", "Name", "Decision", "Date", "Comment"], [
        ["QA Manager (approver)", ap.get("approver") or "", ap["status"], ap.get("decided_at") or "", ap.get("comment") or ""],
        ["QA Lead", "", "", "", ""], ["Product Owner (ambiguities)", "", "", "", ""],
    ], widths=[2.0, 2.0, 1.5, 1.6, 2.4])
    d.save(str(path))
    return path


def render_report_xlsx(r: dict, path: Path) -> Path:
    wb = Workbook()
    s = r["stats"]
    xl_sheet(wb, "Summary", ["Field", "Value"], [
        ["Report", r["title"]], ["Mode", r["demo_label"] or f"{r['provider']} / {r['model']}"],
        ["Baseline → target", f"v{r['baseline_version']} → v{r['target_version']}"], ["Run ID", r["run_id"]],
        ["Generated", r["generated_at"]], ["Approval", r["approval"]["status"]],
        ["Executive summary", r["executive_summary"]], ["Recommendation", r["recommendation"]],
        ["Change items", s["change_items"]], ["Ambiguities", s["ambiguities"]],
        ["Requirements by impact", "; ".join(f"{k}: {v}" for k, v in s["requirements_by_type"].items())],
        ["API changes / breaking", f"{s['api_changes']} / {s['api_breaking']}"],
        ["Test case actions", "; ".join(f"{k}: {v}" for k, v in s["test_case_actions"].items())],
        ["New test cases", s["new_test_cases"]],
        ["Predicted v1.0-on-v1.1", "; ".join(f"{k}: {v}" for k, v in s["predicted_v10_on_v11"].items())],
        ["Validation", "PASSED" if r["validation"].get("passed") else "ISSUES REMAIN"],
    ], [28, 120], first=True)
    xl_sheet(wb, "Change Items", ["CHG", "Type", "Title", "Description", "Source excerpt", "Acceptance criteria", "Priority"],
             [[c["id"], c["type"], c["title"], c["description"], c["source_excerpt"], "\n".join(c["acceptance_criteria"]), c["priority"]]
              for c in r["change_items"]], [9, 12, 28, 50, 45, 50, 12])
    xl_sheet(wb, "Requirement Impact", ["Impact ID", "Req", "v1.0 text", "Change type", "CHG", "v1.1 text", "Rationale", "Confidence", "Inferred"],
             [[i["impact_id"], i["req_id"], i["v10_text"], i["change_type"], i["chg_ids"], i["v11_text"], i["rationale"], i["confidence"], i["inferred"]]
              for i in r["requirement_impacts"]], [10, 8, 60, 16, 14, 60, 50, 11, 9],
             fills=[TYPE_FILL.get(i["change_type"]) for i in r["requirement_impacts"]])
    xl_sheet(wb, "Proposed Requirements", ["Impact ID", "ID", "Title", "Text", "Acceptance criteria", "CHG"],
             [[p["impact_id"], p["id"], p["title"], p["text"], "\n".join(p["acceptance_criteria"]), p["chg_ids"]]
              for p in r["proposed_requirements"]], [10, 8, 28, 60, 70, 14])
    xl_sheet(wb, "API Impact", ["Impact ID", "Method", "Path", "Element", "Kind", "Before", "After", "Breaking", "Rationale", "CHG", "Req"],
             [[c["impact_id"], c["method"], c["path"], c["element"], c["kind"], c["before"], c["after"], c["breaking"],
               c["rationale"], c["chg_ids"], c["req_ids"]] for c in r["api_changes"]]
             + [[n["impact_id"], n["method"], n["path"], "(new endpoint)", "new", "—", n["purpose"], False, "Proposed", n["chg_ids"], n["req_ids"]]
                for n in r["new_endpoints"]],
             [10, 8, 30, 20, 10, 30, 35, 9, 50, 12, 14],
             fills=[RED if c["breaking"] else None for c in r["api_changes"]] + [GREEN] * len(r["new_endpoints"]))
    xl_sheet(wb, "Test Case Impact", ["Impact ID", "TC", "Title", "Action", "Reason", "CHG", "Req", "Predicted v1.0 on v1.1",
                                      "Prediction reason", "Confidence"],
             [[a["impact_id"], a["tc_id"], a["title"], a["action"], a["reason"], a["chg_ids"], a["req_ids"],
               a["predicted_v10_on_v11"], a.get("prediction_reason", ""), a["confidence"]] for a in r["test_case_actions"]],
             [10, 8, 36, 12, 60, 14, 14, 12, 50, 10],
             cell_fills=[[None, None, None, ACTION_FILL.get(a["action"]), None, None, None, PRED_FILL.get(a["predicted_v10_on_v11"]), None, None]
                         for a in r["test_case_actions"]])
    xl_sheet(wb, "New Test Cases", ["New ID", "Impact ID", "Title", "Technique", "Area", "Type", "Priority", "Req", "CHG",
                                    "Preconditions", "Steps", "Test data", "Expected", "Ambiguities"],
             [[n["new_id"], n["impact_id"], n["title"], n["technique"], n["area"], n["type"], n["priority"], n["req_ids"],
               n["chg_ids"], n["preconditions"], n["steps"], n["test_data"], n["expected"], n.get("amb_ids", [])]
              for n in r["new_test_cases"]], [9, 10, 36, 20, 6, 12, 9, 14, 14, 30, 50, 35, 50, 12])
    xl_sheet(wb, "Test Code Impact", ["File", "Function", "TC", "Action", "Detail", "Effort (h)"],
             [[i["file"], i["function"], i["tc_ids"], i["action"], i["detail"], i["effort_hours"]] for i in r["test_code_impact"]],
             [34, 40, 18, 16, 70, 10])
    xl_sheet(wb, "Indirect Impacts", ["ID", "Title", "Description", "How found", "CHG", "Req", "TC"],
             [[h["id"], h["title"], h["description"], h["how_found"], h["chg_ids"], h["req_ids"], h["tc_ids"]] for h in r["indirect_impacts"]],
             [8, 30, 70, 50, 14, 16, 20])
    rg = r["regression"]
    xl_sheet(wb, "Regression", ["Tier", "Count", "Test cases"], [
        ["Must run", len(rg["must_run"]), rg["must_run"]], ["Should run", len(rg["should_run"]), rg["should_run"]],
        ["Full regression recommended", "", rg["full_regression_recommended"]], ["Rationale", "", rg["rationale"]]], [26, 8, 120])
    e = r["effort"]
    xl_sheet(wb, "Risk & Effort", ["CHG", "Likelihood", "Impact", "Level", "Rationale", "Mitigation"],
             [[x["chg_id"], x["likelihood"], x["impact"], x["level"], x["rationale"], x["mitigation"]] for x in r["risks"]]
             + [["", "", "", "", "", ""], ["Effort", "Design h", e["design_hours"], "Code h", e["code_hours"], ""],
                ["", "Execution h", e["execution_hours"], "Total h", e["total_hours"], "; ".join(e["assumptions"])]],
             [10, 12, 10, 10, 60, 60])
    xl_sheet(wb, "Ambiguities", ["ID", "CHG", "Question", "Why it matters", "Default assumption"],
             [[a["id"], a["chg_ids"], a["question"], a["why_it_matters"], a["default_assumption"]] for a in r["ambiguities"]],
             [8, 14, 50, 50, 60])
    xl_sheet(wb, "Traceability", ["CHG", "Title", "Requirements", "API", "Test cases", "New TCs", "Test code"],
             [[t["chg_id"], t["chg_title"], t["requirements"], t["api"], t["test_cases"], t["new_test_cases"], t["test_code"]]
              for t in r["traceability"]], [9, 30, 24, 50, 40, 24, 60])
    v = r["validation"]
    xl_sheet(wb, "Validation", ["Rule", "Check", "Status", "Issues"],
             [[c["rule"], c["description"], c["status"], c["issues"]] for c in v.get("checks", [])]
             + [["", f"Loop {h['loop']}", "", h["summary"]] for h in v.get("history", [])]
             + [[g["type"], g["id"], "baseline gap", g["detail"]] for g in r["baseline_gaps"]], [16, 80, 12, 60])
    ap = r["approval"]
    xl_sheet(wb, "Approval", ["Role", "Name", "Decision", "Date", "Comment"],
             [["QA Manager (approver)", ap.get("approver"), ap["status"], ap.get("decided_at"), ap.get("comment")]], [24, 24, 18, 24, 50])
    wb.save(str(path))
    return path
