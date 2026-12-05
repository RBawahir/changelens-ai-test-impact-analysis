"""Extract test cases from a Test Case Document (.xlsx, .docx or .md tables)."""
from __future__ import annotations

import re
from pathlib import Path

from .documents import docx_to_text

TC_ID = re.compile(r"^TC-\d+$")
REQ_ID = re.compile(r"\b(?:FR|NFR)-\d+\b")

COLUMN_ALIASES = {
    "id": ["tc id", "test case id", "id"],
    "req_ids": ["requirement id(s)", "req id(s)", "requirement ids", "requirement id", "requirements", "req id", "req ids"],
    "area": ["area", "level", "layer"],
    "type": ["type", "kind", "test type"],
    "priority": ["priority"],
    "title": ["title", "name", "test case", "summary"],
    "preconditions": ["preconditions", "pre-conditions", "precondition"],
    "steps": ["steps", "test steps"],
    "test_data": ["test data", "data"],
    "expected": ["expected result", "expected results", "expected"],
    "test_ref": ["automated test reference", "test ref(s)", "test reference", "automation reference", "test ref", "automated test"],
}


def _map_header(header: list[str]) -> dict[str, int]:
    norm = [str(h or "").strip().lower() for h in header]
    mapping: dict[str, int] = {}
    for key, aliases in COLUMN_ALIASES.items():
        for a in aliases:
            if a in norm:
                mapping[key] = norm.index(a)
                break
    return mapping


def _rows_to_cases(rows: list[list]) -> list[dict]:
    cases = []
    header_map: dict[str, int] | None = None
    for row in rows:
        cells = ["" if c is None else str(c).strip() for c in row]
        if header_map is None:
            m = _map_header(cells)
            if "id" in m and ("title" in m or "expected" in m):
                header_map = m
            continue
        idv = cells[header_map["id"]] if header_map["id"] < len(cells) else ""
        if not TC_ID.match(idv):
            continue

        def get(k):
            i = header_map.get(k)
            return cells[i] if i is not None and i < len(cells) else ""

        cases.append({
            "id": idv, "req_ids": REQ_ID.findall(get("req_ids")), "area": get("area").lower(),
            "type": get("type"), "priority": get("priority"), "title": get("title"),
            "preconditions": get("preconditions"), "steps": get("steps"), "test_data": get("test_data"),
            "expected": get("expected"), "test_ref": get("test_ref"),
        })
    return cases


def _md_tables(text: str) -> list[list[list[str]]]:
    tables, cur = [], []
    for line in text.splitlines():
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            cur.append(cells)
        elif cur:
            tables.append(cur)
            cur = []
    if cur:
        tables.append(cur)
    return tables


def parse_test_cases(path: Path) -> dict:
    path = Path(path)
    suffix = path.suffix.lower()
    cases: list[dict] = []
    if suffix in (".xlsx", ".xlsm"):
        import openpyxl

        wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
        for ws in wb.worksheets:
            found = _rows_to_cases([list(r) for r in ws.iter_rows(values_only=True)])
            if found:
                cases = found
                break
    else:
        text = docx_to_text(path) if suffix == ".docx" else path.read_text(encoding="utf-8")
        for table in _md_tables(text):
            cases.extend(_rows_to_cases(table))
    if not cases:
        raise ValueError(f"No test cases (TC-xxx rows under a header with a TC ID column) found in {path.name}")
    seen, unique = set(), []
    for c in cases:
        if c["id"] not in seen:
            seen.add(c["id"])
            unique.append(c)
    return {"test_cases": unique, "source": str(path)}


def parse_test_case_documents(paths: list[Path]) -> dict:
    """Merge several renderings of the same TCD (e.g. .xlsx + .docx).
    Spreadsheets are read first; later files only fill fields that are empty."""
    order = sorted(paths, key=lambda p: 0 if Path(p).suffix.lower() in (".xlsx", ".xlsm") else 1)
    merged: dict[str, dict] = {}
    sources, errors = [], []
    for p in order:
        try:
            found = parse_test_cases(p)["test_cases"]
        except ValueError as e:
            errors.append(str(e))
            continue
        sources.append(str(p))
        for c in found:
            if c["id"] not in merged:
                merged[c["id"]] = c
            else:
                for k, v in c.items():
                    if v and not merged[c["id"]].get(k):
                        merged[c["id"]][k] = v
    if not merged:
        raise ValueError("No test cases found in the Test Case Document. " + " ".join(errors))
    cases = sorted(merged.values(), key=lambda c: int(c["id"].split("-")[1]))
    return {"test_cases": cases, "sources": sources, "warnings": errors}
