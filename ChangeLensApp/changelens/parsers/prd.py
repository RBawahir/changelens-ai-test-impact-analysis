"""Extract requirements (FR/NFR), user stories and named sections from a PRD."""
from __future__ import annotations

import re
from pathlib import Path

from .documents import read_text

REQ_HEADING = re.compile(r"^#{1,6}\s*((?:FR|NFR)-\d+)\s*[—–:\-]+\s*(.+?)\s*$")
ANY_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
REQ_ID = re.compile(r"\b(?:FR|NFR)-\d+\b")
US_ID = re.compile(r"\bUS-\d+\b")


def _split_row(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_prd_text(text: str) -> dict:
    lines = text.replace("\r\n", "\n").split("\n")
    reqs: list[dict] = []
    stories: list[dict] = []
    sections: dict[str, str] = {}
    current = None
    current_section = None
    section_buf: list[str] = []

    def close_section():
        if current_section is not None:
            sections[current_section] = "\n".join(section_buf).strip()

    for line in lines:
        m = REQ_HEADING.match(line)
        h = ANY_HEADING.match(line)
        if m:
            current = {"id": m.group(1), "kind": m.group(1).split("-")[0], "title": m.group(2).strip(),
                       "text_lines": [], "acceptance_criteria": []}
            reqs.append(current)
            continue
        if h:
            level = len(h.group(1))
            if level <= 2:
                close_section()
                title = re.sub(r"^\d+(\.\d+)*\.?\s*", "", h.group(2)).strip()
                current_section, section_buf = title, []
                current = None
            elif current is not None:
                current = None
            if current is None:
                section_buf.append(line)
            continue
        if current is not None:
            s = line.strip()
            if s.startswith(("- ", "* ")):
                current["acceptance_criteria"].append(s[2:].strip())
            elif s:
                current["text_lines"].append(s)
        else:
            section_buf.append(line)
            cells = _split_row(line) if line.strip().startswith("|") else []
            if cells and US_ID.fullmatch(cells[0] or ""):
                stories.append({
                    "id": cells[0],
                    "text": " ".join(c for c in cells[1:4] if c),
                    "req_ids": REQ_ID.findall(" ".join(cells[4:])) or REQ_ID.findall(line),
                })
    close_section()

    out_reqs = []
    for r in reqs:
        body = " ".join(r["text_lines"] + r["acceptance_criteria"])
        out_reqs.append({
            "id": r["id"],
            "kind": r["kind"],
            "title": r["title"],
            "text": body.strip(),
            "acceptance_criteria": r["acceptance_criteria"],
            "user_stories": [s["id"] for s in stories if r["id"] in s["req_ids"]],
        })
    return {"requirements": out_reqs, "user_stories": stories, "sections": sections}


def parse_prd(path: Path) -> dict:
    text = read_text(Path(path))
    result = parse_prd_text(text)
    result["source"] = str(path)
    result["raw_text"] = text
    return result
