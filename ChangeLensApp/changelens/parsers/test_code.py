"""Index pytest test functions with Python's ast: TC/FR IDs from docstrings,
URLs called, data-testids used and literal values asserted."""
from __future__ import annotations

import ast
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

TC_ID = re.compile(r"\bTC-\d+\b")
REQ_ID = re.compile(r"\b(?:FR|NFR)-\d+\b")
TESTID_SEL = re.compile(r"data-testid[\^\$\*]?=\"([^\"]+)\"")
SKIP_DIRS = {"node_modules", ".git", "__pycache__", ".venv", "venv", "dist", ".pytest_cache"}


def _strings(node: ast.AST) -> list[str]:
    out = []
    for n in ast.walk(node):
        if isinstance(n, ast.Constant) and isinstance(n.value, str):
            out.append(n.value)
        elif isinstance(n, ast.JoinedStr):
            out.append("".join(v.value if isinstance(v, ast.Constant) else "{}" for v in n.values))
    return out


def _asserted_literals(fn: ast.AST) -> list[str]:
    lits = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Assert):
            for c in ast.walk(n.test):
                if isinstance(c, ast.Constant) and not isinstance(c.value, bool) and c.value is not None:
                    v = repr(c.value)
                    if v not in lits and len(v) < 60:
                        lits.append(v)
                elif isinstance(c, ast.Dict):
                    try:
                        v = ast.unparse(c)
                        if len(v) < 120:
                            lits.append(v)
                    except Exception:  # noqa: BLE001
                        pass
    return lits[:20]


def _testids(fn: ast.AST) -> list[str]:
    ids = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Call) and getattr(n.func, "attr", "") == "get_by_test_id" and n.args:
            a = n.args[0]
            if isinstance(a, ast.Constant) and isinstance(a.value, str):
                ids.append(a.value)
    for s in _strings(fn):
        ids += TESTID_SEL.findall(s)
    return sorted(set(ids))


def _urls(fn: ast.AST) -> list[str]:
    urls = set()
    for s in _strings(fn):
        for m in re.finditer(r"(/api/[A-Za-z0-9_/{}\-]*|/health\b)", s):
            u = re.sub(r"\{[^}]*\}", "{id}", m.group(1)).rstrip("/")
            urls.add(u)
    return sorted(urls)


def index_test_file(path: Path, root: Path) -> list[dict]:
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src)
    rel = path.relative_to(root).as_posix()
    out = []
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            doc = ast.get_docstring(node) or ""
            fixtures = [a.arg for a in node.args.args]
            out.append({
                "ref": f"{rel}::{node.name}", "file": rel, "function": node.name,
                "tc_ids": TC_ID.findall(doc), "req_ids": REQ_ID.findall(doc), "docstring": doc,
                "fixtures": fixtures, "urls_called": _urls(node), "testids_used": _testids(node),
                "asserted_literals": _asserted_literals(node), "line": node.lineno,
            })
    return out


def resolve_test_code(location: str, workdir: Path) -> tuple[Path, str]:
    """A local folder, or a git URL (cloned shallowly into workdir)."""
    if re.match(r"^(https?://|git@).+", location.strip()):
        if not shutil.which("git"):
            raise ValueError("git is required to read test code from a repository URL.")
        target = Path(tempfile.mkdtemp(prefix="cl_repo_", dir=workdir))
        subprocess.run(["git", "clone", "--depth", "1", location.strip(), str(target)], check=True,
                       capture_output=True, text=True, timeout=300)
        return target, location.strip()
    p = Path(location).expanduser()
    if not p.exists():
        raise ValueError(f"Test code folder not found: {location}")
    return p, str(p)


def index_test_code(root: Path) -> dict:
    root = Path(root)
    files = sorted(p for p in root.rglob("test_*.py") if not (SKIP_DIRS & set(p.parts)))
    functions = []
    errors = []
    for f in files:
        try:
            functions.extend(index_test_file(f, root))
        except SyntaxError as e:
            errors.append(f"{f.relative_to(root).as_posix()}: {e}")
    conftests = sorted(p.relative_to(root).as_posix() for p in root.rglob("conftest.py") if not (SKIP_DIRS & set(p.parts)))
    return {"root": str(root), "files": [f.relative_to(root).as_posix() for f in files], "conftests": conftests,
            "functions": functions, "errors": errors}
