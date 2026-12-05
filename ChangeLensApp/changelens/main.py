"""FastAPI app: web UI + JSON endpoints. Start with `start.bat` / `./start.sh`
or `python -m changelens.cli serve`."""
from __future__ import annotations

import asyncio
import difflib
import html
import json
import shutil
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import config, orchestrator
from .logging_setup import setup_logging
from .providers.catalog import CATALOG_CHECKED, MODELS, PROVIDERS
from .providers.demo_provider import DEMO_LABEL
from .providers.registry import build_provider, resolve_settings
from .run_store import Run, list_runs

config.load_dotenv()
setup_logging()
config.RUNS_DIR.mkdir(parents=True, exist_ok=True)
config.DATA_DIR.mkdir(parents=True, exist_ok=True)

app = FastAPI(title="ChangeLens")
app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")
templates = Jinja2Templates(directory=str(config.TEMPLATES_DIR))

AGENT_ROWS = [
    ("baseline_ingestion", "Tools + LLM"), ("cr_analyzer", "LLM"), ("gate_1", "Gate"),
    ("requirement_impact", "LLM"), ("api_impact", "LLM + tools"), ("test_case_impact", "LLM"),
    ("test_code_impact", "Tools + LLM"), ("risk_regression", "LLM"), ("validate_analysis", "Code"),
    ("report_writer", "LLM + renderer"), ("gate_2", "Gate (mandatory)"), ("tcd_updater", "LLM + code"),
    ("validate_tcd", "Code"), ("gate_3", "Gate"),
]
PARALLEL = {"baseline_ingestion": "A", "cr_analyzer": "A", "requirement_impact": "B", "api_impact": "B"}


def sample_inputs() -> dict[str, Any] | None:
    """Paths to the Books Tracker baseline when it sits next to ChangeLensApp."""
    for name in ("BookTrackerApp", "books-tracker"):
        b = config.APP_ROOT.parent / name
        if (b / "docs" / "Books_Tracker_PRD_v1.0.md").exists():
            return {
                "prd": str(b / "docs" / "Books_Tracker_PRD_v1.0.md"),
                "api_spec": f"{b / 'api' / 'openapi.yaml'}\n{b / 'api' / 'API_Spec_v1.0.md'}",
                "tcd": f"{b / 'docs' / 'Test_Case_Document_v1.0.xlsx'}\n{b / 'docs' / 'Test_Case_Document_v1.0.docx'}",
                "test_code": str(b / "tests"),
                "cr": str(b / "change_request" / "CR-001.md"),
                "repo": str(b),
                "baseline_tests": str(b / "tests"),
                "changed_app": str(b.parent / f"{b.name}_v1.1") if (b.parent / f"{b.name}_v1.1").exists() else "",
            }
    return None


def ctx(request: Request, **kw) -> dict[str, Any]:
    s = config.get_settings()
    return {"request": request, "settings": s, "demo_label": DEMO_LABEL, "providers": PROVIDERS, "models": MODELS, **kw}


# ------------------------------------------------------------------ pages
@app.get("/", response_class=HTMLResponse)
def new_run_page(request: Request):
    return templates.TemplateResponse(request, "new_run.html", ctx(request, sample=sample_inputs()))


@app.get("/settings", response_class=HTMLResponse)
def settings_page(request: Request):
    keys = {p: {"source": config.key_source(p), "masked": config.mask(config.get_api_key(p))} for p in ("anthropic", "openai")}
    return templates.TemplateResponse(request, "settings.html", ctx(request, keys=keys, catalog_checked=CATALOG_CHECKED))


@app.get("/history", response_class=HTMLResponse)
def history_page(request: Request):
    return templates.TemplateResponse(request, "history.html", ctx(request, runs=list_runs()))


def _load_run(run_id: str) -> Run:
    run = Run(run_id)
    if not run.exists() or "/" in run_id or ".." in run_id:
        raise HTTPException(404, "Run not found")
    return run


