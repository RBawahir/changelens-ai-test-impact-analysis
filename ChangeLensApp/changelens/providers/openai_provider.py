"""OpenAI Responses API provider (SDK imported lazily)."""
from __future__ import annotations

import time
from typing import Iterator

from .base import ConnectionResult, LLMProvider, LLMRequest, LLMResponse, ProviderError, StreamEvent, TokenUsage


class OpenAIProvider(LLMProvider):
    name = "openai"

    def __init__(self, api_key: str | None, model: str | None = None, temperature: float | None = None,
                 max_tokens: int = 16000, client=None):
        super().__init__(model or "gpt-6.2-sol", temperature, max_tokens)
        self._api_key = api_key
        self._client = client

    @property
    def client(self):
        if self._client is None:
            if not self._api_key:
                raise ProviderError("OpenAI API key is not set (Settings page or OPENAI_API_KEY).")
            try:
                import openai
            except ImportError as e:  # pragma: no cover
                raise ProviderError("The 'openai' package is not installed.") from e
            self._client = openai.OpenAI(api_key=self._api_key, max_retries=2, timeout=600)
        return self._client

    def _kwargs(self, req: LLMRequest) -> dict:
        kw = {
            "model": req.model or self.model,
            "instructions": req.system,
            "input": req.prompt,
            "max_output_tokens": req.max_tokens or self.max_tokens,
        }
        if req.temperature is not None:
            kw["temperature"] = req.temperature
        return kw

    @staticmethod
    def _usage(resp) -> TokenUsage:
        u = getattr(resp, "usage", None)
        if u is None:
            return TokenUsage()
        return TokenUsage(getattr(u, "input_tokens", 0) or 0, getattr(u, "output_tokens", 0) or 0)

    def generate(self, req: LLMRequest) -> LLMResponse:
        t0 = time.time()
        try:
            resp = self.client.responses.create(**self._kwargs(req))
        except ProviderError:
            raise
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"OpenAI API error: {type(e).__name__}: {str(e)[:500]}") from e
        return LLMResponse(resp.output_text or "", self._usage(resp), getattr(resp, "model", req.model or ""),
                           self.name, time.time() - t0)

    def stream(self, req: LLMRequest) -> Iterator[StreamEvent]:
        t0 = time.time()
        parts = []
        try:
            with self.client.responses.stream(**self._kwargs(req)) as stream:
                for event in stream:
                    if getattr(event, "type", "") == "response.output_text.delta":
                        parts.append(event.delta)
                        yield StreamEvent("delta", event.delta)
                final = stream.get_final_response()
        except ProviderError:
            raise
        except Exception as e:  # noqa: BLE001
            raise ProviderError(f"OpenAI stream error: {type(e).__name__}: {str(e)[:500]}") from e
        yield StreamEvent("done", response=LLMResponse(
            "".join(parts), self._usage(final), getattr(final, "model", req.model or ""), self.name, time.time() - t0))

    def test_connection(self) -> ConnectionResult:
        try:
            r = self.generate(LLMRequest(system="Reply with the single word OK.", prompt="ping", max_tokens=200))
            return ConnectionResult(True, f"Connected. Model replied: {r.text.strip()[:40]!r}", r.model)
        except ProviderError as e:
            return ConnectionResult(False, str(e))
