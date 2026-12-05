"""Baseline Ingestion Agent: deterministic parsing (tools) + LLM dependency inference."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from ..parsers.openapi_spec import parse_api_spec
from ..parsers.prd import parse_prd
from ..parsers.test_cases import parse_test_case_documents
from ..parsers.test_code import index_test_code, resolve_test_code
from .base import Agent, AgentContext, AgentError

VERSION_RE = re.compile(r"\*{0,2}Version:?\*{0,2}\s*:?\s*v?(\d+(?:\.\d+)*)", re.I)


def _match_function(test_ref: str, functions: list[dict]) -> dict | None:
    if not test_ref:
        return None
    ref = test_ref.replace("\\", "/").strip()
    for f in functions:
        if ref == f["ref"] or ref.endswith("/" + f["ref"]) or f["ref"].endswith("/" + ref) or ref.endswith(f["ref"]):
            return f
    return None


def build_deterministic_model(inputs: dict[str, Any], workdir: Path) -> dict[str, Any]:
    prd = parse_prd(Path(inputs["prd"][0]))
    api = parse_api_spec([Path(p) for p in inputs["api_spec"]])
    tcd = parse_test_case_documents([Path(p) for p in inputs["tcd"]])
    code_root, code_src = resolve_test_code(inputs["test_code"], workdir)
    code = index_test_code(code_root)

    req_ids = {r["id"] for r in prd["requirements"]}
    functions = code["functions"]
    req_to_tc: dict[str, list[str]] = {r: [] for r in sorted(req_ids)}
    tc_to_function: dict[str, str | None] = {}
    gaps: list[dict] = []

    for tc in tcd["test_cases"]:
        for r in tc["req_ids"]:
            if r in req_to_tc:
                req_to_tc[r].append(tc["id"])
            else:
                gaps.append({"type": "unknown_requirement_reference", "id": tc["id"],
                             "detail": f"{tc['id']} references {r}, which is not in the PRD."})
        fn = _match_function(tc["test_ref"], functions)
        if fn is None:
            fn = next((f for f in functions if tc["id"] in f["tc_ids"]), None)
        tc_to_function[tc["id"]] = fn["ref"] if fn else None
        if not tc["req_ids"]:
            gaps.append({"type": "test_case_without_requirement", "id": tc["id"], "detail": f"{tc['id']} has no requirement ID."})
        if fn is None:
            gaps.append({"type": "test_case_without_test_function", "id": tc["id"],
                         "detail": f"{tc['id']} has no matching automated test (ref '{tc['test_ref']}')."})
        elif tc["id"] not in fn["tc_ids"]:
            gaps.append({"type": "test_function_id_mismatch", "id": tc["id"],
                         "detail": f"{fn['ref']} does not mention {tc['id']} in its docstring."})

    tc_ids = {t["id"] for t in tcd["test_cases"]}
    for f in functions:
        if not f["tc_ids"]:
            gaps.append({"type": "test_function_without_test_case", "id": f["ref"],
                         "detail": f"{f['ref']} carries no TC ID."})
        for t in f["tc_ids"]:
            if t not in tc_ids:
                gaps.append({"type": "test_function_unknown_tc", "id": f["ref"],
                             "detail": f"{f['ref']} references {t}, which is not in the Test Case Document."})
    for r, tcs in req_to_tc.items():
        if not tcs:
            gaps.append({"type": "requirement_without_test_case", "id": r, "detail": f"{r} has no test case."})

    endpoint_to_req = {}
    for e in api["endpoints"]:
        key = f"{e['method']} {e['path']}"
        endpoint_to_req[key] = e["req_ids"]
        if not e["req_ids"]:
            gaps.append({"type": "endpoint_without_requirement", "id": key, "detail": f"{key} has no FR/NFR link."})
        for r in e["req_ids"]:
            if r not in req_ids:
                gaps.append({"type": "endpoint_unknown_requirement", "id": key, "detail": f"{key} cites {r}, not in the PRD."})

    m = VERSION_RE.search(prd["raw_text"][:2000])
    version = m.group(1) if m else (api.get("version") or "1.0")
    product = prd["raw_text"].splitlines()[0].lstrip("# ").split("—")[0].strip() if prd["raw_text"] else "Product"

    return {
        "product": product, "version": version,
        "requirements": prd["requirements"], "user_stories": prd["user_stories"],
        "endpoints": api["endpoints"], "schemas": api["schemas"],
        "test_cases": tcd["test_cases"], "test_functions": functions,
        "links": {"req_to_tc": req_to_tc, "tc_to_function": tc_to_function, "endpoint_to_req": endpoint_to_req},
        "dependencies": [], "tc_dependencies": [],
        "sections": {k: v for k, v in prd["sections"].items()
                     if any(w in k.lower() for w in ("data model", "scope", "screens", "assumption"))},
        "gaps": gaps,
        "sources": {"prd": prd["source"], "api_spec": api["sources"], "tcd": tcd["sources"],
                    "test_code": code_src, "test_code_files": code["files"], "conftests": code["conftests"],
                    "parse_warnings": tcd.get("warnings", []) + code["errors"]},
    }


class BaselineIngestionAgent(Agent):
    name = "baseline_ingestion"
    title = "Baseline Ingestion"
    kind = "Tools + LLM"

    def run(self, ctx: AgentContext) -> dict:
        inputs = ctx.run.load_state()["config"]["inputs"]
        try:
            model = build_deterministic_model(inputs, ctx.run.dir)
        except (ValueError, OSError, KeyError, IndexError) as e:
            raise AgentError(f"Could not parse the baseline: {e}") from e
        self.log(ctx, "parsed", requirements=len(model["requirements"]), endpoints=len(model["endpoints"]),
                 test_cases=len(model["test_cases"]), test_functions=len(model["test_functions"]),
                 gaps=len(model["gaps"]))
        ctx.emit("note", agent=self.name, text=(
            f"Parsed {len(model['requirements'])} requirements, {len(model['endpoints'])} endpoints, "
            f"{len(model['test_cases'])} test cases, {len(model['test_functions'])} test functions; "
            f"{len(model['gaps'])} traceability gaps."))

        compact = {
            "requirements": [{"id": r["id"], "title": r["title"], "text": r["text"][:900]} for r in model["requirements"]],
            "data_model_and_scope": {k: v[:3000] for k, v in model["sections"].items()},
            "endpoints": [{"method": e["method"], "path": e["path"], "req_ids": e["req_ids"],
                           "params": [{"name": p["name"], "default": p["default"], "constraints": p["constraints"]}
                                      for p in e["params"]],
                           "request": e["request_schema"], "response": e["response_schema"]} for e in model["endpoints"]],
            "test_cases": [{"id": t["id"], "req_ids": t["req_ids"], "title": t["title"], "test_data": t["test_data"][:200],
                            "expected": t["expected"][:300]} for t in model["test_cases"]],
            "test_functions": [{"ref": f["ref"], "tc_ids": f["tc_ids"], "urls": f["urls_called"],
                                "testids": f["testids_used"][:15], "asserts": f["asserted_literals"][:12]}
                               for f in model["test_functions"]],
        }
        self.save_input(ctx, {"deterministic_model_summary": {k: len(v) if isinstance(v, list) else v
                                                              for k, v in model.items() if k != "sections"},
                              "llm_input": compact})
        inferred = self.call_llm(ctx, {"baseline": compact})

        known = {r["id"] for r in model["requirements"]}
        model["dependencies"] = [d for d in inferred["dependencies"] if d["req_id"] in known]
        tc_known = {t["id"] for t in model["test_cases"]}
        model["tc_dependencies"] = [d for d in inferred["tc_dependencies"] if d["tc_id"] in tc_known]
        model["inference_notes"] = inferred.get("notes", [])
        missing = sorted(known - {d["req_id"] for d in model["dependencies"]})
        if missing:
            model["gaps"].append({"type": "dependency_not_inferred", "id": ",".join(missing),
                                  "detail": "The LLM step returned no data/state dependencies for these requirements."})
        self.validate(model, "baseline_model")
        return model