@app.get("/runs/{run_id}", response_class=HTMLResponse)
def run_page(request: Request, run_id: str):
    run = _load_run(run_id)
    st = run.load_state()
    gate = st["status"].replace("awaiting_", "") if st["status"].startswith("awaiting_") else None
    gate_payload = None
    if gate == "gate_1":
        gate_payload = run.output("cr_analyzer")
    elif gate == "gate_2":
        gate_payload = run.read_json(Path(st["outputs"]["report_json"]))
    elif gate == "gate_3":
        gate_payload = run.read_json(Path(st["outputs"]["tcd_json"]))
    files = sorted(p.name for p in run.outputs_dir.glob("*") if p.is_file()) if run.outputs_dir.exists() else []
    rows = []
    for name, kind in AGENT_ROWS:
        rec = st["stages"].get(name, {})
        rows.append({"name": name, "title": orchestrator.STAGE_TITLES.get(name, name), "kind": kind, "group": PARALLEL.get(name),
                     **rec})
    return templates.TemplateResponse(request, "run.html", ctx(
        request, run=st, rows=rows, gate=gate, gate_label=orchestrator.GATE_LABELS.get(gate or "", ""),
        gate_payload=gate_payload, gate_json=json.dumps(gate_payload, indent=1, ensure_ascii=False) if gate_payload else "",
        files=files, sample=sample_inputs(), is_demo=st["config"]["llm"]["provider"] == "demo",
        git_available=bool(shutil.which("git"))))


@app.get("/runs/{run_id}/agents/{agent}", response_class=HTMLResponse)
def agent_page(request: Request, run_id: str, agent: str):
    run = _load_run(run_id)
    d = run.agents_dir / agent
    if not d.exists() or "/" in agent or ".." in agent:
        raise HTTPException(404, "No records for this agent")
    files = []
    for p in sorted(d.glob("*")):
        text = p.read_text(encoding="utf-8", errors="replace")
        files.append({"name": p.name, "size": len(text), "text": text[:400_000]})
    st = run.load_state()
    return templates.TemplateResponse(request, "agent.html", ctx(request, run=st, agent=agent, files=files,
                                                                 stage=st["stages"].get(agent, {}),
                                                                 title=orchestrator.STAGE_TITLES.get(agent, agent)))


def _diff_html(a: str, b: str) -> str:
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a.split(" "), b.split(" ")).get_opcodes():
        if tag == "equal":
            out.append(html.escape(" ".join(a.split(" ")[i1:i2])))
        if tag in ("delete", "replace"):
            out.append(f"<del>{html.escape(' '.join(a.split(' ')[i1:i2]))}</del>")
        if tag in ("insert", "replace"):
            out.append(f"<ins>{html.escape(' '.join(b.split(' ')[j1:j2]))}</ins>")
    return " ".join(out)


@app.get("/runs/{run_id}/compare", response_class=HTMLResponse)
def compare_page(request: Request, run_id: str, filter: str = "changed"):
    run = _load_run(run_id)
    st = run.load_state()
    if "tcd_json" not in st.get("outputs", {}):
        raise HTTPException(409, "Test Case Document v1.1 has not been produced yet (it is created only after Gate 2 approval).")
    doc = run.read_json(Path(st["outputs"]["tcd_json"]))
    rows = []
    for t in doc["test_cases"]:
        if filter == "changed" and t["action"] == "Keep":
            continue
        fields = []
        for f in ("title", "preconditions", "steps", "test_data", "expected"):
            old = (t["v10"] or {}).get(f, "") if t["v10"] else ""
            new = t.get(f, "")
            fields.append({"name": f, "old": old, "new": new, "changed": f in t["changed_fields"],
                           "diff": _diff_html(old, new) if t["v10"] and f in t["changed_fields"] else html.escape(new)})
        rows.append({**t, "fields": fields})
    return templates.TemplateResponse(request, "compare.html", ctx(request, run=st, doc=doc, rows=rows, filter=filter))


