"""Model catalog for the Settings dropdowns.

Checked against vendor documentation on 2026-12-05:
- Anthropic: https://platform.claude.com/docs/en/about-claude/models/overview
- OpenAI:    https://developers.openai.com/api/docs/models
Model IDs change; the Settings page also accepts any custom model ID.
"""

CATALOG_CHECKED = "2026-12-05"

MODELS = {
    "anthropic": [
        {"id": "claude-opus-5-5", "label": "Claude Opus 5.5 (recommended default)"},
        {"id": "claude-sonnet-5-5", "label": "Claude Sonnet 5.5 (faster, cheaper)"},
        {"id": "claude-haiku-5-5", "label": "Claude Haiku 5.5 (fastest)"},
        {"id": "claude-fable-5-2", "label": "Claude Fable 5.2 (most capable)"},
    ],
    "openai": [
        {"id": "gpt-6.2-sol", "label": "GPT-6.2 Sol (recommended default)"},
        {"id": "gpt-6.2-astra", "label": "GPT-6.2 Astra (most capable)"},
        {"id": "gpt-6.1-terra", "label": "GPT-6.1 Terra (fast)"},
        {"id": "gpt-6-luna", "label": "GPT-6 Luna (cheapest)"},
    ],
    "claude-cli": [
        {"id": "", "label": "CLI default model"},
        {"id": "opus", "label": "opus (CLI alias)"},
        {"id": "sonnet", "label": "sonnet (CLI alias)"},
    ],
    "demo": [{"id": "demo-replay", "label": "Curated replay (no LLM)"}],
}

PROVIDERS = [
    {"id": "demo", "label": "Demo Mode (offline, no key)"},
    {"id": "anthropic", "label": "Anthropic API"},
    {"id": "openai", "label": "OpenAI API"},
    {"id": "claude-cli", "label": "Claude CLI (uses your Claude sign-in)"},
]
