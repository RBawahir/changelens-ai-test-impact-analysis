"""Reviewer/Validator Agent: deterministic consistency checks. Each issue names
the agent responsible, so the orchestrator can send it back for a fix."""
from __future__ import annotations

from typing import Any

from .base import Agent, AgentContext

NEEDS_ACTIVE_TEST = {"Modified", "New", "Indirectly impacted"}

ANALYSIS_RULES = {
    "V1": "Every change item (CHG) is covered by at least one requirement impact",
    "V2": "Every baseline requirement has exactly one impact row",
    "V3": "Every Modified / New / Indirectly impacted requirement has a non-Keep test action or a new test case",
    "V4": "Every baseline test case has exactly one action (no orphans)",
    "V5": "No invented IDs (requirements, test cases, CHG items, endpoints, test functions)",
    "V6": "Every new test case traces to a requirement and a CHG item",
    "V7": "Every Regression-only requirement has at least one test case kept or modified",
}
TCD_RULES = {
    "T1": "No v1.0 test case was dropped or renumbered",
    "T2": "Test case IDs are unique and new IDs continue the numbering",
    "T3": "Every active v1.1 requirement has at least one active test case",
    "T4": "Every change log entry links to an impact ID in the approved report",
    "T5": "Every retired test case is marked with the CR and a reason",
}


def _issue(rule, agent, ids, detail, severity="error"):
    return {"rule": rule, "severity": severity, "agent": agent, "ids": ids, "detail": detail}


