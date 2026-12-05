"""The single LLMProvider interface. Agents only ever see this; no agent imports
a vendor SDK."""
from __future__ import annotations

import json
import re
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator

import jsonschema


class ProviderError(RuntimeError):
    """Raised for configuration, connection or vendor errors."""


class JsonValidationError(ProviderError):
    """Raised when the model's output never became schema-valid JSON."""


@dataclass
class TokenUsage:
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(self.input_tokens + other.input_tokens, self.output_tokens + other.output_tokens)

    @property
    def total(self) -> int:
        return self.input_tokens + self.output_tokens

    def as_dict(self) -> dict:
        return {"input_tokens": self.input_tokens, "output_tokens": self.output_tokens, "total_tokens": self.total}


@dataclass
class LLMRequest:
    system: str
    prompt: str
    task: str = "generic"              # agent/task name, used by Demo Mode and logs
    model: str | None = None
    temperature: float | None = None
    max_tokens: int = 16000
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class LLMResponse:
    text: str
    usage: TokenUsage
    model: str
    provider: str
    duration_s: float = 0.0
    attempts: int = 1
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class StreamEvent:
    kind: str                     # "delta" | "done"
    text: str = ""
    response: LLMResponse | None = None


@dataclass
class ConnectionResult:
    ok: bool
    message: str
    model: str | None = None


DeltaCallback = Callable[[str], None]


def extract_json(text: str) -> Any:
    """Pull one JSON object out of a model reply (tolerates code fences / prose)."""
    t = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", t, re.S)
    if fence:
        t = fence.group(1).strip()
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        pass
    start = t.find("{")
    end = t.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("no JSON object found in model output")
    return json.loads(t[start : end + 1])


def validation_errors(data: Any, schema: dict, limit: int = 15) -> list[str]:
    v = jsonschema.Draft202012Validator(schema)
    errs = []
    for e in sorted(v.iter_errors(data), key=lambda e: list(e.absolute_path)):
        path = "/".join(str(p) for p in e.absolute_path) or "(root)"
        errs.append(f"{path}: {e.message[:300]}")
        if len(errs) >= limit:
            break
    return errs


class LLMProvider(ABC):
    name: str = "base"
    is_demo: bool = False

    def __init__(self, model: str | None = None, temperature: float | None = None, max_tokens: int = 16000):
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    # ---- vendor-specific -------------------------------------------------
    @abstractmethod
    def generate(self, req: LLMRequest) -> LLMResponse: ...

    def stream(self, req: LLMRequest) -> Iterator[StreamEvent]:
        """Default: no native streaming; generate, then emit the whole text."""
        resp = self.generate(req)
        yield StreamEvent("delta", resp.text)
        yield StreamEvent("done", response=resp)

    @abstractmethod
    def test_connection(self) -> ConnectionResult: ...

    # ---- shared ------------------------------------------------------------
    def _fill(self, req: LLMRequest) -> LLMRequest:
        if req.model is None:
            req.model = self.model
        if req.temperature is None:
            req.temperature = self.temperature
        if not req.max_tokens:
            req.max_tokens = self.max_tokens
        return req

    def run(self, req: LLMRequest, on_delta: DeltaCallback | None = None) -> LLMResponse:
        """Generate, streaming deltas to the callback when one is given."""
        req = self._fill(req)
        if on_delta is None:
            return self.generate(req)
        final: LLMResponse | None = None
        parts: list[str] = []
        for ev in self.stream(req):
            if ev.kind == "delta" and ev.text:
                parts.append(ev.text)
                on_delta(ev.text)
            elif ev.kind == "done":
                final = ev.response
        if final is None:
            raise ProviderError(f"{self.name}: stream ended without a final response")
        if not final.text:
            final.text = "".join(parts)
        return final

    def generate_json(
        self,
        req: LLMRequest,
        schema: dict,
        max_retries: int = 2,
        on_delta: DeltaCallback | None = None,
        on_attempt: Callable[[int, list[str]], None] | None = None,
    ) -> tuple[Any, LLMResponse]:
        """Ask for JSON, validate against the schema, retry with the errors."""
        base_prompt = req.prompt
        total = TokenUsage()
        started = time.time()
        errors: list[str] = []
        last_text = ""
        for attempt in range(1, max_retries + 2):
            prompt = base_prompt
            if errors:
                prompt += (
                    "\n\n## Your previous reply was rejected\n"
                    "It was not valid JSON for the required schema. Fix these problems and reply "
                    "again with the complete JSON object only:\n- " + "\n- ".join(errors)
                )
            attempt_req = LLMRequest(
                system=req.system, prompt=prompt, task=req.task, model=req.model,
                temperature=req.temperature, max_tokens=req.max_tokens,
                metadata={**req.metadata, "json_attempt": attempt},
            )
            if on_attempt:
                on_attempt(attempt, errors)
            resp = self.run(attempt_req, on_delta)
            total = total.add(resp.usage)
            last_text = resp.text
            try:
                data = extract_json(resp.text)
            except (ValueError, json.JSONDecodeError) as e:
                errors = [f"output was not parseable JSON: {e}"]
                continue
            errors = validation_errors(data, schema)
            if not errors:
                resp.usage = total
                resp.attempts = attempt
                resp.duration_s = time.time() - started
                return data, resp
        raise JsonValidationError(
            f"{self.name}: output for task '{req.task}' failed schema validation after "
            f"{max_retries + 1} attempts: {errors[:5]} | last output starts: {last_text[:200]!r}"
        )
