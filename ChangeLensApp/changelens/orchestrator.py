"""Orchestrator: plans the run, runs independent agents in parallel, retries,
drives the validator fix loop (max 2) and pauses at the human review gates.

The pipeline is resumable: every stage records its status in state.json and
is skipped when already done, so a gate decision (or a server restart) simply
starts the pipeline again from where it stopped.
"""
from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from . import config
from .agents.analysis_agents import (APIImpactAgent, CRAnalyzerAgent, RequirementImpactAgent, RiskRegressionAgent,
                                     TestCaseImpactAgent, TestCodeImpactAgent, cr_text)
from .agents.base import AgentContext, AgentError, load_schema
from .agents.baseline_ingestion import BaselineIngestionAgent
from .agents.report_writer import ReportWriterAgent
from .agents.tcd_updater import TCDUpdaterAgent, file_sha256
from .agents.validator import ValidatorAgent, validate_analysis, validate_tcd
from .parsers.prd import parse_prd
from .providers.base import ProviderError, validation_errors
from .providers.demo_provider import DEMO_LABEL
from .providers.registry import build_provider
from .renderers.report import render_report_docx, render_report_xlsx
from .renderers.tcd import render_tcd_docx, render_tcd_xlsx
from .run_store import Run, now_iso

log = logging.getLogger("changelens.orchestrator")

AGENTS = {a.name: a for a in (BaselineIngestionAgent(), CRAnalyzerAgent(), RequirementImpactAgent(), APIImpactAgent(),
                              TestCaseImpactAgent(), TestCodeImpactAgent(), RiskRegressionAgent(), ReportWriterAgent(),
                              TCDUpdaterAgent())}
VALIDATOR = ValidatorAgent()

ANALYSIS_ORDER = ["baseline_ingestion", "cr_analyzer", "requirement_impact", "api_impact", "test_case_impact",
                  "test_code_impact", "risk_regression"]
DEPENDS = {
    "requirement_impact": ["baseline_ingestion", "cr_analyzer"],
    "api_impact": ["baseline_ingestion", "cr_analyzer"],
    "test_case_impact": ["requirement_impact", "api_impact"],
    "test_code_impact": ["test_case_impact"],
    "risk_regression": ["test_case_impact", "test_code_impact"],
    "report_writer": ["risk_regression"],
}

PLAN: list[tuple[str, Any]] = [
    ("group", ["baseline_ingestion", "cr_analyzer"]),
    ("gate", "gate_1"),
    ("group", ["requirement_impact", "api_impact"]),
    ("agent", "test_case_impact"),
    ("agent", "test_code_impact"),
    ("agent", "risk_regression"),
    ("validate_analysis", None),
    ("report", None),
    ("gate", "gate_2"),
    ("tcd", None),
    ("gate", "gate_3"),
]

STAGE_TITLES = {**{n: a.title for n, a in AGENTS.items()}, "validate_analysis": "Reviewer / Validator (analysis)",
                "report_writer": "Report Writer", "validate_tcd": "Reviewer / Validator (v1.1)",
                "gate_1": "Gate 1: change items", "gate_2": "Gate 2: Impact Report (mandatory)",
                "gate_3": "Gate 3: Test Case Document"}
GATE_LABELS = {"gate_1": "Change items (CR Analyzer)", "gate_2": "Impact Report", "gate_3": "Test Case Document v1.1"}
GATE_AGENTS = {
    "gate_1": ["cr_analyzer"],
    "gate_2": ["requirement_impact", "api_impact", "test_case_impact", "test_code_impact", "risk_regression", "report_writer"],
    "gate_3": ["tcd_updater"],
}

_threads: dict[str, threading.Thread] = {}
_threads_lock = threading.Lock()


class PipelineStop(Exception):
    pass


def downstream(agent: str) -> list[str]:
    out: list[str] = []
    frontier = [agent]
    while frontier:
        cur = frontier.pop()
        for a, deps in DEPENDS.items():
            if cur in deps and a not in out:
                out.append(a)
                frontier.append(a)
    order = ANALYSIS_ORDER + ["report_writer"]
    return sorted(out, key=order.index)


