"""ChangeLens command line.

  python -m changelens.cli run --prd PRD.md --api openapi.yaml --tcd TCD.xlsx --tests tests/ --cr CR-001.md [--provider demo]
  python -m changelens.cli status <run_id>
  python -m changelens.cli decide <run_id> --gate gate_2 --decision approve --approver "Name"
  python -m changelens.cli resume <run_id>
  python -m changelens.cli check <run_id> --repo <git repo> --baseline-ref v1.0 --changed-ref v1.1
  python -m changelens.cli check <run_id> --changed-app-dir <v1.1 folder> --baseline-tests-dir <v1.0 tests folder>
  python -m changelens.cli serve [--port 8765]

`run` stops at every enabled gate; Gate 2 (Impact Report) always stops.
"""
from __future__ import annotations

import argparse
import json
import sys

from . import config
from .logging_setup import setup_logging


def _print_status(run_id: str) -> None:
    from .run_store import Run
    st = Run(run_id).load_state()
    print(f"run {run_id}: {st['status']}  provider={st['config']['llm']['provider']}  tokens={st['usage']['total_tokens']}")
    for name, rec in st["stages"].items():
        print(f"  {name:22s} {rec.get('status', ''):10s} {rec.get('duration_s', '')}")
    if st.get("error"):
        print("  error:", st["error"])
    for k, v in st.get("outputs", {}).items():
        print(f"  output {k}: {v}")


def main(argv: list[str] | None = None) -> int:
    config.load_dotenv()
    setup_logging()
    ap = argparse.ArgumentParser(prog="changelens")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="start an analysis run (stops at gates)")
    r.add_argument("--name", default="")
    r.add_argument("--prd", nargs="+", required=True)
    r.add_argument("--api", nargs="+", required=True)
    r.add_argument("--tcd", nargs="+", required=True)
    r.add_argument("--tests", required=True, help="test code folder or git URL")
    r.add_argument("--cr", nargs="+", help="CR file(s)")
    r.add_argument("--cr-text")
    r.add_argument("--provider", choices=["demo", "anthropic", "openai", "claude-cli"])
    r.add_argument("--model")
    r.add_argument("--temperature", type=float)
    r.add_argument("--max-tokens", type=int)
    r.add_argument("--demo-delay", type=float)
    r.add_argument("--no-gate-1", action="store_true")
    r.add_argument("--no-gate-3", action="store_true")

    s = sub.add_parser("status")
    s.add_argument("run_id")

    d = sub.add_parser("decide", help="record a gate decision and continue")
    d.add_argument("run_id")
    d.add_argument("--gate", required=True, choices=["gate_1", "gate_2", "gate_3"])
    d.add_argument("--decision", required=True, choices=["approve", "edit", "regenerate", "reject"])
    d.add_argument("--approver", default="")
    d.add_argument("--comment", default="")
    d.add_argument("--feedback", default="")
    d.add_argument("--edited-file", help="JSON file with the edited output (for --decision edit)")

    rs = sub.add_parser("resume", help="resume a failed run from its failed stage")
    rs.add_argument("run_id")

    c = sub.add_parser("check", help="prediction check: run the unchanged baseline tests against the changed app")
    c.add_argument("run_id")
    c.add_argument("--repo", help="git mode: repository with both refs")
    c.add_argument("--changed-app-dir", help="folder mode (no Git): the changed application folder")
    c.add_argument("--baseline-tests-dir", help="folder mode (no Git): the unchanged baseline tests folder")
    c.add_argument("--baseline-ref", default="v1.0")
    c.add_argument("--changed-ref", default="v1.1")
    c.add_argument("--tests-dir", default="tests")
    c.add_argument("--pytest-args", default="tests/api tests/ui")
    c.add_argument("--python", default=sys.executable)

    v = sub.add_parser("serve")
    v.add_argument("--host", default="127.0.0.1")
    v.add_argument("--port", type=int, default=8765)

    a = ap.parse_args(argv)
    from . import orchestrator

    if a.cmd == "run":
        inputs = {"prd": a.prd, "api_spec": a.api, "tcd": a.tcd, "test_code": a.tests, "cr": a.cr or [], "cr_text": a.cr_text or ""}
        llm = {"provider": a.provider, "model": a.model, "temperature": a.temperature, "max_tokens": a.max_tokens,
               "demo_delay": a.demo_delay}
        gates = {}
        if a.no_gate_1:
            gates["gate_1"] = False
        if a.no_gate_3:
            gates["gate_3"] = False
        run = orchestrator.create_run(a.name or "CLI run", inputs, llm, gates)
        print(f"run id: {run.id}")
        orchestrator.start_pipeline(run.id, background=False)
        _print_status(run.id)
        return 0 if run.load_state()["status"] not in ("failed",) else 1
    if a.cmd == "status":
        _print_status(a.run_id)
        return 0
    if a.cmd == "decide":
        edited = json.loads(open(a.edited_file, encoding="utf-8").read()) if a.edited_file else None
        orchestrator.decide(a.run_id, a.gate, a.decision, a.approver, a.comment, a.feedback, edited, background=False)
        _print_status(a.run_id)
        return 0
    if a.cmd == "resume":
        orchestrator.start_pipeline(a.run_id, background=False)
        _print_status(a.run_id)
        return 0
    if a.cmd == "check":
        from .checks.prediction_check import run_prediction_check, run_prediction_check_folders
        if a.changed_app_dir and a.baseline_tests_dir:
            res = run_prediction_check_folders(a.run_id, a.changed_app_dir, a.baseline_tests_dir, a.tests_dir,
                                               a.pytest_args.split(), a.python)
        elif a.repo:
            res = run_prediction_check(a.run_id, a.repo, a.baseline_ref, a.changed_ref, a.tests_dir, a.pytest_args.split(), a.python)
        else:
            ap.error("check needs either --repo (git mode) or --changed-app-dir and --baseline-tests-dir (folder mode)")
        print(json.dumps(res["metrics"], indent=2))
        return 0
    if a.cmd == "serve":
        import uvicorn
        print(f"ChangeLens on http://{a.host}:{a.port}")
        uvicorn.run("changelens.main:app", host=a.host, port=a.port, log_level="warning")
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
