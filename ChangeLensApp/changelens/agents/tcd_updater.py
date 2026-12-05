"""Test Case Document Updater Agent. Runs only after the Impact Report has a
recorded Gate 2 approval whose hash matches the report on disk. The LLM drafts
the final wording; code applies the approved actions with stable IDs."""
from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

from .analysis_agents import need
from .base import Agent, AgentContext, AgentError

FIELDS = ("title", "preconditions", "steps", "test_data", "expected")


def file_sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class GateNotApprovedError(AgentError):
    pass


class TCDUpdaterAgent(Agent):
    name = "tcd_updater"
    title = "Test Case Document Updater"
    kind = "LLM + code"

    def check_gate(self, ctx: AgentContext, report_path: Path) -> dict:
        gate = ctx.run.load_state().get("gates", {}).get("gate_2") or {}
        if gate.get("decision") not in ("approved", "edited_approved"):
            raise GateNotApprovedError("The Impact Report has not been approved (Gate 2). The Test Case Document "
                                       "will not be changed.")
        if not report_path.exists() or gate.get("report_sha256") != file_sha256(report_path):
            raise GateNotApprovedError("The Impact Report changed after it was approved. Approve it again at Gate 2.")
        return gate

    def run(self, ctx: AgentContext) -> dict:
        st = ctx.run.load_state()
        report_path = Path(st["outputs"]["report_json"])
        gate = self.check_gate(ctx, report_path)
        report = ctx.run.read_json(report_path)
        b = need(ctx, "baseline_ingestion")
        cr_id = report["cr_id"]

        variables = {
            "cr_id": cr_id,
            "baseline_test_cases": b["test_cases"],
            "approved_actions": [a for a in report["test_case_actions"] if a["action"] != "Keep"],
            "approved_new_test_cases": report["new_test_cases"],
            "test_code_impact": report["test_code_impact"],
        }
        self.save_input(ctx, {"approved_report": str(report_path), "approval": gate, **variables})
        draft = self.call_llm(ctx, variables)

        drafted_mod = {m["tc_id"]: m for m in draft["modified"]}
        drafted_new = {n["new_id"]: n for n in draft["new"]}
        drafted_ret = {r["tc_id"]: r["reason"] for r in draft["retired"]}
        actions = {a["tc_id"]: a for a in report["test_case_actions"]}

        cases, change_log = [], []
        seq = [0]

        def log(tc_id, change, fields, reason, impact_id, chg_ids):
            seq[0] += 1
            change_log.append({"change_id": f"CL-{seq[0]:03d}", "tc_id": tc_id, "change": change,
                               "fields": fields, "reason": reason, "impact_id": impact_id,
                               "chg_ids": chg_ids, "cr_id": cr_id})

        for t in b["test_cases"]:
            a = actions[t["id"]]
            row = {**{k: t.get(k, "") for k in ("id", "req_ids", "area", "type", "priority", "test_ref") + FIELDS},
                   "status": "Active", "revision": "1.0", "changed_fields": [], "action": a["action"],
                   "change_ref": a["impact_id"] if a["action"] != "Keep" else "", "chg_ids": a["chg_ids"],
                   "origin": "baseline", "v10": {k: t.get(k, "") for k in FIELDS}, "retired_reason": ""}
            if a["action"] in ("Modify", "Re-baseline"):
                new_fields = {**a.get("field_changes", {}), **drafted_mod.get(t["id"], {}).get("fields", {})}
                changed = [k for k in FIELDS if k in new_fields and new_fields[k] and new_fields[k] != t.get(k, "")]
                for k in changed:
                    row[k] = new_fields[k]
                row["req_ids"] = sorted(set(t["req_ids"]) | set(a["req_ids"]))
                row["revision"] = "1.1"
                row["changed_fields"] = changed
                row["test_ref"] = t["test_ref"]
                log(t["id"], "Re-baselined" if a["action"] == "Re-baseline" else "Modified", changed,
                    drafted_mod.get(t["id"], {}).get("revision_note") or a["reason"], a["impact_id"], a["chg_ids"])
            elif a["action"] == "Retire":
                row["status"] = f"Retired ({cr_id})"
                row["revision"] = "1.1"
                row["retired_reason"] = drafted_ret.get(t["id"]) or a["reason"]
                log(t["id"], "Retired", [], row["retired_reason"], a["impact_id"], a["chg_ids"])
            cases.append(row)

        next_no = max(int(t["id"].split("-")[1]) for t in b["test_cases"]) + 1
        id_map = {}
        for n in report["new_test_cases"]:
            d = drafted_new.get(n["new_id"], {})
            tc_id = f"TC-{next_no:03d}"
            next_no += 1
            id_map[n["new_id"]] = tc_id
            row = {"id": tc_id, "req_ids": n["req_ids"], "area": n["area"], "type": d.get("type") or n["type"],
                   "priority": n["priority"], "test_ref": d.get("planned_test_ref") or "(to be automated)",
                   **{k: d.get(k) or n.get(k, "") for k in FIELDS},
                   "status": "Active", "revision": "1.1", "changed_fields": list(FIELDS), "action": "New",
                   "change_ref": n["impact_id"], "chg_ids": n["chg_ids"], "origin": "new",
                   "technique": n["technique"], "source_new_id": n["new_id"], "v10": None, "retired_reason": ""}
            cases.append(row)
            log(tc_id, "Added", list(FIELDS), f"New test case ({n['technique']}) from {n['new_id']}",
                n["impact_id"], n["chg_ids"])

        reqs = []
        status_by_req = {i["req_id"]: i["change_type"] for i in report["requirement_impacts"]}
        for r in b["requirements"]:
            reqs.append({"id": r["id"], "title": r["title"],
                         "status": "Deprecated" if status_by_req.get(r["id"]) == "Deprecated" else "Active",
                         "change_type": status_by_req.get(r["id"], "")})
        for p in report["proposed_requirements"]:
            reqs.append({"id": p["id"], "title": p["title"], "status": "Active", "change_type": "New (proposed)"})
        trace = []
        for r in reqs:
            active = [c["id"] for c in cases if r["id"] in c["req_ids"] and c["status"] == "Active"]
            retired = [c["id"] for c in cases if r["id"] in c["req_ids"] and c["status"] != "Active"]
            trace.append({"req_id": r["id"], "title": r["title"], "change_type": r["change_type"],
                          "active_test_cases": active, "retired_test_cases": retired, "coverage": len(active)})

        return {
            "document": f"Test_Case_Document_v{report['target_version']}", "product": report["product"],
            "version": report["target_version"], "baseline_version": report["baseline_version"], "cr_id": cr_id,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "approved_report": {"report_id": report["report_id"], "sha256": gate["report_sha256"],
                                "approver": gate.get("approver"), "approved_at": gate.get("decided_at")},
            "demo_mode": report["demo_mode"], "demo_label": report["demo_label"],
            "test_cases": cases, "change_log": change_log, "requirements": reqs, "traceability": trace,
            "new_id_map": id_map,
            "summary": {
                "total": len(cases), "active": sum(1 for c in cases if c["status"] == "Active"),
                "retired": sum(1 for c in cases if c["status"] != "Active"),
                "modified": sum(1 for c in cases if c["action"] == "Modify"),
                "rebaselined": sum(1 for c in cases if c["action"] == "Re-baseline"),
                "kept": sum(1 for c in cases if c["action"] == "Keep"),
                "new": sum(1 for c in cases if c["origin"] == "new"),
            },
        }