# ------------------------------------------------------------------ helpers
def _llm(run: Run) -> dict:
    return run.load_state()["config"]["llm"]


def _ctx(run: Run) -> AgentContext:
    return AgentContext(run=run, provider=build_provider(_llm(run)), llm=_llm(run))


def _set_stage(run: Run, name: str, **fields) -> None:
    def f(st):
        rec = st["stages"].setdefault(name, {})
        rec.update(fields)
    run.update(f)
    run.event("stage", stage=name, **{k: v for k, v in fields.items() if k in ("status", "error", "duration_s")})


def _stage_status(run: Run, name: str) -> str:
    return run.load_state()["stages"].get(name, {}).get("status", "pending")


def run_agent(run: Run, name: str, retries: int = 1) -> Any:
    agent = AGENTS[name]

    def bump(st):
        st["agent_attempts"][name] = st["agent_attempts"].get(name, 0) + 1
    run.update(bump)
    attempt = run.load_state()["agent_attempts"][name]
    t0 = time.time()
    _set_stage(run, name, status="running", started_at=now_iso(), attempt=attempt, error=None)
    last_err = None
    for i in range(retries + 1):
        try:
            out = agent.run(_ctx(run))
            run.set_output(name, out)
            run.write_json(run.agent_dir(name) / f"output.attempt-{attempt}.json", out)
            _set_stage(run, name, status="done", finished_at=now_iso(), duration_s=round(time.time() - t0, 2))
            return out
        except (ProviderError, AgentError) as e:
            last_err = e
            agent.log(_ctx(run), "error", error=str(e), retry=i)
            if isinstance(e, AgentError) or i == retries:
                break
            time.sleep(2 * (i + 1))
    _set_stage(run, name, status="failed", error=str(last_err), finished_at=now_iso(),
               duration_s=round(time.time() - t0, 2))
    raise AgentError(f"{agent.title} failed: {last_err}")


def run_group(run: Run, names: list[str]) -> None:
    todo = [n for n in names if _stage_status(run, n) != "done"]
    if not todo:
        return
    if len(todo) == 1:
        run_agent(run, todo[0])
        return
    run.event("note", text=f"Running in parallel: {', '.join(AGENTS[n].title for n in todo)}")
    with ThreadPoolExecutor(max_workers=len(todo)) as pool:
        futures = {n: pool.submit(run_agent, run, n) for n in todo}
        errors = []
        for n, f in futures.items():
            try:
                f.result()
            except Exception as e:  # noqa: BLE001
                errors.append(str(e))
    if errors:
        raise AgentError("; ".join(errors))


def _gate(run: Run, gate: str) -> None:
    st = run.load_state()
    rec = st["gates"].get(gate) or {}
    if rec.get("decision") in ("approved", "edited_approved"):
        return
    if rec.get("decision") == "rejected":
        raise PipelineStop("rejected")
    enabled = gate == "gate_2" or st["config"].get("gates", {}).get(gate, True)
    if not enabled:
        def f(s):
            s["gates"][gate] = {"decision": "approved", "approver": "auto (gate switched off)", "decided_at": now_iso(),
                                "comment": "Gate switched off for this run."}
        run.update(f)
        _set_stage(run, gate, status="done", finished_at=now_iso())
        return

    def f(s):
        s["status"] = f"awaiting_{gate}"
        s["gates"][gate] = {"decision": None, "opened_at": now_iso()}
    run.update(f)
    _set_stage(run, gate, status="awaiting")
    run.event("gate", gate=gate, label=GATE_LABELS[gate], status="awaiting")
    raise PipelineStop(gate)


