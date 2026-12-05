"""Agent base class: prompt loading, LLM call through the provider interface,
schema validation with retry, per-agent logs and token accounting."""
from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from typing import Any

from .. import config
from ..logging_setup import append_jsonl
from ..providers.base import LLMProvider, LLMRequest, validation_errors
from ..run_store import Run


def load_schema(name: str) -> dict:
    return json.loads((config.SCHEMAS_DIR / f"{name}.json").read_text(encoding="utf-8"))


def load_prompt(name: str) -> tuple[str, str]:
    text = (config.PROMPTS_DIR / f"{name}.md").read_text(encoding="utf-8")
    if "## USER" not in text:
        raise ValueError(f"prompt {name}.md must contain '## SYSTEM' and '## USER' sections")
    system, user = text.split("## USER", 1)
    system = system.replace("## SYSTEM", "", 1).strip()
    return system, user.strip()


def render(template: str, variables: dict[str, Any]) -> str:
    out = template
    for k, v in variables.items():
        val = v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, separators=(",", ":"))
        out = out.replace("{{" + k + "}}", val)
    return out


@dataclass
class AgentContext:
    run: Run
    provider: LLMProvider
    llm: dict[str, Any]
    extra: dict[str, Any] = field(default_factory=dict)

    @property
    def state(self) -> dict:
        return self.run.load_state()

    def emit(self, kind: str, **data) -> None:
        self.run.event(kind, **data)


class AgentError(RuntimeError):
    pass


class Agent:
    name = "agent"
    title = "Agent"
    kind = "LLM"          # "LLM", "Tools + LLM", "Code"
    schema: str | None = None

    def run(self, ctx: AgentContext) -> Any:  # pragma: no cover - abstract
        raise NotImplementedError

    # ---- helpers ----
    def log(self, ctx: AgentContext, event: str, **data) -> None:
        append_jsonl(ctx.run.agent_dir(self.name) / "log.jsonl", {"agent": self.name, "event": event, **data})

    def save_input(self, ctx: AgentContext, data: Any) -> None:
        ctx.run.write_json(ctx.run.agent_dir(self.name) / "input.json", data)

    def feedback(self, ctx: AgentContext) -> list[str]:
        return ctx.state.get("feedback", {}).get(self.name, [])

    def attempt(self, ctx: AgentContext) -> int:
        return int(ctx.state.get("agent_attempts", {}).get(self.name, 1))

    def call_llm(self, ctx: AgentContext, variables: dict[str, Any], schema_name: str | None = None,
                 prompt_name: str | None = None) -> Any:
        schema = load_schema(schema_name or f"{self.name}.output")
        system, user_t = load_prompt(prompt_name or self.name)
        prompt = render(user_t, variables)
        fb = self.feedback(ctx)
        if fb:
            prompt += ("\n\n## Reviewer feedback to address in this attempt\n- " + "\n- ".join(fb))
        prompt += ("\n\n## Output format\nReply with ONE JSON object only (no prose, no code fences) that "
                   "validates against this JSON Schema:\n" + json.dumps(schema, separators=(",", ":")))
        attempt_no = self.attempt(ctx)
        adir = ctx.run.agent_dir(self.name)
        (adir / f"prompt.attempt-{attempt_no}.txt").write_text(
            f"=== SYSTEM ===\n{system}\n\n=== USER ===\n{prompt}", encoding="utf-8")
        req = LLMRequest(system=system, prompt=prompt, task=self.name, model=ctx.llm.get("model"),
                         temperature=ctx.llm.get("temperature"), max_tokens=ctx.llm.get("max_tokens", 16000),
                         metadata={"agent_attempt": attempt_no, "run_id": ctx.run.id})
        buf: list[str] = []
        last_flush = [time.time()]

        def on_delta(text: str) -> None:
            buf.append(text)
            if time.time() - last_flush[0] > 0.25:
                ctx.emit("delta", agent=self.name, text="".join(buf))
                buf.clear()
                last_flush[0] = time.time()

        def on_attempt(n: int, errors: list[str]) -> None:
            if n > 1:
                ctx.emit("json_retry", agent=self.name, attempt=n, errors=errors[:5])
                self.log(ctx, "json_retry", attempt=n, errors=errors[:10])

        self.log(ctx, "llm_call", provider=ctx.provider.name, model=req.model, attempt=attempt_no,
                 prompt_chars=len(prompt))
        data, resp = ctx.provider.generate_json(req, schema, on_delta=on_delta, on_attempt=on_attempt)
        if buf:
            ctx.emit("delta", agent=self.name, text="".join(buf))
        (adir / f"response.attempt-{attempt_no}.txt").write_text(resp.text, encoding="utf-8")
        usage = resp.usage.as_dict()
        self.log(ctx, "llm_done", usage=usage, json_attempts=resp.attempts, duration_s=round(resp.duration_s, 2),
                 model=resp.model)

        def add_usage(st):
            for k in ("input_tokens", "output_tokens", "total_tokens"):
                st["usage"][k] = st["usage"].get(k, 0) + usage[k]
            rec = st["stages"].setdefault(self.name, {})
            u = rec.setdefault("usage", {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0})
            for k in u:
                u[k] += usage[k]
            rec["llm_calls"] = rec.get("llm_calls", 0) + 1
            rec["json_attempts"] = rec.get("json_attempts", 0) + resp.attempts
            rec["model"] = resp.model

        ctx.run.update(add_usage)
        ctx.emit("usage", agent=self.name, usage=usage, model=resp.model)
        return data

    def validate(self, data: Any, schema_name: str) -> None:
        errs = validation_errors(data, load_schema(schema_name))
        if errs:
            raise AgentError(f"{self.name}: output failed schema '{schema_name}': {errs[:5]}")
