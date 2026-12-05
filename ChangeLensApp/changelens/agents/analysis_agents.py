"""The LLM analysis agents: CR Analyzer, Requirement Impact, API Impact,
Test Case Impact, Test Code Impact, Risk & Regression."""
from __future__ import annotations

import re
from pathlib import Path

from ..parsers.documents import read_text
from .base import Agent, AgentContext, AgentError


def cr_text(ctx: AgentContext) -> str:
    inputs = ctx.run.load_state()["config"]["inputs"]
    if inputs.get("cr_text"):
        return inputs["cr_text"]
    if not inputs.get("cr"):
        raise AgentError("No change request was provided.")
    return "\n\n".join(read_text(Path(p)) for p in inputs["cr"])


def baseline(ctx: AgentContext) -> dict:
    b = ctx.run.output("baseline_ingestion")
    if b is None:
        raise AgentError("Baseline Model is missing; Baseline Ingestion has not completed.")
    return b


def need(ctx: AgentContext, agent: str):
    out = ctx.run.output(agent)
    if out is None:
        raise AgentError(f"Upstream output from '{agent}' is missing.")
    return out


def req_summary(b: dict) -> list[dict]:
    return [{"id": r["id"], "title": r["title"], "text": r["text"]} for r in b["requirements"]]


class CRAnalyzerAgent(Agent):
    name = "cr_analyzer"
    title = "CR Analyzer"

    def run(self, ctx: AgentContext) -> dict:
        text = cr_text(ctx)
        m = re.search(r"\bCR-\d+\b", text)
        variables = {"cr_text": text, "cr_id_hint": m.group(0) if m else "CR-UNKNOWN"}
        self.save_input(ctx, variables)
        return self.call_llm(ctx, variables)


class RequirementImpactAgent(Agent):
    name = "requirement_impact"
    title = "Requirement Impact"

    def run(self, ctx: AgentContext) -> dict:
        b = baseline(ctx)
        variables = {
            "requirements": req_summary(b),
            "dependencies": b["dependencies"],
            "change_items": need(ctx, "cr_analyzer"),
            "next_fr_number": 1 + max(int(r["id"].split("-")[1]) for r in b["requirements"] if r["id"].startswith("FR-")),
        }
        self.save_input(ctx, variables)
        out = self.call_llm(ctx, variables)
        # The v1.0 text must be the baseline's own text, not a paraphrase.
        texts = {r["id"]: r["text"] for r in b["requirements"]}
        for imp in out["impacts"]:
            if imp["req_id"] in texts:
                imp["v10_text"] = texts[imp["req_id"]]
        return out


class APIImpactAgent(Agent):
    name = "api_impact"
    title = "API Impact"
    kind = "LLM + tools"

    def run(self, ctx: AgentContext) -> dict:
        b = baseline(ctx)
        variables = {
            "endpoints": b["endpoints"],
            "schemas": b["schemas"],
            "change_items": need(ctx, "cr_analyzer"),
            "dependencies": b["dependencies"],
        }
        self.save_input(ctx, variables)
        out = self.call_llm(ctx, variables)
        known = {(e["method"], e["path"]) for e in b["endpoints"]}
        for c in out["changes"]:
            c["exists_in_baseline"] = (c["method"].upper(), c["path"]) in known or c["method"] in ("", "-", "*")
        return out


class TestCaseImpactAgent(Agent):
    name = "test_case_impact"
    title = "Test Case Impact"

    def run(self, ctx: AgentContext) -> dict:
        b = baseline(ctx)
        fn = {f["ref"]: f for f in b["test_functions"]}
        tcs = []
        for t in b["test_cases"]:
            f = fn.get(b["links"]["tc_to_function"].get(t["id"]) or "")
            tcs.append({**t, "automation": {"urls": f["urls_called"], "testids": f["testids_used"],
                                            "asserted_literals": f["asserted_literals"]} if f else None})
        variables = {
            "test_cases": tcs,
            "tc_dependencies": b.get("tc_dependencies", []),
            "change_items": need(ctx, "cr_analyzer"),
            "requirement_impact": need(ctx, "requirement_impact"),
            "api_impact": need(ctx, "api_impact"),
        }
        self.save_input(ctx, variables)
        return self.call_llm(ctx, variables)


class TestCodeImpactAgent(Agent):
    name = "test_code_impact"
    title = "Test Code Impact"
    kind = "Tools + LLM"

    def run(self, ctx: AgentContext) -> dict:
        b = baseline(ctx)
        tci = need(ctx, "test_case_impact")
        links = b["links"]["tc_to_function"]
        fn = {f["ref"]: f for f in b["test_functions"]}
        # Tool step: deterministic TC -> function mapping for every non-Keep action.
        candidates = []
        for a in tci["actions"]:
            ref = links.get(a["tc_id"])
            f = fn.get(ref or "")
            candidates.append({"tc_id": a["tc_id"], "action": a["action"], "reason": a["reason"],
                               "predicted_v10_on_v11": a["predicted_v10_on_v11"],
                               "file": f["file"] if f else None, "function": f["function"] if f else None,
                               "fixtures": f["fixtures"] if f else [], "asserted_literals": f["asserted_literals"] if f else []})
        variables = {
            "candidates": candidates,
            "new_test_cases": [{k: n[k] for k in ("new_id", "title", "area", "req_ids", "technique")} for n in tci["new_test_cases"]],
            "test_files": b["sources"].get("test_code_files", []),
            "conftests": b["sources"].get("conftests", []),
        }
        self.save_input(ctx, variables)
        return self.call_llm(ctx, variables)


class RiskRegressionAgent(Agent):
    name = "risk_regression"
    title = "Risk & Regression"

    def run(self, ctx: AgentContext) -> dict:
        b = baseline(ctx)
        tci = need(ctx, "test_case_impact")
        variables = {
            "change_items": need(ctx, "cr_analyzer"),
            "requirement_impact": [{k: i[k] for k in ("req_id", "change_type", "chg_ids", "confidence")}
                                   for i in need(ctx, "requirement_impact")["impacts"]],
            "api_breaking": [c for c in need(ctx, "api_impact")["changes"] if c["breaking"]],
            "test_case_actions": [{k: a[k] for k in ("tc_id", "action", "chg_ids", "req_ids", "predicted_v10_on_v11")}
                                  for a in tci["actions"]],
            "new_test_cases": [{k: n[k] for k in ("new_id", "title", "chg_ids", "priority")} for n in tci["new_test_cases"]],
            "test_code_impact": need(ctx, "test_code_impact")["items"],
            "baseline_test_count": len(b["test_cases"]),
        }
        self.save_input(ctx, variables)
        return self.call_llm(ctx, variables)
