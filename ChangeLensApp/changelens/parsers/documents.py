"""Turn .md/.txt/.docx/.pdf into plain markdown-ish text."""
from __future__ import annotations

from pathlib import Path


def docx_to_text(path: Path) -> str:
    import docx  # python-docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    d = docx.Document(str(path))
    out: list[str] = []
    body = d.element.body
    for child in body.iterchildren():
        tag = child.tag.split("}")[-1]
        if tag == "p":
            p = Paragraph(child, d)
            text = p.text.strip()
            if not text:
                continue
            style = (p.style.name or "").lower() if p.style is not None else ""
            if style == "title":
                out.append(f"# {text}")
            elif style.startswith("heading"):
                try:
                    lvl = int(style.split()[-1])
                except ValueError:
                    lvl = 1
                out.append("#" * min(lvl + 1, 6) + " " + text)
            elif "list" in style:
                out.append(f"- {text}")
            else:
                out.append(text)
        elif tag == "tbl":
            t = Table(child, d)
            rows = []
            for r in t.rows:
                cells = []
                for c in r.cells:
                    cells.append(c.text.replace("\n", " ").replace("|", "/").strip())
                rows.append(cells)
            if rows:
                out.append("| " + " | ".join(rows[0]) + " |")
                out.append("|" + "---|" * len(rows[0]))
                for r in rows[1:]:
                    out.append("| " + " | ".join(r) + " |")
        out.append("")
    return "\n".join(out)


def pdf_to_text(path: Path) -> str:
    from pypdf import PdfReader

    return "\n".join((page.extract_text() or "") for page in PdfReader(str(path)).pages)


def read_text(path: Path) -> str:
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix == ".docx":
        return docx_to_text(path)
    if suffix == ".pdf":
        return pdf_to_text(path)
    return path.read_text(encoding="utf-8", errors="replace")
