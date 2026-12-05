import json
import logging
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from changelens import config, orchestrator
from changelens.agents.tcd_updater import GateNotApprovedError
from changelens.agents.validator import validate_analysis
from changelens.checks.prediction_check import score
from changelens.logging_setup import RedactingFilter, redact
from changelens.providers.base import JsonValidationError, LLMProvider, LLMRequest, LLMResponse, TokenUsage, extract_json
from changelens.providers.claude_cli_provider import ClaudeCliProvider
from changelens.providers.demo_provider import DemoProvider
from changelens.providers.openai_provider import OpenAIProvider
from changelens.providers.anthropic_provider import AnthropicProvider
from changelens.run_store import Run

SCHEMA = {"type": "object", "properties": {"n": {"type": "integer"}}, "required": ["n"], "additionalProperties": False}


class ScriptedProvider(LLMProvider):
    name = "scripted"

    def __init__(self, replies):
        super().__init__("m")
        self.replies = list(replies)
        self.prompts = []

    def generate(self, req):
        self.prompts.append(req.prompt)
        return LLMResponse(self.replies.pop(0), TokenUsage(10, 5), "m", self.name)

    def test_connection(self):
        return None


# ---------------- provider layer
def test_extract_json_tolerates_fences_and_prose():
    assert extract_json('Here you go:\n```json\n{"n": 1}\n```') == {"n": 1}
    assert extract_json('noise {"n": 2} trailing') == {"n": 2}


def test_generate_json_retries_with_validation_errors_and_sums_usage():
    p = ScriptedProvider(['{"n": "x"}', '{"n": 3}'])
    data, resp = p.generate_json(LLMRequest(system="s", prompt="p"), SCHEMA)
    assert data == {"n": 3}
    assert resp.attempts == 2
    assert resp.usage.input_tokens == 20 and resp.usage.output_tokens == 10
    assert "previous reply was rejected" in p.prompts[1]


def test_generate_json_gives_up_after_max_retries():
    p = ScriptedProvider(["nope", "{}", '{"n": "x"}'])
    with pytest.raises(JsonValidationError):
        p.generate_json(LLMRequest(system="s", prompt="p"), SCHEMA, max_retries=2)


def test_anthropic_provider_uses_fake_client_and_reports_usage():
    msg = SimpleNamespace(content=[SimpleNamespace(type="text", text='{"n": 5}')], model="claude-opus-5-5",
                          usage=SimpleNamespace(input_tokens=100, output_tokens=7))
    calls = []
    client = SimpleNamespace(messages=SimpleNamespace(create=lambda **kw: calls.append(kw) or msg))
    p = AnthropicProvider(api_key=None, client=client)
    data, resp = p.generate_json(LLMRequest(system="s", prompt="p"), SCHEMA)
    assert data == {"n": 5} and resp.usage.total == 107
    assert calls[0]["model"] == "claude-opus-5-5" and calls[0]["system"] == "s"
    assert "extra_body" not in calls[0]  # no temperature unless set


def test_openai_provider_uses_fake_client():
    resp_obj = SimpleNamespace(output_text='{"n": 9}', model="gpt-6.2-sol", usage=SimpleNamespace(input_tokens=11, output_tokens=2))
    calls = []
    client = SimpleNamespace(responses=SimpleNamespace(create=lambda **kw: calls.append(kw) or resp_obj))
    p = OpenAIProvider(api_key=None, client=client, temperature=0.2)
    data, resp = p.generate_json(LLMRequest(system="s", prompt="p"), SCHEMA)
    assert data == {"n": 9} and resp.usage.total == 13
    assert calls[0]["instructions"] == "s" and calls[0]["temperature"] == 0.2


def test_missing_api_key_is_a_clear_error():
    r = AnthropicProvider(api_key=None).test_connection()
    assert not r.ok and "key is not set" in r.message


