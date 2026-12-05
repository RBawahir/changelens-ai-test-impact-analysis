"""Extract endpoints, parameters, schemas and FR links from an OpenAPI 3.x file,
or from a markdown API spec table as a fallback."""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

METHODS = ("get", "post", "put", "patch", "delete")
REQ_ID = re.compile(r"\b(?:FR|NFR)-\d+\b")


def _ref_name(obj) -> str | None:
    if not isinstance(obj, dict):
        return None
    if "$ref" in obj:
        return obj["$ref"].split("/")[-1]
    for key in ("anyOf", "oneOf", "allOf"):
        for sub in obj.get(key, []):
            n = _ref_name(sub)
            if n:
                return n
    if obj.get("type") == "array":
        n = _ref_name(obj.get("items"))
        return f"{n}[]" if n else None
    return None


def _constraints(schema: dict) -> dict:
    keep = ("minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "maxLength", "minLength",
            "pattern", "multipleOf", "format")
    out = {k: schema[k] for k in keep if k in schema}
    for sub in schema.get("anyOf", []):
        out.update({k: sub[k] for k in keep if k in sub})
    return out


def _type(schema: dict) -> str:
    if "type" in schema:
        return str(schema["type"])
    types = [s.get("type") or _ref_name(s) for s in schema.get("anyOf", []) if isinstance(s, dict)]
    if types:
        return "|".join(str(t) for t in types if t)
    return _ref_name(schema) or "any"


def parse_openapi(path: Path) -> dict:
    text = Path(path).read_text(encoding="utf-8")
    spec = json.loads(text) if str(path).endswith(".json") else yaml.safe_load(text)
    endpoints = []
    for p, item in (spec.get("paths") or {}).items():
        for method in METHODS:
            op = item.get(method)
            if not op:
                continue
            params = []
            for prm in op.get("parameters", []):
                sch = prm.get("schema", {}) or {}
                enum = sch.get("enum") or next((s.get("enum") for s in sch.get("anyOf", []) if s.get("enum")), None)
                params.append({
                    "name": prm.get("name"), "in": prm.get("in"), "required": bool(prm.get("required")),
                    "type": _type(sch), "default": sch.get("default"), "enum": enum,
                    "constraints": _constraints(sch),
                })
            req_schema = None
            body = op.get("requestBody", {}).get("content", {}) if op.get("requestBody") else {}
            for media in body.values():
                req_schema = _ref_name(media.get("schema", {}))
            statuses, resp_schema = [], None
            for code, r in (op.get("responses") or {}).items():
                statuses.append(str(code))
                for media in (r.get("content") or {}).values():
                    if str(code).startswith("2"):
                        resp_schema = _ref_name(media.get("schema", {})) or resp_schema
            endpoints.append({
                "method": method.upper(), "path": p, "operation_id": op.get("operationId", ""),
                "summary": op.get("summary", ""), "req_ids": list(op.get("x-fr-ids", []) or []),
                "params": params, "request_schema": req_schema, "response_schema": resp_schema,
                "status_codes": statuses,
            })
    schemas = []
    for name, sch in ((spec.get("components") or {}).get("schemas") or {}).items():
        fields = []
        required = set(sch.get("required", []))
        for fname, f in (sch.get("properties") or {}).items():
            enum = f.get("enum") or next((s.get("enum") for s in f.get("anyOf", []) if isinstance(s, dict) and s.get("enum")), None)
            ref = _ref_name(f)
            if not enum and ref:
                target = ((spec.get("components") or {}).get("schemas") or {}).get(ref.rstrip("[]"), {})
                enum = target.get("enum")
            fields.append({"name": fname, "type": _type(f), "required": fname in required, "enum": enum,
                           "default": f.get("default"), "constraints": _constraints(f)})
        if "enum" in sch:
            fields.append({"name": "(enum)", "type": sch.get("type", "string"), "required": True,
                           "enum": sch["enum"], "default": None, "constraints": {}})
        schemas.append({"name": name, "fields": fields})
    info = spec.get("info", {})
    return {"title": info.get("title", ""), "version": str(info.get("version", "")),
            "endpoints": endpoints, "schemas": schemas, "source": str(path)}


def parse_api_markdown(path: Path) -> dict:
    """Fallback: a markdown table with Method | Path | FR | Purpose columns."""
    endpoints = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = [c.strip().strip("`") for c in line.strip().strip("|").split("|")]
        if len(cells) >= 2 and cells[0].upper() in {m.upper() for m in METHODS}:
            endpoints.append({"method": cells[0].upper(), "path": cells[1], "operation_id": "",
                              "summary": cells[3] if len(cells) > 3 else "",
                              "req_ids": REQ_ID.findall(cells[2] if len(cells) > 2 else ""),
                              "params": [], "request_schema": None, "response_schema": None, "status_codes": []})
    return {"title": "", "version": "", "endpoints": endpoints, "schemas": [], "source": str(path)}


def parse_api_spec(paths: list[Path]) -> dict:
    """Prefer the OpenAPI file; use markdown only if no OpenAPI file was given."""
    oas = [p for p in paths if Path(p).suffix.lower() in (".yaml", ".yml", ".json")]
    if oas:
        result = parse_openapi(oas[0])
    else:
        mds = [p for p in paths if Path(p).suffix.lower() in (".md", ".txt")]
        if not mds:
            raise ValueError("No API specification file (.yaml/.yml/.json/.md) was provided.")
        result = parse_api_markdown(mds[0])
    result["sources"] = [str(p) for p in paths]
    return result
