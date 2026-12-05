"""Demo Mode: offline replay of curated agent outputs. No network, no key.

Fixtures live in demo/fixtures/<scenario>/<task>.json, optionally with
<task>.attempt-N.json for the Nth time an agent runs in a run (used to show
the validator fix loop). Streaming is simulated by releasing the text in
small chunks with a short delay. Token usage is always reported as 0.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Iterator

from .. import config
from .base import ConnectionResult, LLMProvider, LLMRequest, LLMResponse, ProviderError, StreamEvent, TokenUsage

DEMO_LABEL = "DEMO MODE — no LLM calls"
DEFAULT_SCENARIO = "books_tracker_cr001"


class DemoProvider(LLMProvider):
    name = "demo"
    is_demo = True

    def __init__(self, scenario: str = DEFAULT_SCENARIO, delay: float = 0.02, chunk_chars: int = 400,
                 fixtures_dir: Path | None = None, **_):
        super().__init__("demo-replay", None, 0)
        self.scenario = scenario
        self.delay = delay
        self.chunk_chars = chunk_chars
        self.dir = (fixtures_dir or config.DEMO_DIR) / scenario

    def fixture_path(self, task: str, agent_attempt: int) -> Path:
        for n in range(agent_attempt, 0, -1):
            p = self.dir / f"{task}.attempt-{n}.json"
            if p.exists():
                return p
        p = self.dir / f"{task}.json"
        if not p.exists():
            raise ProviderError(f"Demo Mode has no curated output for task '{task}' in scenario '{self.scenario}'.")
        return p

    def _text(self, req: LLMRequest) -> str:
        attempt = int(req.metadata.get("agent_attempt", 1))
        data = json.loads(self.fixture_path(req.task, attempt).read_text(encoding="utf-8"))
        payload = data.get("response", data)
        return payload if isinstance(payload, str) else json.dumps(payload, indent=1, ensure_ascii=False)

    def generate(self, req: LLMRequest) -> LLMResponse:
        return LLMResponse(self._text(req), TokenUsage(), "demo-replay", self.name, 0.0,
                           raw={"label": DEMO_LABEL})

    def stream(self, req: LLMRequest) -> Iterator[StreamEvent]:
        t0 = time.time()
        text = self._text(req)
        for i in range(0, len(text), self.chunk_chars):
            if self.delay:
                time.sleep(self.delay)
            yield StreamEvent("delta", text[i : i + self.chunk_chars])
        yield StreamEvent("done", response=LLMResponse(text, TokenUsage(), "demo-replay", self.name,
                                                       time.time() - t0, raw={"label": DEMO_LABEL}))

    def test_connection(self) -> ConnectionResult:
        ok = self.dir.exists()
        return ConnectionResult(ok, f"{DEMO_LABEL}. Scenario '{self.scenario}' "
                                    f"{'is available' if ok else 'is missing'}.", "demo-replay")

    def supports(self, baseline_req_ids: set[str], cr_text: str) -> tuple[bool, str]:
        """Demo fixtures only describe Books Tracker v1.0 + CR-001."""
        expected = {f"FR-{i:02d}" for i in range(1, 19)} | {f"NFR-{i:02d}" for i in range(1, 7)}
        if not expected.issubset(baseline_req_ids):
            return False, "Demo Mode only covers the Books Tracker v1.0 baseline (FR-01..FR-18, NFR-01..NFR-06)."
        if "CR-001" not in cr_text:
            return False, "Demo Mode only covers change request CR-001."
        return True, "ok"