def test_claude_cli_provider_parses_json_output(tmp_path):
    fake_exe = tmp_path / "claude"
    fake_exe.write_text("")
    seen = {}

    def runner(cmd, **kw):
        seen["cmd"], seen["input"] = cmd, kw.get("input")
        out = json.dumps({"type": "result", "result": '{"n": 4}', "is_error": False,
                          "usage": {"input_tokens": 30, "output_tokens": 3, "cache_read_input_tokens": 5}})
        return subprocess.CompletedProcess(cmd, 0, out, "")

    p = ClaudeCliProvider(cli_path=str(fake_exe), model="sonnet", runner=runner)
    data, resp = p.generate_json(LLMRequest(system="sys", prompt="the prompt"), SCHEMA)
    assert data == {"n": 4} and resp.usage.input_tokens == 35 and resp.usage.output_tokens == 3
    assert "--model" in seen["cmd"] and "sonnet" in seen["cmd"] and "--tools" in seen["cmd"]
    assert seen["input"].startswith("the prompt")


def test_claude_cli_missing_is_reported(tmp_path):
    r = ClaudeCliProvider(cli_path=str(tmp_path / "nope")).test_connection()
    assert not r.ok and "not found" in r.message


def test_demo_provider_is_offline_and_reports_zero_tokens():
    p = DemoProvider(delay=0)
    r = p.run(LLMRequest(system="", prompt="", task="cr_analyzer"), on_delta=lambda t: None)
    assert json.loads(r.text)["cr_id"] == "CR-001" and r.usage.total == 0
    first = p.fixture_path("test_case_impact", 1).name
    second = p.fixture_path("test_case_impact", 2).name
    later = p.fixture_path("test_case_impact", 5).name
    assert first.endswith("attempt-1.json") and second.endswith("attempt-2.json") and later == second


def test_demo_refuses_other_inputs():
    ok, msg = DemoProvider().supports({"FR-01"}, "CR-999")
    assert not ok and "Books Tracker" in msg


def test_api_keys_are_redacted(monkeypatch, caplog):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-1234567890abcdef1234")
    assert "1234567890abcdef" not in redact("key=sk-test-1234567890abcdef1234")
    rec = logging.LogRecord("x", logging.INFO, "", 0, "using sk-ant-api03-abcdefghijklmnop", None, None)
    RedactingFilter().filter(rec)
    assert "abcdefghijklmnop" not in rec.msg


def test_agents_never_import_vendor_sdks():
    for p in (config.PKG_ROOT / "agents").glob("*.py"):
        src = p.read_text(encoding="utf-8")
        assert "import anthropic" not in src and "import openai" not in src, p.name


# ---------------- validator
def _tiny():
    b = {"requirements": [{"id": "FR-01"}, {"id": "FR-02"}], "test_cases": [{"id": "TC-001"}, {"id": "TC-002"}],
         "endpoints": [{"method": "GET", "path": "/a"}], "test_functions": [{"file": "t.py", "function": "test_a"}]}
    cr = {"items": [{"id": "CHG-01"}]}
    ri = {"impacts": [{"req_id": "FR-01", "change_type": "Modified", "chg_ids": ["CHG-01"]},
                      {"req_id": "FR-02", "change_type": "Not impacted", "chg_ids": []}], "proposed_requirements": []}
    api = {"changes": [{"impact_id": "IMP-A-01", "method": "GET", "path": "/a", "req_ids": ["FR-01"], "chg_ids": ["CHG-01"]}], "new_endpoints": []}
    tci = {"actions": [{"tc_id": "TC-001", "action": "Modify", "req_ids": ["FR-01"], "chg_ids": ["CHG-01"]},
                       {"tc_id": "TC-002", "action": "Keep", "req_ids": ["FR-02"], "chg_ids": []}], "new_test_cases": []}
    code = {"items": [{"file": "t.py", "function": "test_a", "tc_ids": ["TC-001"], "action": "Assertion change"}]}
    return b, cr, ri, api, tci, code


def test_validator_passes_consistent_analysis():
    assert validate_analysis(*_tiny())["passed"]