def _validate_analysis_stage(run: Run) -> None:
    if _stage_status(run, "validate_analysis") == "done":
        return
    ctx = _ctx(run)
    max_loops = int(run.load_state()["config"].get("max_fix_loops", 2))
    _set_stage(run, "validate_analysis", status="running", started_at=now_iso())
    while True:
        loops = run.load_state().get("validation_loops", 0)
        result = VALIDATOR.run_analysis(ctx, loops)
        errors = [i for i in result["issues"] if i["severity"] == "error"]
        summary = (f"{len(errors)} error(s), {len(result['issues']) - len(errors)} warning(s)"
                   + (": " + "; ".join(f"[{i['rule']}] {i['detail']}" for i in errors[:4]) if errors else ""))
        run.event("validation", loop=loops, passed=result["passed"], summary=summary,
                  issues=[{k: i[k] for k in ("rule", "agent", "detail")} for i in errors[:10]])

        def rec(st):
            v = st.setdefault("validation", {}).setdefault("analysis", {"history": []})
            v["history"].append({"loop": loops, "passed": result["passed"], "summary": summary,
                                 "issues": len(result["issues"])})
            v.update({k: result[k] for k in ("phase", "passed", "checks", "issues")})
        run.update(rec)
        if result["passed"] or loops >= max_loops:
            break
        by_agent: dict[str, list[str]] = {}
        for i in errors:
            by_agent.setdefault(i["agent"], []).append(f"[{i['rule']}] {i['detail']}")
        to_rerun: list[str] = []
        for a in by_agent:
            for x in [a] + downstream(a):
                if x not in to_rerun and x != "report_writer":
                    to_rerun.append(x)
        to_rerun.sort(key=ANALYSIS_ORDER.index)

        def fb(st):
            st["validation_loops"] = loops + 1
            for a, msgs in by_agent.items():
                st["feedback"][a] = msgs
            for a in to_rerun:
                st["stages"].setdefault(a, {})["status"] = "pending"
        run.update(fb)
        run.event("fix_loop", loop=loops + 1, agents=to_rerun,
                  text=f"Validator sent {len(errors)} issue(s) back to {', '.join(AGENTS[a].title for a in by_agent)}; "
                       f"re-running {', '.join(AGENTS[a].title for a in to_rerun)}.")
        for a in to_rerun:
            run_agent(run, a)

        def clear(st):
            for a in by_agent:
                st["feedback"].pop(a, None)
        run.update(clear)
    _set_stage(run, "validate_analysis", status="done", finished_at=now_iso())


def _output_names(run: Run) -> dict[str, str]:
    st = run.load_state()
    cr = (run.output("cr_analyzer") or {}).get("cr_id", "CR")
    return {"report": f"Test_Impact_Analysis_Report_{cr}", "cr": cr, **st.get("outputs", {})}


def _render_report(run: Run, report: dict) -> dict[str, str]:
    stem = f"Test_Impact_Analysis_Report_{report['cr_id']}"
    paths = {f"report_{ext}": str(run.outputs_dir / f"{stem}.{ext}") for ext in ("json", "docx", "xlsx")}
    run.write_json(Path(paths["report_json"]), report)
    render_report_docx(report, Path(paths["report_docx"]))
    render_report_xlsx(report, Path(paths["report_xlsx"]))
    return paths


def _report_stage(run: Run) -> None:
    if _stage_status(run, "report_writer") == "done" and run.load_state().get("outputs", {}).get("report_json"):
        return
    report = run_agent(run, "report_writer")
    paths = _render_report(run, report)

    def f(st):
        st.setdefault("outputs", {}).update(paths)
    run.update(f)
    run.event("outputs", files=[Path(p).name for p in paths.values()])


def _render_tcd(run: Run, doc: dict) -> dict[str, str]:
    stem = doc["document"].replace(" ", "_")
    paths = {f"tcd_{ext}": str(run.outputs_dir / f"{stem}.{ext}") for ext in ("json", "docx", "xlsx")}
    run.write_json(Path(paths["tcd_json"]), doc)
    render_tcd_docx(doc, Path(paths["tcd_docx"]))
    render_tcd_xlsx(doc, Path(paths["tcd_xlsx"]))
    return paths