def validate_analysis(b: dict, cr: dict, ri: dict, api: dict, tci: dict, tcode: dict) -> dict[str, Any]:
    issues: list[dict] = []
    base_reqs = {r["id"] for r in b["requirements"]}
    proposed = {p["id"] for p in ri.get("proposed_requirements", [])}
    all_reqs = base_reqs | proposed
    chg_ids = {c["id"] for c in cr["items"]}
    base_tcs = {t["id"] for t in b["test_cases"]}
    endpoints = {(e["method"], e["path"]) for e in b["endpoints"]}
    functions = {(f["file"], f["function"]) for f in b["test_functions"]}
    files = {f["file"] for f in b["test_functions"]}

    # V1
    covered = {c for i in ri["impacts"] for c in i["chg_ids"]} | {c for p in ri.get("proposed_requirements", []) for c in p["chg_ids"]}
    for c in sorted(chg_ids - covered):
        issues.append(_issue("V1", "requirement_impact", [c], f"{c} is not linked to any requirement impact."))
    # V2
    seen: dict[str, int] = {}
    for i in ri["impacts"]:
        seen[i["req_id"]] = seen.get(i["req_id"], 0) + 1
    for r in sorted(base_reqs):
        if seen.get(r, 0) != 1:
            issues.append(_issue("V2", "requirement_impact", [r], f"{r} has {seen.get(r, 0)} impact rows (expected 1)."))
    # V3 / V7
    active_by_req: dict[str, set] = {}
    any_by_req: dict[str, set] = {}
    for a in tci["actions"]:
        for r in a["req_ids"]:
            any_by_req.setdefault(r, set()).add(a["tc_id"])
            if a["action"] != "Keep":
                active_by_req.setdefault(r, set()).add(a["tc_id"])
    for n in tci["new_test_cases"]:
        for r in n["req_ids"]:
            active_by_req.setdefault(r, set()).add(n["new_id"])
            any_by_req.setdefault(r, set()).add(n["new_id"])
    for i in ri["impacts"]:
        if i["change_type"] in NEEDS_ACTIVE_TEST and not active_by_req.get(i["req_id"]):
            issues.append(_issue("V3", "test_case_impact", [i["req_id"]],
                                 f"{i['req_id']} is '{i['change_type']}' ({', '.join(i['chg_ids'])}) but no test case "
                                 f"is modified, re-baselined, retired or added for it."))
        if i["change_type"] == "Regression-only" and not any_by_req.get(i["req_id"]):
            issues.append(_issue("V7", "test_case_impact", [i["req_id"]],
                                 f"{i['req_id']} is Regression-only but no test case covers it.", "warning"))
    for p in ri.get("proposed_requirements", []):
        if not active_by_req.get(p["id"]):
            issues.append(_issue("V3", "test_case_impact", [p["id"]], f"Proposed {p['id']} has no new test case."))
    # V4
    counts: dict[str, int] = {}
    for a in tci["actions"]:
        counts[a["tc_id"]] = counts.get(a["tc_id"], 0) + 1
    for t in sorted(base_tcs):
        if counts.get(t, 0) != 1:
            issues.append(_issue("V4", "test_case_impact", [t], f"{t} has {counts.get(t, 0)} actions (expected exactly 1)."))
    # V5 invented IDs
    for i in ri["impacts"]:
        if i["req_id"] not in base_reqs:
            issues.append(_issue("V5", "requirement_impact", [i["req_id"]], f"{i['req_id']} is not a baseline requirement."))
        for c in i["chg_ids"]:
            if c not in chg_ids:
                issues.append(_issue("V5", "requirement_impact", [c], f"{c} (on {i['req_id']}) is not a CHG item."))
    for p in ri.get("proposed_requirements", []):
        if p["id"] in base_reqs:
            issues.append(_issue("V5", "requirement_impact", [p["id"]], f"Proposed {p['id']} collides with a baseline ID."))
    for c in api["changes"]:
        if (c["method"].upper(), c["path"]) not in endpoints:
            issues.append(_issue("V5", "api_impact", [f"{c['method']} {c['path']}"],
                                 f"{c['method']} {c['path']} is not in the baseline API spec (list it as a new endpoint instead)."))
        for r in c["req_ids"]:
            if r not in all_reqs:
                issues.append(_issue("V5", "api_impact", [r], f"{r} cited by {c['impact_id']} does not exist."))
        for x in c["chg_ids"]:
            if x not in chg_ids:
                issues.append(_issue("V5", "api_impact", [x], f"{x} cited by {c['impact_id']} is not a CHG item."))
    for n in api.get("new_endpoints", []):
        for r in n["req_ids"]:
            if r not in all_reqs:
                issues.append(_issue("V5", "api_impact", [r], f"{r} cited by new endpoint {n['path']} does not exist."))
    for a in tci["actions"]:
        if a["tc_id"] not in base_tcs:
            issues.append(_issue("V5", "test_case_impact", [a["tc_id"]], f"{a['tc_id']} is not a baseline test case."))
        for r in a["req_ids"]:
            if r not in all_reqs:
                issues.append(_issue("V5", "test_case_impact", [r], f"{r} cited by {a['tc_id']} does not exist."))
        for x in a["chg_ids"]:
            if x not in chg_ids:
                issues.append(_issue("V5", "test_case_impact", [x], f"{x} cited by {a['tc_id']} is not a CHG item."))
    for n in tci["new_test_cases"]:
        for r in n["req_ids"]:
            if r not in all_reqs:
                issues.append(_issue("V5", "test_case_impact", [r], f"{r} cited by {n['new_id']} does not exist."))
        for x in n["chg_ids"]:
            if x not in chg_ids:
                issues.append(_issue("V5", "test_case_impact", [x], f"{x} cited by {n['new_id']} is not a CHG item."))
    new_ids = {n["new_id"] for n in tci["new_test_cases"]}
    for it in tcode["items"]:
        if it["action"] in ("New test", "New fixture"):
            continue
        if (it["file"], it["function"]) not in functions and not any(it["file"].endswith(f) or f.endswith(it["file"]) for f in files):
            issues.append(_issue("V5", "test_code_impact", [f"{it['file']}::{it['function']}"],
                                 f"{it['file']}::{it['function']} is not in the baseline test code."))
        for t in it["tc_ids"]:
            if t not in base_tcs and t not in new_ids:
                issues.append(_issue("V5", "test_code_impact", [t], f"{t} on {it['function']} is not a known test case."))
    # V6
    for n in tci["new_test_cases"]:
        if not n["req_ids"] or not n["chg_ids"]:
            issues.append(_issue("V6", "test_case_impact", [n["new_id"]], f"{n['new_id']} lacks a requirement or CHG link."))

    errors = [i for i in issues if i["severity"] == "error"]
    checks = []
    for rule, desc in ANALYSIS_RULES.items():
        n = sum(1 for i in issues if i["rule"] == rule)
        checks.append({"rule": rule, "description": desc, "status": "pass" if n == 0 else "fail", "issues": n})
    return {"phase": "analysis", "passed": not errors, "checks": checks, "issues": issues}