def test_validator_catches_orphans_invented_ids_and_missing_tests():
    b, cr, ri, api, tci, code = _tiny()
    tci["actions"] = tci["actions"][:1] + [{"tc_id": "TC-099", "action": "Keep", "req_ids": ["FR-09"], "chg_ids": ["CHG-07"]}]
    tci["actions"][0]["action"] = "Keep"
    api["changes"][0]["path"] = "/invented"
    res = validate_analysis(b, cr, ri, api, tci, code)
    rules = {i["rule"] for i in res["issues"]}
    assert not res["passed"] and {"V3", "V4", "V5"} <= rules
    agents = {i["agent"] for i in res["issues"]}
    assert {"test_case_impact", "api_impact"} <= agents


# ---------------- prediction scoring
def test_prediction_scoring_counts_uncertain_as_predicted_fail():
    report = {"test_case_actions": [
        {"tc_id": "TC-1", "action": "Modify", "predicted_v10_on_v11": "fail"},
        {"tc_id": "TC-2", "action": "Keep", "predicted_v10_on_v11": "pass"},
        {"tc_id": "TC-3", "action": "Keep", "predicted_v10_on_v11": "uncertain"},
        {"tc_id": "TC-4", "action": "Keep", "predicted_v10_on_v11": "pass"}]}
    base = {"links": {"tc_to_function": {"TC-1": "api/t.py::a", "TC-2": "api/t.py::b", "TC-3": "api/t.py::c", "TC-4": "api/t.py::d"}}}
    junit = {"tests/api/t.py::a": "fail", "tests/api/t.py::b": "pass", "tests/api/t.py::c": "pass", "tests/api/t.py::d": "fail"}
    m = score(report, base, junit)["metrics"]
    assert (m["TP"], m["FP"], m["FN"], m["TN"]) == (1, 1, 1, 1)
    assert m["precision"] == 0.5 and m["recall"] == 0.5 and m["strict_precision_fail_only"] == 1.0


# ---------------- end-to-end in Demo Mode
def test_demo_run_end_to_end_with_mandatory_gate(sample_inputs):
    run = orchestrator.create_run("pytest", sample_inputs, {"provider": "demo", "demo_delay": 0},
                                  {"gate_1": False, "gate_3": False})
    orchestrator.start_pipeline(run.id, background=False)
    st = run.load_state()
    assert st["status"] == "awaiting_gate_2"
    assert st["validation_loops"] == 1 and st["validation"]["analysis"]["passed"]
    assert "tcd_json" not in st.get("outputs", {})

    # Gate 2 is enforced in code: the updater refuses without an approval...
    agent = orchestrator.AGENTS["tcd_updater"]
    with pytest.raises(GateNotApprovedError):
        agent.check_gate(orchestrator._ctx(run), Path(st["outputs"]["report_json"]))
    with pytest.raises(orchestrator.GateError):
        orchestrator.decide(run.id, "gate_2", "approve", "", background=False)

    orchestrator.decide(run.id, "gate_2", "approve", "QA Manager", background=False)
    st = run.load_state()
    assert st["status"] == "completed"
    doc = json.loads(Path(st["outputs"]["tcd_json"]).read_text(encoding="utf-8"))
    ids = [t["id"] for t in doc["test_cases"]]
    assert all(f"TC-{i:03d}" in ids for i in range(1, 54))           # nothing dropped or renumbered
    assert ids[53] == "TC-054" and len(ids) == len(set(ids))
    retired = [t for t in doc["test_cases"] if t["status"] != "Active"]
    assert retired and all("CR-001" in t["status"] and t["retired_reason"] for t in retired)
    assert all(t["coverage"] > 0 for t in doc["traceability"])
    assert st["validation"]["tcd"]["passed"]
    for k in ("report_docx", "report_xlsx", "tcd_docx", "tcd_xlsx"):
        assert Path(st["outputs"][k]).stat().st_size > 5000
    log = json.loads((run.outputs_dir / "run_log.json").read_text(encoding="utf-8"))
    assert log["total_usage"]["total_tokens"] == 0 and "Demo Mode" in log["token_usage_note"]