def _tcd_stage(run: Run) -> None:
    if _stage_status(run, "validate_tcd") == "done":
        return
    if _stage_status(run, "tcd_updater") != "done":
        doc = run_agent(run, "tcd_updater")
    else:
        doc = run.output("tcd_updater")
    paths = _render_tcd(run, doc)
    report = run.read_json(Path(run.load_state()["outputs"]["report_json"]))
    _set_stage(run, "validate_tcd", status="running", started_at=now_iso())
    result = VALIDATOR.run_tcd(_ctx(run), doc, report)
    run.event("validation", phase="tcd", passed=result["passed"],
              summary=f"{len(result['issues'])} issue(s)" + (": " + "; ".join(i["detail"] for i in result["issues"][:4]) if result["issues"] else ""))

    def f(st):
        st.setdefault("outputs", {}).update(paths)
        st.setdefault("validation", {})["tcd"] = result
    run.update(f)
    _set_stage(run, "validate_tcd", status="done" if result["passed"] else "failed", finished_at=now_iso(),
               error=None if result["passed"] else "v1.1 traceability issues found")
    if not result["passed"]:
        raise AgentError("Test Case Document v1.1 failed validation: " + "; ".join(i["detail"] for i in result["issues"][:5]))
    run.event("outputs", files=[Path(p).name for p in paths.values()])


def write_run_log(run: Run) -> None:
    st = run.load_state()
    llm = st["config"]["llm"]
    agents = []
    for name in ANALYSIS_ORDER + ["report_writer", "tcd_updater"]:
        rec = st["stages"].get(name)
        if not rec:
            continue
        adir = run.agents_dir / name
        files = sorted(p.name for p in adir.glob("*")) if adir.exists() else []
        agents.append({
            "agent": name, "title": AGENTS[name].title, "kind": AGENTS[name].kind, "status": rec.get("status"),
            "runs": st["agent_attempts"].get(name, 0), "duration_s": rec.get("duration_s"),
            "llm_calls": rec.get("llm_calls", 0), "json_attempts": rec.get("json_attempts", 0),
            "usage": rec.get("usage", {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}),
            "input": f"agents/{name}/input.json", "output": f"agents/{name}/output.json",
            "prompts": [f"agents/{name}/{f}" for f in files if f.startswith("prompt")],
            "responses": [f"agents/{name}/{f}" for f in files if f.startswith("response")],
            "log": f"agents/{name}/log.jsonl", "error": rec.get("error"),
        })
    data = {
        "run_id": run.id, "created_at": st["created_at"], "updated_at": st["updated_at"], "status": st["status"],
        "provider": llm["provider"], "model": llm.get("model") if llm["provider"] != "demo" else "demo-replay",
        "mode_label": DEMO_LABEL if llm["provider"] == "demo" else "live LLM",
        "token_usage_note": ("Demo Mode replays curated outputs; no LLM was called, so token usage is 0 (not estimated)."
                             if llm["provider"] == "demo" else "Token counts as reported by the provider."),
        "total_usage": st["usage"], "validation_loops": st.get("validation_loops", 0),
        "gates": st["gates"], "agents": agents,
        "validation": {k: {"passed": v.get("passed"), "history": v.get("history", [])} for k, v in st.get("validation", {}).items()},
        "outputs": {k: Path(v).name for k, v in st.get("outputs", {}).items()},
    }
    run.write_json(run.outputs_dir / "run_log.json", data)
    lines = [f"# ChangeLens run log — {run.id}", "", f"- Mode: **{data['mode_label']}**",
             f"- Provider / model: {data['provider']} / {data['model']}", f"- Status: {data['status']}",
             f"- Total tokens: {data['total_usage'].get('total_tokens', 0)} ({data['token_usage_note']})",
             f"- Validator fix loops: {data['validation_loops']}", "",
             "| Agent | Kind | Status | Runs | Provider calls | Input tok | Output tok | Duration (s) |", "|---|---|---|---|---|---|---|---|"]
    for a in agents:
        u = a["usage"]
        lines.append(f"| {a['title']} | {a['kind']} | {a['status']} | {a['runs']} | {a['llm_calls']} | "
                     f"{u.get('input_tokens', 0)} | {u.get('output_tokens', 0)} | {a['duration_s']} |")
    lines += ["", "## Gates", ""]
    for g, rec in st["gates"].items():
        lines.append(f"- {GATE_LABELS.get(g, g)}: {rec.get('decision') or 'awaiting'}"
                     + (f" by {rec.get('approver')} at {rec.get('decided_at')}" if rec.get("decision") else ""))
    lines += ["", "## Validation", ""]
    for k, v in data["validation"].items():
        for h in v["history"]:
            lines.append(f"- {k} loop {h['loop']}: {h['summary']}")
        if k == "tcd":
            lines.append(f"- tcd: {'passed' if v['passed'] else 'failed'}")
    lines += ["", "Each agent's input, prompt(s), raw response(s), output and log are in `agents/<agent>/` inside the run folder."]
    (run.outputs_dir / "run_log.md").write_text("\n".join(lines), encoding="utf-8")


