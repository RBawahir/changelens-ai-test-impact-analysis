"""Provider that uses the locally installed Claude CLI (`claude -p`).

It runs on the user's existing Claude sign-in, so no separate API key is
needed. The prompt goes in on stdin and the system prompt through a temporary
file, which avoids Windows command-line length limits. Built-in tools are
switched off (`--tools ""`) so the CLI behaves as a plain model call.
Token usage is reported when the CLI's JSON output includes it; otherwise it
is reported as 0 and flagged as unknown, never estimated.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
import time

from .base import ConnectionResult, LLMProvider, LLMRequest, LLMResponse, ProviderError, TokenUsage


class ClaudeCliProvider(LLMProvider):
    name = "claude-cli"

    def __init__(self, cli_path: str | None = None, model: str | None = None, temperature: float | None = None,
                 max_tokens: int = 16000, timeout_s: int = 900, runner=None):
        super().__init__(model or None, temperature, max_tokens)
        self.cli_path = cli_path or ""
        self.timeout_s = timeout_s
        self._runner = runner or subprocess.run

    def _exe(self) -> str:
        if self.cli_path:
            if os.path.exists(self.cli_path):
                return self.cli_path
            raise ProviderError(f"Claude CLI not found at {self.cli_path!r}.")
        found = shutil.which("claude")
        if not found:
            raise ProviderError("Claude CLI ('claude') is not on PATH. Install Claude Code or set its path in Settings.")
        return found

    def generate(self, req: LLMRequest) -> LLMResponse:
        exe = self._exe()
        t0 = time.time()
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write(req.system or "")
            sys_path = f.name
        cmd = [exe, "-p", "--output-format", "json", "--tools", "", "--system-prompt-file", sys_path]
        model = req.model or self.model
        if model:
            cmd += ["--model", model]
        try:
            proc = self._runner(cmd, input=req.prompt, capture_output=True, text=True, encoding="utf-8",
                                timeout=self.timeout_s)
        except subprocess.TimeoutExpired as e:
            raise ProviderError(f"Claude CLI timed out after {self.timeout_s}s") from e
        except OSError as e:
            raise ProviderError(f"Could not start the Claude CLI: {e}") from e
        finally:
            try:
                os.unlink(sys_path)
            except OSError:
                pass
        out = (proc.stdout or "").strip()
        if proc.returncode != 0 and not out:
            err = (proc.stderr or "").strip()[:500]
            hint = " (is the CLI signed in? run `claude` once interactively)" if "auth" in err.lower() or "login" in err.lower() else ""
            raise ProviderError(f"Claude CLI exited with code {proc.returncode}: {err}{hint}")
        try:
            data = json.loads(out)
        except json.JSONDecodeError:
            # Older CLIs may print plain text; accept it with unknown usage.
            return LLMResponse(out, TokenUsage(), model or "claude-cli default", self.name, time.time() - t0,
                               raw={"usage_reported": False})
        if data.get("is_error"):
            raise ProviderError(f"Claude CLI reported an error: {str(data.get('result'))[:500]}")
        u = data.get("usage") or {}
        usage = TokenUsage(
            int(u.get("input_tokens", 0) or 0) + int(u.get("cache_read_input_tokens", 0) or 0)
            + int(u.get("cache_creation_input_tokens", 0) or 0),
            int(u.get("output_tokens", 0) or 0),
        )
        used_model = model or next(iter((data.get("modelUsage") or {}).keys()), "claude-cli default")
        return LLMResponse(str(data.get("result", "")), usage, used_model, self.name, time.time() - t0,
                           raw={"usage_reported": bool(u), "cost_usd": data.get("total_cost_usd")})

    def test_connection(self) -> ConnectionResult:
        try:
            exe = self._exe()
            v = self._runner([exe, "--version"], capture_output=True, text=True, timeout=30)
            r = self.generate(LLMRequest(system="Reply with the single word OK.", prompt="ping", max_tokens=50))
            return ConnectionResult(True, f"Claude CLI {(v.stdout or '').strip()} replied: {r.text.strip()[:40]!r}", r.model)
        except (ProviderError, OSError, subprocess.SubprocessError) as e:
            return ConnectionResult(False, str(e))
