"""Report Writer Agent: the LLM writes the narrative (executive summary,
indirect impacts, recommendation); code assembles every table from the
validated agent outputs so the report cannot drift from the data."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone

from ..providers.demo_provider import DEMO_LABEL
from .analysis_agents import need
from .base import Agent, AgentContext


def build_traceability(cr, ri, api, tci, tcode) -> list[dict]:
    rows = []
    for c in cr["items"]:
        cid = c["id"]
        reqs = [i["req_id"] for i in ri["impacts"] if cid in i["chg_ids"] and i["change_type"] != "Not impacted"]
        reqs += [p["id"] for p in ri.get("proposed_requirements", []) if cid in p["chg_ids"]]
        apis = [f"{a['method']} {a['path']}" for a in api["changes"] if cid in a["chg_ids"]]
        apis += [f"{n['method']} {n['path']} (new)" for n in api.get("new_endpoints", []) if cid in n["chg_ids"]]
        tcs = [f"{a['tc_id']} ({a['action']})" for a in tci["actions"] if cid in a["chg_ids"] and a["action"] != "Keep"]
        new = [n["new_id"] for n in tci["new_test_cases"] if cid in n["chg_ids"]]
        tc_plain = {t.split(" ")[0] for t in tcs} | set(new)
        code = sorted({f"{i['file']}::{i['function']}" for i in tcode["items"] if tc_plain & set(i["tc_ids"])
                       and i["action"] != "No change"})
        rows.append({"chg_id": cid, "chg_title": c["title"], "requirements": sorted(set(reqs)),
                     "api": sorted(set(apis)), "test_cases": tcs, "new_test_cases": new, "test_code": code})
    return rows


class ReportWriterAgent(Agent):
    name = "report_writer"
    title = "Report Writer"
    kind = "LLM + renderer"

    def run(self, ctx: AgentContext) -> dict:
        st = ctx.run.load_state()
        b, cr = need(ctx, "baseline_ingestion"), need(ctx, "cr_analyzer")
        ri, api = need(ctx, "requirement_impact"), need(ctx, "api_impact")
        tci, tcode, risk = need(ctx, "test_case_impact"), need(ctx, "test_code_impact"), need(ctx, "risk_regression")
        validation = st.get("validation", {}).get("analysis", {})

        titles = {t["id"]: t["title"] for t in b["test_cases"]}
        actions = [{**a, "title": titles.get(a["tc_id"], "")} for a in tci["actions"]]
        req_counts = Counter(i["change_type"] for i in ri["impacts"])
        act_counts = Counter(a["action"] for a in tci["actions"])
        pred_counts = Counter(a["predicted_v10_on_v11"] for a in tci["actions"])
        stats = {
            "change_items": len(cr["items"]), "ambiguities": len(cr["ambiguities"]),
            "requirements_total": len(ri["impacts"]), "requirements_by_type": dict(req_counts),
            "proposed_requirements": len(ri.get("proposed_requirements", [])),
            "api_changes": len(api["changes"]), "api_breaking": sum(1 for c in api["changes"] if c["breaking"]),
            "new_endpoints": len(api.get("new_endpoints", [])),
            "test_cases_total": len(actions), "test_case_actions": dict(act_counts),
            "new_test_cases": len(tci["new_test_cases"]), "predicted_v10_on_v11": dict(pred_counts),
            "test_code_items": len(tcode["items"]),
        }
        variables = {
            "stats": stats,
            "change_items": cr["items"],
            "ambiguities": cr["ambiguities"],
            "requirement_impacts": [{k: i[k] for k in ("req_id", "change_type", "chg_ids", "rationale", "inferred")}
                                    for i in ri["impacts"] if i["change_type"] != "Not impacted"],
            "api_breaking": [{k: c[k] for k in ("method", "path", "element", "before", "after")} for c in api["changes"] if c["breaking"]],
            "tc_actions": [{k: a[k] for k in ("tc_id", "action", "predicted_v10_on_v11", "reason")} for a in actions if a["action"] != "Keep"],
            "dependencies": b.get("dependencies", []),
            "risks": risk["risks"],
        }
        self.save_input(ctx, variables)
        narrative = self.call_llm(ctx, variables)

        impact_index = {}
        for i in ri["impacts"] + ri.get("proposed_requirements", []):
            impact_index[i["impact_id"]] = {"type": "requirement", "ref": i.get("req_id") or i.get("id")}
        for c in api["changes"] + api.get("new_endpoints", []):
            impact_index[c["impact_id"]] = {"type": "api", "ref": f"{c['method']} {c['path']}"}
        for a in tci["actions"]:
            impact_index[a["impact_id"]] = {"type": "test_case", "ref": a["tc_id"]}
        for n in tci["new_test_cases"]:
            impact_index[n["impact_id"]] = {"type": "new_test_case", "ref": n["new_id"]}

        llm = st["config"]["llm"]
        base_v = b["version"]
        try:
            major, minor = base_v.split(".")[:2]
            target_v = f"{major}.{int(minor) + 1}"
        except ValueError:
            target_v = base_v + "-next"
        report = {
            "report_id": f"TIA-{cr['cr_id']}", "title": f"Test Impact Analysis Report: {cr['cr_id']}",
            "cr_id": cr["cr_id"], "cr_title": cr["title"], "product": b["product"],
            "baseline_version": base_v, "target_version": st["config"].get("target_version") or target_v,
            "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "run_id": ctx.run.id,
            "provider": llm["provider"], "model": llm.get("model") if llm["provider"] != "demo" else "demo-replay",
            "demo_mode": llm["provider"] == "demo", "demo_label": DEMO_LABEL if llm["provider"] == "demo" else "",
            "executive_summary": narrative["executive_summary"], "key_messages": narrative["key_messages"],
            "recommendation": narrative["recommendation"], "stats": stats,
            "cr_summary": cr["summary"], "change_items": cr["items"], "ambiguities": cr["ambiguities"],
            "requirement_impacts": ri["impacts"], "proposed_requirements": ri.get("proposed_requirements", []),
            "api_changes": api["changes"], "new_endpoints": api.get("new_endpoints", []),
            "test_case_actions": actions, "new_test_cases": tci["new_test_cases"],
            "coverage_gaps": tci.get("coverage_gaps", []), "test_code_impact": tcode["items"],
            "indirect_impacts": narrative["indirect_impacts"],
            "regression": risk["regression"], "risks": risk["risks"], "effort": risk["effort"],
            "traceability": build_traceability(cr, ri, api, tci, tcode),
            "validation": validation, "validation_loops": st.get("validation_loops", 0),
            "baseline_gaps": b["gaps"], "impact_index": impact_index,
            "approval": {"status": "Pending", "approver": None, "decided_at": None, "comment": None},
        }
        return report