def test_tampered_report_after_approval_is_refused(sample_inputs):
    run = orchestrator.create_run("tamper", sample_inputs, {"provider": "demo", "demo_delay": 0}, {"gate_1": False, "gate_3": True})
    orchestrator.start_pipeline(run.id, background=False)
    st = run.load_state()
    rp = Path(st["outputs"]["report_json"])

    def approve_without_running(s):
        s["gates"]["gate_2"] = {"decision": "approved", "approver": "x", "report_sha256": "0" * 64}
    run.update(approve_without_running)
    with pytest.raises(GateNotApprovedError):
        orchestrator.AGENTS["tcd_updater"].check_gate(orchestrator._ctx(run), rp)


def test_gate_edit_is_revalidated(sample_inputs):
    run = orchestrator.create_run("edit", sample_inputs, {"provider": "demo", "demo_delay": 0}, {"gate_1": False})
    orchestrator.start_pipeline(run.id, background=False)
    report = json.loads(Path(run.load_state()["outputs"]["report_json"]).read_text(encoding="utf-8"))
    report["test_case_actions"] = report["test_case_actions"][1:]  # drop TC-001 -> orphan
    with pytest.raises(orchestrator.GateError):
        orchestrator.decide(run.id, "gate_2", "edit", "QA", edited=report, background=False)
    assert run.load_state()["status"] == "awaiting_gate_2"


def test_resume_after_input_files_moved(sample_inputs, tmp_path):
    """Approving Gate 2 must not depend on the original input files still existing."""
    import shutil
    moved = {k: v for k, v in sample_inputs.items()}
    prd_copy = tmp_path / "prd.md"
    shutil.copy(sample_inputs["prd"][0], prd_copy)
    moved["prd"] = [str(prd_copy)]
    run = orchestrator.create_run("moved", moved, {"provider": "demo", "demo_delay": 0}, {"gate_1": False, "gate_3": False})
    orchestrator.start_pipeline(run.id, background=False)
    prd_copy.unlink()
    orchestrator.decide(run.id, "gate_2", "approve", "QA Manager", background=False)
    assert run.load_state()["status"] == "completed"


def test_prediction_preflight_explains_missing_git(monkeypatch, tmp_path):
    from changelens.checks import prediction_check as pc
    monkeypatch.setattr(pc.shutil, "which", lambda name: None)
    probs = pc.preflight(tmp_path, "v1.0", "v1.1", "tests", None)
    assert len(probs) == 1 and "Git is not installed" in probs[0]


def test_prediction_preflight_reports_bad_refs(sample):
    from changelens.checks import prediction_check as pc
    probs = pc.preflight(sample, "v1.0", "no-such-tag", "tests", None)
    assert any("no-such-tag" in p for p in probs)


def test_folder_mode_preflight_explains_problems(tmp_path):
    from changelens.checks import prediction_check as pc
    probs = pc.preflight_folders(tmp_path / "missing_app", tmp_path / "missing_tests", None)
    assert any("Changed app folder not found" in p for p in probs)
    assert any("Baseline tests folder not found" in p for p in probs)
    (tmp_path / "tests").mkdir()
    probs = pc.preflight_folders(tmp_path, tmp_path / "tests", None)
    assert any("No test_*.py" in p for p in probs)


def test_pick_python_prefers_app_venv_and_explains_missing_packages(tmp_path):
    from changelens.checks import prediction_check as pc
    import sys as _sys
    assert pc.pick_python("C:/explicit/python.exe", [tmp_path])[0] == "C:/explicit/python.exe"
    assert pc.pick_python(None, [tmp_path])[0] == _sys.executable          # no venv -> ChangeLens's Python
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("import no_such_pkg_for_changelens\ndef test_a():\n    pass\n")
    msg = pc.collection_problem(_sys.executable, tmp_path, ["tests"])
    assert msg and "no_such_pkg_for_changelens" in msg and "run_tests.bat" in msg