# ------------------------------------------------------------------ pipeline
def _check_demo_support(run: Run) -> None:
    """Demo fixtures only describe Books Tracker + CR-001. Once ingestion has
    run, check against what was ingested, so a resumed run does not depend on
    the original input files still being where they were."""
    llm = _llm(run)
    if llm["provider"] != "demo":
        return
    b, cr = run.output("baseline_ingestion"), run.output("cr_analyzer")
    if b is not None and cr is not None:
        reqs, text = {r["id"] for r in b["requirements"]}, cr.get("cr_id", "")
    else:
        inputs = run.load_state()["config"]["inputs"]
        reqs = {r["id"] for r in parse_prd(Path(inputs["prd"][0]))["requirements"]}
        text = cr_text(_ctx(run))
    ok, msg = build_provider(llm).supports(reqs, text)  # type: ignore[attr-defined]
    if not ok:
        raise AgentError(msg)


def run_pipeline(run_id: str) -> None:
    run = Run(run_id)

    def start(st):
        st["status"] = "running"
        st["error"] = None
    run.update(start)
    run.event("run", status="running")
    try:
        _check_demo_support(run)
        for kind, arg in PLAN:
            if kind == "group":
                run_group(run, arg)
            elif kind == "agent":
                if _stage_status(run, arg) != "done":
                    run_agent(run, arg)
            elif kind == "gate":
                _gate(run, arg)
            elif kind == "validate_analysis":
                _validate_analysis_stage(run)
            elif kind == "report":
                _report_stage(run)
            elif kind == "tcd":
                _tcd_stage(run)
            write_run_log(run)

        def done(st):
            st["status"] = "completed"
        run.update(done)
        run.event("run", status="completed")
    except PipelineStop as stop:
        if str(stop) == "rejected":
            run.update(lambda st: st.__setitem__("status", "rejected"))
            run.event("run", status="rejected")
    except Exception as e:  # noqa: BLE001
        log.error("run %s failed: %s", run_id, e)

        def fail(st):
            st["status"] = "failed"
            st["error"] = str(e)
        run.update(fail)
        (run.dir / "error.txt").write_text(traceback.format_exc(), encoding="utf-8")
        run.event("run", status="failed", error=str(e))
    finally:
        try:
            write_run_log(run)
        except Exception:  # noqa: BLE001
            log.exception("could not write run log")


def start_pipeline(run_id: str, background: bool = True) -> None:
    if not background:
        run_pipeline(run_id)
        return
    with _threads_lock:
        t = _threads.get(run_id)
        if t and t.is_alive():
            return
        t = threading.Thread(target=run_pipeline, args=(run_id,), daemon=True, name=f"run-{run_id}")
        _threads[run_id] = t
        t.start()


def is_running(run_id: str) -> bool:
    t = _threads.get(run_id)
    return bool(t and t.is_alive())


# ------------------------------------------------------------------ gates
class GateError(ValueError):
    pass


