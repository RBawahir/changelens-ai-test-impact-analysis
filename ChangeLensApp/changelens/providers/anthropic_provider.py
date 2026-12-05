"""Anthropic Messages API provider. The SDK is imported lazily so Demo Mode
never needs it installed or configured."""
from __future__ import annotations

import logging
import time
from typing import Iterator

from .base import ConnectionResult, LLMProvider, LLMRequest, LLMResponse, ProviderError, StreamEvent, TokenUsage

log = logging.getLogger("changelens.provider.anthropic")


class AnthropicProvider(LLMProvider):
    name = "anthropic"

    def __init__(self, api_key: str | None, model: str | None = None, temperature: float | None = None,
                 max_tokens: int = 16000, client=None):
        super().__init__(model or "claude-opus-5-5", temperature, max_tokens)
        self._api_key = api_key
        self._client = client
        self._temperature_rejected = False

    @property
    def client(self):
        if self._client is None:
            if not self._api_key:
                raise ProviderError("Anthropic API key is not set (Settings page or ANTHROPIC_API_KEY).")
            try:
                import anthropic
            except ImportError as e:  # pragma: no cover
                raise ProviderError("The 'anthropic' package is not installed.") from e
            self._client = anthropic.Anthropic(api_key=self._api_key, max_retries=2, timeout=600)
        return self._client

    def _kwargs(self, req: LLMRequest) -> dict:
        kw = {
            "model": req.model or self.model,
            "max_tokens": req.max_tokens or self.max_tokens,
            "system": req.system,
            "messages": [{"role": "user", "content": req.prompt}],
        }
        # Current Claude models use adaptive thinking and the SDK no longer has a
        # temperature argument; send it only if the user set one, and drop it
        # for the rest of the run if the API rejects it.
        if req.temperature is not None and not self._temperature_rejected:
            kw["extra_body"] = {"temperature": req.temperature}
        return kw

    def _call(self, fn, req: LLMRequest):
        try:
            return fn(**self._kwargs(req))
        except Exception as e:  # noqa: BLE001
            msg = str(e)
            if "temperature" in msg.lower() and not self._temperature_rejected and req.temperature is not None:
                log.warning("Model rejected temperature; retrying without it")
                self._temperature_rejected = True
                return fn(**self._kwargs(req))
            raise ProviderError(f"Anthropic API error: {type(e).__name__}: {msg[:500]}") from e

    def generate(self, req: LLMRequest) -> LLMResponse:
        t0 = time.time()
        msg = self._call(self.client.messages.create, req)
        text = "".join(getattr(b, "text", "") for b in msg.content if getattr(b, "type", "") == "text")
        usage = TokenUsage(getattr(msg.usage, "input_tokens", 0) or 0, getattr(msg.usage, "output_tokens", 0) or 0)
        return LLMResponse(text, usage, msg.model, self.name, time.time() - t0)

    def stream(self, req: LLMRequest) -> Iterator[StreamEvent]:
        t0 = time.time()
        mgr = self._call(self.client.messages.stream, req)
        parts = []
        try:
            with mgr as s:
                for text in s.text_stream:
                    parts.append(text)
                    yield StreamEvent("delta", text)
                final = s.get_final_message()
        except ProviderError:
            raise
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"Anthropic stream error: {type(e).__name__}: {str(e)[:500]}") from e
        usage = TokenUsage(final.usage.input_tokens or 0, final.usage.output_tokens or 0)
        yield StreamEvent("done", response=LLMResponse("".join(parts), usage, final.model, self.name, time.time() - t0))

    def test_connection(self) -> ConnectionResult:
        try:
            r = self.generate(LLMRequest(system="Reply with the single word OK.", prompt="ping", max_tokens=200))
            return ConnectionResult(True, f"Connected. Model replied: {r.text.strip()[:40]!r}", r.model)
        except ProviderError as e:
            return ConnectionResult(False, str(e))
