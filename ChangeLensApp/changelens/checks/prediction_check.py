"""Prediction check: run the UNCHANGED baseline test suite against the changed
application and compare actual failures with the report's predictions.

Steps: git worktree at the changed ref -> overlay the baseline ref's tests ->
link git-ignored dependency folders (node_modules) -> pytest --junitxml ->
map test functions to TC IDs -> confusion matrix, precision, recall, misses.
"Uncertain" predictions count as predicted-fail for scoring and are also
reported separately, so they cannot flatter the result.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook

from ..renderers.common import GREEN, RED, YELLOW, xl_sheet
from ..run_store import Run


def _git(repo: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=check)


def _link_dependency_dirs(src_repo: Path, worktree: Path, extra_roots: list[Path] | None = None) -> list[str]:
    linked = []
    candidates = []
    for root in [src_repo, *(extra_roots or [])]:
        if root and root.exists():
            for nm in root.rglob("node_modules"):
                if "node_modules" in nm.parent.parts or not nm.is_dir():
                    continue
                candidates.append((root, nm))
    for root, nm in candidates:
        rel = nm.relative_to(root)
        if len(rel.parts) > 4:
            continue
        target = worktree / rel
        if target.exists() or not target.parent.exists():
            continue
        try:
            os.symlink(nm, target, target_is_directory=True)
        except OSError:
            if os.name == "nt":
                subprocess.run(["cmd", "/c", "mklink", "/J", str(target), str(nm)], capture_output=True)
            else:
                raise
        linked.append(str(rel))
    return linked


def _run_isolated(cmd: list[str], cwd: Path, timeout_s: int) -> subprocess.CompletedProcess:
    """Run pytest in its own process group and kill the whole group afterwards.
    Test suites that start servers (uvicorn, vite preview) can leak child
    processes that keep ports busy; a leaked server would then answer the next
    run's tests with a stale build."""
    kw: dict = {"cwd": cwd, "stdout": subprocess.PIPE, "stderr": subprocess.PIPE, "text": True}
    if os.name == "nt":
        kw["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP  # type: ignore[attr-defined]
    else:
        kw["start_new_session"] = True
    p = subprocess.Popen(cmd, **kw)
    try:
        out, err = p.communicate(timeout=timeout_s)
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
        else:
            import signal
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                pass
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def _parse_junit(path: Path) -> dict[str, str]:
    results: dict[str, str] = {}
    root = ET.parse(path).getroot()
    for tc in root.iter("testcase"):
        cls = tc.get("classname", "")
        name = tc.get("name", "").split("[")[0]
        module = cls.replace(".", "/") + ".py"
        outcome = "pass"
        for child in tc:
            if child.tag in ("failure", "error"):
                outcome = "fail"
            elif child.tag == "skipped":
                outcome = "skipped"
        key = f"{module}::{name}"
        if results.get(key) != "fail":
            results[key] = outcome
    return results


def _match(ref: str, junit: dict[str, str]) -> str | None:
    for k, v in junit.items():
        if k.endswith(ref) or ref.endswith(k.split("/", 1)[-1]) or k.split("/")[-1] == ref.split("/")[-1]:
            return v
    return None


def score(report: dict, baseline: dict, junit: dict[str, str]) -> dict[str, Any]:
    fn_by_tc = baseline["links"]["tc_to_function"]
    rows = []
    for a in report["test_case_actions"]:
        ref = fn_by_tc.get(a["tc_id"])
        actual = _match(ref, junit) if ref else None
        pred = a["predicted_v10_on_v11"]
        rows.append({"tc_id": a["tc_id"], "title": a.get("title", ""), "test_ref": ref, "action": a["action"],
                     "predicted": pred, "actual": actual or "not run", "prediction_reason": a.get("prediction_reason", "")})
    scored = [r for r in rows if r["actual"] in ("pass", "fail")]
    tp = [r for r in scored if r["predicted"] in ("fail", "uncertain") and r["actual"] == "fail"]
    fp = [r for r in scored if r["predicted"] in ("fail", "uncertain") and r["actual"] == "pass"]
    fn = [r for r in scored if r["predicted"] == "pass" and r["actual"] == "fail"]
    tn = [r for r in scored if r["predicted"] == "pass" and r["actual"] == "pass"]
    strict_tp = [r for r in scored if r["predicted"] == "fail" and r["actual"] == "fail"]
    strict_fp = [r for r in scored if r["predicted"] == "fail" and r["actual"] == "pass"]
    prec = len(tp) / (len(tp) + len(fp)) if (tp or fp) else None
    rec = len(tp) / (len(tp) + len(fn)) if (tp or fn) else None
    f1 = 2 * prec * rec / (prec + rec) if prec and rec else None
    sp = len(strict_tp) / (len(strict_tp) + len(strict_fp)) if (strict_tp or strict_fp) else None
    actual_fail = sum(1 for r in scored if r["actual"] == "fail")
    srec = len(strict_tp) / actual_fail if actual_fail else None
    for r in rows:
        if r["actual"] not in ("pass", "fail"):
            r["outcome"] = "not scored"
        elif r in tp:
            r["outcome"] = "TP"
        elif r in fp:
            r["outcome"] = "FP"
        elif r in fn:
            r["outcome"] = "FN"
        else:
            r["outcome"] = "TN"
    return {
        "metrics": {
            "tests_scored": len(scored), "actual_failures": sum(1 for r in scored if r["actual"] == "fail"),
            "predicted_fail_or_uncertain": len(tp) + len(fp), "TP": len(tp), "FP": len(fp), "FN": len(fn), "TN": len(tn),
            "precision": round(prec, 3) if prec is not None else None, "recall": round(rec, 3) if rec is not None else None,
            "f1": round(f1, 3) if f1 is not None else None,
            "strict_precision_fail_only": round(sp, 3) if sp is not None else None,
            "strict_recall_fail_only": round(srec, 3) if srec is not None else None,
            "uncertain_total": sum(1 for r in rows if r["predicted"] == "uncertain"),
            "uncertain_failed": sum(1 for r in scored if r["predicted"] == "uncertain" and r["actual"] == "fail"),
            "not_run": sum(1 for r in rows if r["actual"] not in ("pass", "fail")),
        },
        "rows": rows,
        "misses": {"false_negatives": [r["tc_id"] for r in fn], "false_positives": [r["tc_id"] for r in fp]},
    }


class CheckSetupError(RuntimeError):
    """A problem with the environment or inputs, explained in plain words."""


def preflight(repo_p: Path, baseline_ref: str, changed_ref: str, tests_dir: str, python: str | None) -> list[str]:
    """Check everything the prediction check needs before touching anything."""
    problems = []
    if not shutil.which("git"):
        problems.append("Git is not installed or not on PATH for the Python running ChangeLens. Install Git for Windows "
                        "(https://git-scm.com/download/win, or 'winget install Git.Git'), then close this window, "
                        "open a new Command Prompt and run start.bat again.")
        return problems
    if not repo_p.exists():
        problems.append(f"Repository folder not found: {repo_p}")
        return problems
    if _git(repo_p, "rev-parse", "--git-dir", check=False).returncode != 0:
        problems.append(f"{repo_p} is not a git repository.")
        return problems
    for ref in (baseline_ref, changed_ref):
        if _git(repo_p, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}", check=False).returncode != 0:
            problems.append(f"Git ref '{ref}' does not exist in {repo_p} (check the tag or branch name).")
    if not problems and _git(repo_p, "cat-file", "-e", f"{baseline_ref}:{tests_dir}", check=False).returncode != 0:
        problems.append(f"'{tests_dir}' does not exist at {baseline_ref}.")
    py = python or sys.executable
    if not Path(py).exists() and not shutil.which(py):
        problems.append(f"Python for the tests not found: {py}")
    else:
        r = subprocess.run([py, "-c", "import pytest"], capture_output=True, text=True)
        if r.returncode != 0:
            problems.append(f"pytest is not installed for {py}. Install the app's test packages into it first.")
    return problems


IGNORE = shutil.ignore_patterns(".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache", "dist",
                                "*.db", "*.db-journal", "*.log")


def _tree_hash(root: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    for f in sorted(p for p in root.rglob("*") if p.is_file() and not any(
            x in p.parts for x in ("__pycache__", ".pytest_cache")) and p.suffix not in (".db", ".log", ".pyc")):
        h.update(f.relative_to(root).as_posix().encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


def _venv_python(root: Path) -> Path | None:
    for rel in (".venv/Scripts/python.exe", "venv/Scripts/python.exe", ".venv/bin/python", "venv/bin/python"):
        p = root / rel
        if p.exists():
            return p
    return None


def _has_pytest(py: str) -> bool:
    try:
        return subprocess.run([py, "-c", "import pytest"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def pick_python(python: str | None, roots: list[Path]) -> tuple[str, str]:
    """The Python that runs the app's tests. Explicit choice wins; otherwise the
    app's own virtual environment (it has the app's packages); otherwise ChangeLens's."""
    if python:
        return python, "as entered"
    found = [v for v in (_venv_python(r) for r in roots if r) if v]
    for v in found:
        if _has_pytest(str(v)):
            return str(v), f"the app's own virtual environment ({v})"
    if found:
        return str(found[0]), f"the app's own virtual environment ({found[0]})"
    return sys.executable, "ChangeLens's own Python"


def collection_problem(py: str, cwd: Path, targets: list[str]) -> str | None:
    """Collect the tests without running them; turn import errors into plain words."""
    r = subprocess.run([py, "-m", "pytest", "--collect-only", "-q", "-p", "no:cacheprovider", *targets],
                       cwd=cwd, capture_output=True, text=True, timeout=600)
    if r.returncode in (0, 5):
        return None
    out = r.stdout + r.stderr
    import re as _re
    m = _re.search(r"No module named '([^']+)'", out)
    if m:
        return (f"The Python used for the tests ({py}) is missing the package '{m.group(1)}' that the app's tests need. "
                "Install the app's packages and test packages into it (Books Tracker: run run_tests.bat once in the "
                "BookTrackerApp folder), or put the app's own Python in 'Python for the tests'.")
    tail = "\n".join(l for l in out.strip().splitlines()[-6:])
    return f"pytest could not collect the tests with {py}: {tail}"


def preflight_folders(changed_app: Path, baseline_tests: Path, python: str | None) -> list[str]:
    problems = []
    if not changed_app.is_dir():
        problems.append(f"Changed app folder not found: {changed_app}")
    if not baseline_tests.is_dir():
        problems.append(f"Baseline tests folder not found: {baseline_tests}")
    elif not any(baseline_tests.rglob("test_*.py")):
        problems.append(f"No test_*.py files in {baseline_tests}")
    py = python or sys.executable
    if not Path(py).exists() and not shutil.which(py):
        problems.append(f"Python for the tests not found: {py}")
    elif not _has_pytest(py):
        problems.append(f"pytest is not installed for {py}. Install the app's test packages into it first "
                        "(Books Tracker: run run_tests.bat once in the BookTrackerApp folder).")
    return problems


def run_prediction_check_folders(run_id: str, changed_app_dir: str, baseline_tests_dir: str, tests_dir: str = "tests",
                                 pytest_args: list[str] | None = None, python: str | None = None,
                                 timeout_s: int = 1800) -> dict:
    """Git-free mode: copy the changed app to a temp folder, replace its tests
    folder with the baseline tests, run them, score the predictions."""
    run = Run(run_id)
    st = run.load_state()
    if "report_json" not in st.get("outputs", {}):
        raise ValueError("This run has no Impact Report yet.")
    report = run.read_json(Path(st["outputs"]["report_json"]))
    baseline = run.output("baseline_ingestion")
    changed = Path(changed_app_dir.strip().strip('"')).resolve()
    base_tests = Path(baseline_tests_dir.strip().strip('"')).resolve()
    python, python_source = pick_python(python, [changed, base_tests.parent])
    run.event("check", status="running", text=f"Tests will run with {python_source}")
    problems = preflight_folders(changed, base_tests, python)
    if problems:
        raise CheckSetupError(" ".join(problems))
    out_dir = run.outputs_dir
    work = Path(tempfile.mkdtemp(prefix="cl_check_"))
    wt = work / "app"
    t0 = time.time()
    run.event("check", status="running", text=f"Copying {changed} and overlaying tests from {base_tests}")
    try:
        shutil.copytree(changed, wt, ignore=IGNORE)
        own_tests = wt / tests_dir
        own_hash = _tree_hash(own_tests) if own_tests.exists() else None
        if own_tests.exists():
            shutil.rmtree(own_tests)
        shutil.copytree(base_tests, own_tests, ignore=IGNORE)
        base_hash = _tree_hash(own_tests)
        linked = _link_dependency_dirs(changed, wt, [base_tests.parent])
        problem = collection_problem(python, wt, pytest_args or [tests_dir])
        if problem:
            raise CheckSetupError(problem)
        junit = work / "junit.xml"
        cmd = [python or sys.executable, "-m", "pytest", *(pytest_args or [tests_dir]), "-q", "-p", "no:cacheprovider",
               f"--junitxml={junit}"]
        run.event("check", status="running", text="Running: " + " ".join(cmd[1:]))
        proc = _run_isolated(cmd, wt, timeout_s)
        (out_dir / "prediction_check_pytest_output.txt").write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")
        if not junit.exists():
            raise RuntimeError("pytest produced no JUnit report:\n" + (proc.stdout + proc.stderr)[-2000:])
        scored = score(report, baseline, _parse_junit(junit))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    result = {
        "run_id": run_id, "mode": "folders", "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "changed_app_dir": str(changed), "baseline_tests_dir": str(base_tests),
        "baseline_ref": f"tests from {base_tests}", "changed_ref": f"app from {changed}",
        "commits": {"baseline tests fingerprint": base_hash, "changed app's own tests fingerprint": own_hash or "(none)"},
        "pytest_command": " ".join(cmd[1:]), "pytest_exit_code": proc.returncode,
        "pytest_summary": (proc.stdout.strip().splitlines() or [""])[-1], "duration_s": round(time.time() - t0, 1),
        "tests_overlaid_from_baseline": ("identical to the changed app's own tests" if own_hash == base_hash
                                         else "baseline tests differ from the changed app's own tests (overlaid)"),
        "linked_dependency_dirs": linked, "python_for_tests": f"{python} ({python_source})",
        "demo_mode": report.get("demo_mode"), **scored,
    }
    return _save_result(run, report, result)


def _save_result(run: Run, report: dict, result: dict) -> dict:
    out_dir = run.outputs_dir
    run.write_json(out_dir / f"Prediction_Check_{report['cr_id']}.json", result)
    _render(result, out_dir / f"Prediction_Check_{report['cr_id']}.xlsx")

    def f(s):
        s.setdefault("outputs", {})["prediction_check_json"] = str(out_dir / f"Prediction_Check_{report['cr_id']}.json")
        s["outputs"]["prediction_check_xlsx"] = str(out_dir / f"Prediction_Check_{report['cr_id']}.xlsx")
        s["prediction_check"] = result["metrics"]
    run.update(f)
    run.event("check", status="done", metrics=result["metrics"])
    return result


def run_prediction_check(run_id: str, repo: str, baseline_ref: str, changed_ref: str, tests_dir: str = "tests",
                         pytest_args: list[str] | None = None, python: str | None = None, timeout_s: int = 1800) -> dict:
    run = Run(run_id)
    st = run.load_state()
    if "report_json" not in st.get("outputs", {}):
        raise ValueError("This run has no Impact Report yet.")
    report = run.read_json(Path(st["outputs"]["report_json"]))
    baseline = run.output("baseline_ingestion")
    repo_p = Path(repo.strip().strip('"')).resolve()
    python, _src = pick_python(python, [repo_p])
    problems = preflight(repo_p, baseline_ref, changed_ref, tests_dir, python)
    if problems:
        raise CheckSetupError(" ".join(problems))
    out_dir = run.outputs_dir
    work = Path(tempfile.mkdtemp(prefix="cl_check_"))
    wt = work / "wt"
    run.event("check", status="running", text=f"Creating worktree at {changed_ref} with tests from {baseline_ref}")
    t0 = time.time()
    try:
        _git(repo_p, "worktree", "add", "--detach", str(wt), changed_ref)
        _git(wt, "checkout", baseline_ref, "--", tests_dir)
        changed_tests = _git(wt, "diff", "--stat", changed_ref, "--", tests_dir, check=False).stdout.strip()
        linked = _link_dependency_dirs(repo_p, wt)
        problem = collection_problem(python, wt, pytest_args or [tests_dir])
        if problem:
            raise CheckSetupError(problem)
        junit = work / "junit.xml"
        cmd = [python or sys.executable, "-m", "pytest", *(pytest_args or [tests_dir]), "-q", "-p", "no:cacheprovider",
               f"--junitxml={junit}"]
        run.event("check", status="running", text="Running: " + " ".join(cmd[1:]))
        proc = _run_isolated(cmd, wt, timeout_s)
        (out_dir / "prediction_check_pytest_output.txt").write_text(proc.stdout + "\n" + proc.stderr, encoding="utf-8")
        if not junit.exists():
            raise RuntimeError("pytest produced no JUnit report:\n" + (proc.stdout + proc.stderr)[-2000:])
        results = _parse_junit(junit)
        scored = score(report, baseline, results)
    finally:
        _git(repo_p, "worktree", "remove", "--force", str(wt), check=False)
        shutil.rmtree(work, ignore_errors=True)
    result = {
        "run_id": run_id, "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "mode": "git", "repo": str(repo_p), "baseline_ref": baseline_ref, "changed_ref": changed_ref,
        "commits": {baseline_ref: _git(repo_p, "rev-parse", "--short", f"{baseline_ref}^{{commit}}").stdout.strip(),
                    changed_ref: _git(repo_p, "rev-parse", "--short", f"{changed_ref}^{{commit}}").stdout.strip()},
        "pytest_command": " ".join(cmd[1:]), "pytest_exit_code": proc.returncode,
        "pytest_summary": (proc.stdout.strip().splitlines() or [""])[-1], "duration_s": round(time.time() - t0, 1),
        "tests_overlaid_from_baseline": changed_tests or "(tests identical at both refs)", "linked_dependency_dirs": linked,
        "demo_mode": report.get("demo_mode"), **scored,
    }
    return _save_result(run, report, result)


def _render(res: dict, path: Path) -> None:
    wb = Workbook()
    m = res["metrics"]
    xl_sheet(wb, "Summary", ["Metric", "Value"], [[k, v] for k, v in m.items()] + [
        ["pytest", res["pytest_summary"]], ["Command", res["pytest_command"]],
        ["Compared", f"{res['baseline_ref']} on {res['changed_ref']} ({res.get('mode', 'git')} mode); {res['commits']}"],
        ["Scoring", "Predicted 'fail' or 'uncertain' counts as predicted-fail. Strict metrics use 'fail' only."]], [34, 90], first=True)
    fill = {"TP": GREEN, "TN": None, "FP": YELLOW, "FN": RED, "not scored": YELLOW}
    xl_sheet(wb, "Per Test Case", ["TC", "Title", "Test", "Action", "Predicted", "Actual", "Outcome", "Prediction reason"],
             [[r["tc_id"], r["title"], r["test_ref"], r["action"], r["predicted"], r["actual"], r["outcome"], r["prediction_reason"]]
              for r in res["rows"]], [8, 36, 50, 12, 11, 10, 10, 70], fills=[fill.get(r["outcome"]) for r in res["rows"]])
    wb.save(str(path))