def decide(run_id: str, gate: str, decision: str, approver: str, comment: str = "", feedback: str = "",
           edited: Any = None, background: bool = True) -> dict:
    """Record a human decision at a gate and resume the pipeline."""
    run = Run(run_id)
    st = run.load_state()
    if st["status"] != f"awaiting_{gate}":
        raise GateError(f"Run is not waiting at {gate} (status: {st['status']}).")
    if decision not in ("approve", "edit", "regenerate", "reject"):
        raise GateError("Decision must be approve, edit, regenerate or reject.")
    if decision in ("approve", "edit") and not approver.strip():
        raise GateError("Approver name is required.")
    rec = {"decided_at": now_iso(), "approver": approver.strip(), "comment": comment}

    if decision == "edit":
        if edited is None:
            raise GateError("Edited content is required for 'Edit and approve'.")
        if isinstance(edited, str):
            try:
                edited = json.loads(edited)
            except json.JSONDecodeError as e:
                raise GateError(f"Edited content is not valid JSON: {e}") from e
        _apply_edit(run, gate, edited)
        rec["decision"] = "edited_approved"
    elif decision == "approve":
        rec["decision"] = "approved"
    elif decision == "reject":
        rec["decision"] = "rejected"
    elif decision == "regenerate":
        if not feedback.strip():
            raise GateError("Feedback is required to regenerate.")
        _reset_for_regenerate(run, gate, feedback.strip())
        run.event("gate", gate=gate, status="regenerate", feedback=feedback)
        start_pipeline(run_id, background)
        return run.load_state()

    if gate == "gate_2" and rec["decision"] in ("approved", "edited_approved"):
        rp = Path(run.load_state()["outputs"]["report_json"])
        report = run.read_json(rp)
        report["approval"] = {"status": "Approved" + (" with edits" if decision == "edit" else ""),
                              "approver": rec["approver"], "decided_at": rec["decided_at"], "comment": comment}
        _render_report(run, report)
        rec["report_sha256"] = file_sha256(rp)
    if gate == "gate_3" and rec["decision"] in ("approved", "edited_approved"):
        doc = run.read_json(Path(run.load_state()["outputs"]["tcd_json"]))
        doc["approval"] = {"approver": rec["approver"], "decided_at": rec["decided_at"], "comment": comment}
        _render_tcd(run, doc)

    def f(s):
        s["gates"][gate] = {**s["gates"].get(gate, {}), **rec}
        s["stages"].setdefault(gate, {})["status"] = "done" if rec["decision"] != "rejected" else "rejected"
        s["history"].append({"at": rec["decided_at"], "gate": gate, "decision": rec["decision"], "by": rec["approver"]})
    run.update(f)
    run.event("gate", gate=gate, status=rec["decision"], approver=rec["approver"])
    if rec["decision"] == "rejected":
        run.update(lambda s: s.__setitem__("status", "rejected"))
        run.event("run", status="rejected")
        write_run_log(run)
        return run.load_state()
    start_pipeline(run_id, background)
    return run.load_state()


def _apply_edit(run: Run, gate: str, edited: Any) -> None:
    b = run.output("baseline_ingestion")
    if gate == "gate_1":
        errs = validation_errors(edited, load_schema("cr_analyzer.output"))
        if errs:
            raise GateError("Edited change items are not valid: " + "; ".join(errs[:5]))
        run.set_output("cr_analyzer", edited)
        run.write_json(run.agent_dir("cr_analyzer") / "output.edited.json", edited)
    elif gate == "gate_2":
        required = ("change_items", "requirement_impacts", "proposed_requirements", "api_changes", "new_endpoints",
                    "test_case_actions", "new_test_cases", "test_code_impact")
        missing = [k for k in required if k not in edited]
        if missing:
            raise GateError(f"Edited report is missing sections: {', '.join(missing)}")
        cr = {"items": edited["change_items"]}
        ri = {"impacts": edited["requirement_impacts"], "proposed_requirements": edited["proposed_requirements"]}
        api = {"changes": edited["api_changes"], "new_endpoints": edited["new_endpoints"]}
        tci = {"actions": edited["test_case_actions"], "new_test_cases": edited["new_test_cases"]}
        result = validate_analysis(b, cr, ri, api, tci, {"items": edited["test_code_impact"]})
        if not result["passed"]:
            raise GateError("Edited report fails validation: " + "; ".join(i["detail"] for i in result["issues"]
                                                                            if i["severity"] == "error")[:800])
        edited["validation"] = {**result, "history": edited.get("validation", {}).get("history", []) +
                                [{"loop": "edit", "passed": True, "summary": "Re-validated after reviewer edit"}]}
        rp = Path(run.load_state()["outputs"]["report_json"])
        run.write_json(run.agent_dir("report_writer") / "report.before_edit.json", run.read_json(rp))
        run.write_json(rp, edited)
    elif gate == "gate_3":
        report = run.read_json(Path(run.load_state()["outputs"]["report_json"]))
        result = validate_tcd([t["id"] for t in b["test_cases"]], edited, report)
        if not result["passed"]:
            raise GateError("Edited Test Case Document fails validation: " + "; ".join(i["detail"] for i in result["issues"])[:800])
        run.set_output("tcd_updater", edited)
        _render_tcd(run, edited)