def validate_tcd(baseline_tcs: list[str], tcd: dict, report: dict) -> dict[str, Any]:
    issues: list[dict] = []
    ids = [t["id"] for t in tcd["test_cases"]]
    for t in baseline_tcs:
        if t not in ids:
            issues.append(_issue("T1", "tcd_updater", [t], f"{t} from v1.0 is missing from the updated document."))
    if len(ids) != len(set(ids)):
        dup = sorted({i for i in ids if ids.count(i) > 1})
        issues.append(_issue("T2", "tcd_updater", dup, f"Duplicate IDs: {', '.join(dup)}"))
    max_base = max(int(t.split("-")[1]) for t in baseline_tcs)
    for t in tcd["test_cases"]:
        if t.get("origin") == "new" and int(t["id"].split("-")[1]) <= max_base:
            issues.append(_issue("T2", "tcd_updater", [t["id"]], f"New test case {t['id']} reuses the v1.0 ID range."))
    for r in tcd["requirements"]:
        if r.get("status") == "Deprecated":
            continue
        active = [t["id"] for t in tcd["test_cases"] if r["id"] in t["req_ids"] and t["status"] == "Active"]
        if not active:
            issues.append(_issue("T3", "tcd_updater", [r["id"]], f"{r['id']} has no active test case in v1.1."))
    impact_ids = set(report.get("impact_index", {}).keys())
    for c in tcd["change_log"]:
        if c["impact_id"] not in impact_ids:
            issues.append(_issue("T4", "tcd_updater", [c["change_id"]], f"{c['change_id']} links to unknown impact {c['impact_id']}."))
    for t in tcd["test_cases"]:
        if t["status"] != "Active" and (not t.get("retired_reason") or "CR" not in t["status"]):
            issues.append(_issue("T5", "tcd_updater", [t["id"]], f"{t['id']} is retired without a CR reference and reason."))
    checks = []
    for rule, desc in TCD_RULES.items():
        n = sum(1 for i in issues if i["rule"] == rule)
        checks.append({"rule": rule, "description": desc, "status": "pass" if n == 0 else "fail", "issues": n})
    return {"phase": "tcd", "passed": not issues, "checks": checks, "issues": issues}


class ValidatorAgent(Agent):
    name = "validator"
    title = "Reviewer / Validator"
    kind = "Code"

    def run_analysis(self, ctx: AgentContext, loop: int) -> dict:
        r = ctx.run
        result = validate_analysis(r.output("baseline_ingestion"), r.output("cr_analyzer"), r.output("requirement_impact"),
                                   r.output("api_impact"), r.output("test_case_impact"), r.output("test_code_impact"))
        result["loop"] = loop
        r.write_json(r.agent_dir(self.name) / f"analysis.loop-{loop}.json", result)
        self.log(ctx, "analysis_checked", loop=loop, passed=result["passed"], issues=len(result["issues"]))
        return result

    def run_tcd(self, ctx: AgentContext, tcd: dict, report: dict) -> dict:
        b = ctx.run.output("baseline_ingestion")
        result = validate_tcd([t["id"] for t in b["test_cases"]], tcd, report)
        ctx.run.write_json(ctx.run.agent_dir(self.name) / "tcd.json", result)
        self.log(ctx, "tcd_checked", passed=result["passed"], issues=len(result["issues"]))
        return result