@app.get("/runs/{run_id}/files/{name}")
def download(run_id: str, name: str):
    run = _load_run(run_id)
    p = (run.outputs_dir / name).resolve()
    if run.outputs_dir.resolve() not in p.parents or not p.exists():
        raise HTTPException(404, "File not found")
    return FileResponse(str(p), filename=name)


# ------------------------------------------------------------------ API
def _lines(v: str) -> list[str]:
    return [x.strip().strip('"') for x in (v or "").replace(";", "\n").splitlines() if x.strip()]


async def _save_uploads(run_dir: Path, uploads: list[UploadFile] | None, sub: str) -> list[str]:
    out = []
    for u in uploads or []:
        if not u or not u.filename:
            continue
        d = run_dir / sub
        d.mkdir(parents=True, exist_ok=True)
        dest = d / Path(u.filename).name
        with open(dest, "wb") as f:
            shutil.copyfileobj(u.file, f)
        out.append(str(dest))
    return out


@app.post("/api/runs")
async def create_run_api(
    name: str = Form(""), prd_path: str = Form(""), api_path: str = Form(""), tcd_path: str = Form(""),
    test_code: str = Form(""), cr_path: str = Form(""), cr_text: str = Form(""),
    provider: str = Form(""), model: str = Form(""), custom_model: str = Form(""), temperature: str = Form(""),
    max_tokens: str = Form(""), gate_1: str = Form(""), gate_3: str = Form(""),
    prd_files: list[UploadFile] | None = File(None), api_files: list[UploadFile] | None = File(None),
    tcd_files: list[UploadFile] | None = File(None), cr_files: list[UploadFile] | None = File(None),
    test_zip: UploadFile | None = File(None),
):
    staging = config.RUNS_DIR / "_uploads" / f"u{abs(hash((name, prd_path, cr_text))) % 10**8}"
    inputs = {
        "prd": await _save_uploads(staging, prd_files, "prd") or _lines(prd_path),
        "api_spec": await _save_uploads(staging, api_files, "api") or _lines(api_path),
        "tcd": await _save_uploads(staging, tcd_files, "tcd") or _lines(tcd_path),
        "cr": await _save_uploads(staging, cr_files, "cr") or _lines(cr_path),
        "cr_text": cr_text.strip(),
        "test_code": test_code.strip().strip('"'),
    }
    if test_zip and test_zip.filename:
        import zipfile
        zdir = staging / "test_code"
        zdir.mkdir(parents=True, exist_ok=True)
        zp = staging / "tests.zip"
        with open(zp, "wb") as f:
            shutil.copyfileobj(test_zip.file, f)
        with zipfile.ZipFile(zp) as z:
            for m in z.namelist():
                if m.startswith("/") or ".." in Path(m).parts:
                    raise HTTPException(400, "Unsafe path in zip")
            z.extractall(zdir)
        inputs["test_code"] = str(zdir)
    if inputs["cr_text"]:
        inputs["cr"] = []
    llm = {"provider": provider, "model": model, "custom_model": custom_model,
           "temperature": temperature or None, "max_tokens": max_tokens or None}
    try:
        run = orchestrator.create_run(name or "Web run", inputs, llm,
                                      {"gate_1": gate_1 == "on", "gate_3": gate_3 == "on"})
    except ValueError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    # snapshot small input documents into the run folder
    for k in ("prd", "api_spec", "tcd", "cr"):
        for p in inputs[k]:
            try:
                dst = run.inputs_dir / k
                dst.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst / Path(p).name)
            except OSError:
                pass
    orchestrator.start_pipeline(run.id)
    return {"run_id": run.id, "url": f"/runs/{run.id}"}


@app.get("/api/runs/{run_id}/state")
def run_state(run_id: str):
    st = _load_run(run_id).load_state()
    return {k: st[k] for k in ("run_id", "status", "stages", "gates", "usage", "validation_loops", "error")} | {
        "outputs": {k: Path(v).name for k, v in st.get("outputs", {}).items()},
        "running": orchestrator.is_running(run_id), "prediction_check": st.get("prediction_check")}