def _reset_for_regenerate(run: Run, gate: str, feedback: str) -> None:
    agents = GATE_AGENTS[gate]
    reset = set(agents)
    for a in agents:
        reset.update(downstream(a))

    def f(st):
        for a in agents:
            st["feedback"][a] = [f"Reviewer feedback at {GATE_LABELS[gate]}: {feedback}"]
        for a in reset:
            st["stages"].setdefault(a, {})["status"] = "pending"
        later = PLAN[[i for i, (k, v) in enumerate(PLAN) if v == gate][0] + 1:]
        if gate in ("gate_1", "gate_2"):
            st["stages"].setdefault("validate_analysis", {})["status"] = "pending"
            st["validation_loops"] = 0
            st.get("validation", {}).pop("analysis", None)
        if gate in ("gate_1", "gate_2", "gate_3"):
            st["stages"].setdefault("validate_tcd", {})["status"] = "pending"
            st["stages"].setdefault("tcd_updater", {})["status"] = "pending"
        for k, v in later:
            if k == "gate":
                st["gates"].pop(v, None)
                st["stages"].pop(v, None)
        st["gates"].pop(gate, None)
        st["stages"].pop(gate, None)
        st["history"].append({"at": now_iso(), "gate": gate, "decision": "regenerate", "feedback": feedback})
        if gate == "gate_2":
            st.get("outputs", {}).pop("report_json", None)
        st["status"] = "running"
    run.update(f)


# ------------------------------------------------------------------ runs
def create_run(name: str, inputs: dict, llm_overrides: dict | None = None, gates: dict | None = None,
               validation: dict | None = None, max_fix_loops: int | None = None) -> Run:
    from .providers.registry import resolve_settings
    settings = config.get_settings()
    llm = resolve_settings(llm_overrides or {})
    for k in ("prd", "api_spec", "tcd"):
        if not inputs.get(k):
            raise ValueError(f"Missing input: {k}")
        for p in inputs[k]:
            if not Path(p).exists():
                raise ValueError(f"Input file not found: {p}")
    if not inputs.get("test_code"):
        raise ValueError("Missing input: test_code (folder or git URL)")
    if not inputs.get("cr") and not inputs.get("cr_text"):
        raise ValueError("Missing input: change request (file or pasted text)")
    cfg = {
        "name": name, "inputs": inputs, "llm": llm,
        "gates": {**settings["gates"], **(gates or {}), "gate_2": True},
        "validation": validation or {}, "max_fix_loops": max_fix_loops or settings.get("max_fix_loops", 2),
    }
    run = Run.create(cfg)
    run.event("run", status="created", name=name, provider=llm["provider"],
              label=DEMO_LABEL if llm["provider"] == "demo" else f"{llm['provider']} / {llm['model']}")
    return run


def report_hash(run: Run) -> str | None:
    p = run.load_state().get("outputs", {}).get("report_json")
    return hashlib.sha256(Path(p).read_bytes()).hexdigest() if p and Path(p).exists() else None
