"""Run state on disk: runs/<run_id>/ holds state.json, inputs/, agents/<agent>/,
outputs/, events.jsonl and run_log.json. Writes are atomic."""
from __future__ import annotations

import json
import os
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import config
from .logging_setup import append_jsonl

_locks: dict[str, threading.RLock] = {}
_locks_guard = threading.Lock()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _lock(run_id: str) -> threading.RLock:
    with _locks_guard:
        return _locks.setdefault(run_id, threading.RLock())


class Run:
    def __init__(self, run_id: str, root: Path | None = None):
        self.id = run_id
        self.dir = (root or config.RUNS_DIR) / run_id
        self.inputs_dir = self.dir / "inputs"
        self.agents_dir = self.dir / "agents"
        self.outputs_dir = self.dir / "outputs"
        self.state_file = self.dir / "state.json"
        self.events_file = self.dir / "events.jsonl"

    # ---- creation / loading ----
    @classmethod
    def create(cls, run_config: dict[str, Any], root: Path | None = None) -> "Run":
        run_id = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S") + "-" + secrets.token_hex(3)
        run = cls(run_id, root)
        for d in (run.inputs_dir, run.agents_dir, run.outputs_dir):
            d.mkdir(parents=True, exist_ok=True)
        state = {
            "run_id": run_id, "created_at": now_iso(), "updated_at": now_iso(), "status": "created",
            "config": run_config, "stages": {}, "gates": {}, "feedback": {}, "agent_attempts": {},
            "usage": {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}, "validation_loops": 0,
            "error": None, "history": [],
        }
        run.save_state(state)
        return run

    def exists(self) -> bool:
        return self.state_file.exists()

    def load_state(self) -> dict[str, Any]:
        with _lock(self.id):
            return json.loads(self.state_file.read_text(encoding="utf-8"))

    def save_state(self, state: dict[str, Any]) -> None:
        with _lock(self.id):
            state["updated_at"] = now_iso()
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.state_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.state_file)

    def update(self, fn) -> dict[str, Any]:
        """Read-modify-write the state under the run lock."""
        with _lock(self.id):
            st = self.load_state()
            fn(st)
            self.save_state(st)
            return st

    # ---- events (drive the live pipeline view) ----
    def event(self, kind: str, **data) -> None:
        append_jsonl(self.events_file, {"kind": kind, **data})

    def read_events(self, offset: int = 0) -> tuple[list[dict], int]:
        if not self.events_file.exists():
            return [], 0
        with open(self.events_file, "r", encoding="utf-8") as f:
            f.seek(offset)
            data = f.read()
            new_offset = f.tell()
        events = []
        for line in data.splitlines():
            if line.strip():
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
        return events, new_offset

    # ---- artifacts ----
    def agent_dir(self, agent: str) -> Path:
        d = self.agents_dir / agent
        d.mkdir(parents=True, exist_ok=True)
        return d

    def write_json(self, path: Path, data: Any) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        return path

    def read_json(self, path: Path, default: Any = None) -> Any:
        try:
            return json.loads(Path(path).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return default

    def output(self, agent: str) -> Any:
        """The current accepted output of an agent (None if it has not run)."""
        return self.read_json(self.agents_dir / agent / "output.json")

    def set_output(self, agent: str, data: Any) -> None:
        self.write_json(self.agent_dir(agent) / "output.json", data)


def list_runs(root: Path | None = None) -> list[dict[str, Any]]:
    root = root or config.RUNS_DIR
    out = []
    if not root.exists():
        return out
    for d in sorted(root.iterdir(), reverse=True):
        sf = d / "state.json"
        if sf.exists():
            try:
                st = json.loads(sf.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            out.append({
                "run_id": st["run_id"], "created_at": st["created_at"], "status": st["status"],
                "provider": st["config"].get("llm", {}).get("provider"),
                "model": st["config"].get("llm", {}).get("model"),
                "name": st["config"].get("name", ""), "usage": st.get("usage", {}),
            })
    return out
