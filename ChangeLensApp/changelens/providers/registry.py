"""Build an LLMProvider from settings plus per-run overrides."""
from __future__ import annotations

from typing import Any

from .. import config
from .base import LLMProvider, ProviderError


def resolve_settings(overrides: dict[str, Any] | None = None) -> dict[str, Any]:
    s = config.get_settings()
    o = {k: v for k, v in (overrides or {}).items() if v not in (None, "")}
    provider = o.get("provider", s["provider"])
    model = o.get("model") or s.get("custom_model") or s["models"].get(provider) or None
    if o.get("custom_model"):
        model = o["custom_model"]
    temperature = o.get("temperature", s.get("temperature"))
    temperature = None if temperature in (None, "") else float(temperature)
    return {
        "provider": provider,
        "model": model,
        "temperature": temperature,
        "max_tokens": int(o.get("max_tokens", s.get("max_tokens") or 16000)),
        "claude_cli_path": s.get("claude_cli_path", ""),
        "demo_delay": float(o.get("demo_delay", s.get("demo_delay", 0.02))),
    }


def build_provider(resolved: dict[str, Any]) -> LLMProvider:
    p = resolved["provider"]
    if p == "demo":
        from .demo_provider import DemoProvider
        return DemoProvider(delay=resolved.get("demo_delay", 0.02))
    if p == "anthropic":
        from .anthropic_provider import AnthropicProvider
        return AnthropicProvider(config.get_api_key("anthropic"), resolved["model"], resolved["temperature"],
                                 resolved["max_tokens"])
    if p == "openai":
        from .openai_provider import OpenAIProvider
        return OpenAIProvider(config.get_api_key("openai"), resolved["model"], resolved["temperature"],
                              resolved["max_tokens"])
    if p == "claude-cli":
        from .claude_cli_provider import ClaudeCliProvider
        return ClaudeCliProvider(resolved.get("claude_cli_path"), resolved["model"], resolved["temperature"],
                                 resolved["max_tokens"])
    raise ProviderError(f"Unknown provider '{p}'")