@app.get("/api/runs/{run_id}/events")
async def run_events(run_id: str, request: Request, offset: int = 0):
    run = _load_run(run_id)

    async def gen():
        pos = offset
        idle = 0
        while True:
            if await request.is_disconnected():
                break
            events, pos = run.read_events(pos)
            for e in events:
                yield f"data: {json.dumps(e)}\n\n"
            if events:
                idle = 0
            else:
                idle += 1
                if idle % 30 == 0:
                    yield ": keep-alive\n\n"
            yield f"event: offset\ndata: {pos}\n\n" if events else ""
            await asyncio.sleep(0.3)

    return StreamingResponse(gen(), media_type="text/event-stream", headers={"Cache-Control": "no-cache"})


@app.post("/api/runs/{run_id}/gates/{gate}")
async def gate_decision(run_id: str, gate: str, request: Request):
    _load_run(run_id)
    body = await request.json()
    try:
        orchestrator.decide(run_id, gate, body.get("decision", ""), body.get("approver", ""), body.get("comment", ""),
                            body.get("feedback", ""), body.get("edited"))
    except orchestrator.GateError as e:
        return JSONResponse({"error": str(e)}, status_code=400)
    return {"ok": True}


@app.post("/api/runs/{run_id}/resume")
def resume(run_id: str):
    st = _load_run(run_id).load_state()
    if st["status"] not in ("failed",):
        return JSONResponse({"error": f"Only failed runs can be resumed (status: {st['status']})."}, status_code=400)
    orchestrator.start_pipeline(run_id)
    return {"ok": True}


@app.post("/api/runs/{run_id}/check")
async def prediction_check(run_id: str, request: Request):
    _load_run(run_id)
    body = await request.json()
    from .checks.prediction_check import run_prediction_check, run_prediction_check_folders
    python = (body.get("python") or "").strip().strip('"') or None
    targets = (body.get("pytest_args") or "tests").split()
    tests_dir = body.get("tests_dir", "tests")

    def work():
        if body.get("mode") == "folders":
            return run_prediction_check_folders(run_id, body.get("changed_app", ""), body.get("baseline_tests", ""),
                                                tests_dir, targets, python)
        return run_prediction_check(run_id, body.get("repo", ""), body.get("baseline_ref", "v1.0"),
                                    body.get("changed_ref", "v1.1"), tests_dir, targets, python)
    try:
        res = await asyncio.to_thread(work)
    except Exception as e:  # noqa: BLE001
        from .checks.prediction_check import CheckSetupError
        msg = str(e) if isinstance(e, CheckSetupError) else f"{type(e).__name__}: {e}"
        return JSONResponse({"error": msg}, status_code=400)
    return {"metrics": res["metrics"], "misses": res["misses"]}


@app.post("/api/settings")
async def save_settings(request: Request):
    body = await request.json()
    keys = body.pop("api_keys", {}) or {}
    for p, k in keys.items():
        if p in ("anthropic", "openai") and k is not None:
            if k == "__clear__":
                config.save_api_key(p, None)
            elif k.strip():
                config.save_api_key(p, k.strip())
    if "temperature" in body:
        body["temperature"] = None if body["temperature"] in ("", None) else float(body["temperature"])
    if "max_tokens" in body and body["max_tokens"]:
        body["max_tokens"] = int(body["max_tokens"])
    config.save_settings(body)
    return {"ok": True, "keys": {p: {"source": config.key_source(p), "masked": config.mask(config.get_api_key(p))}
                                 for p in ("anthropic", "openai")}}


@app.post("/api/settings/test")
async def test_connection(request: Request):
    body = await request.json()
    resolved = resolve_settings({"provider": body.get("provider"), "model": body.get("model"),
                                 "custom_model": body.get("custom_model")})
    try:
        res = await asyncio.to_thread(lambda: build_provider(resolved).test_connection())
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "message": str(e)}
    return {"ok": res.ok, "message": res.message, "model": res.model}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/favicon.ico")
def favicon():
    return RedirectResponse("/static/favicon.svg")
