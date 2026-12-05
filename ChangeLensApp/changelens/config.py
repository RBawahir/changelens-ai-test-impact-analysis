"""Paths, .env loading and local settings/secrets storage.

Settings and API keys are stored only on this machine, in data/ (git-ignored).
Environment variables (ANTHROPIC_API_KEY, OPENAI_API_KEY) take precedence over
keys saved from the Settings page.
"""
from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

APP_ROOT = Path(__file__).resolve().parents[1]
PKG_ROOT = APP_ROOT / "changelens"
DATA_DIR = Path(os.environ.get("CHANGELENS_DATA_DIR", APP_ROOT / "data"))
RUNS_DIR = Path(os.environ.get("CHANGELENS_RUNS_DIR", APP_ROOT / "runs"))
DEMO_DIR = APP_ROOT / "demo" / "fixtures"
PROMPTS_DIR = PKG_ROOT / "prompts"
SCHEMAS_DIR = PKG_ROOT / "schemas"
TEMPLATES_DIR = PKG_ROOT / "web" / "templates"
STATIC_DIR = PKG_ROOT / "web" / "static"

SETTINGS_FILE = DATA_DIR / "settings.json"
SECRETS_FILE = DATA_DIR / "secrets.json"

KEY_ENV_VARS = {"anthropic": "ANTHROPIC_API_KEY", "openai": "OPENAI_API_KEY"}

DEFAULT_SETTINGS: dict[str, Any] = {
    "provider": "demo",
    "models": {
        "anthropic": "claude-opus-5-5",
        "openai": "gpt-6.2-sol",
        "claude-cli": "",
    },
    "custom_model": "",
    "temperature": None,
    "max_tokens": 16000,
    "claude_cli_path": "",
    "demo_delay": 0.02,
    "gates": {"gate_1": True, "gate_3": True},
    "max_fix_loops": 2,
}

_lock = threading.Lock()


def load_dotenv(path: Path | None = None) -> None:
    """Minimal .env loader (KEY=VALUE lines). Never overrides real env vars."""
    path = path or (APP_ROOT / ".env")
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def _merge(base: dict, extra: dict) -> dict:
    out = dict(base)
    for k, v in (extra or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def get_settings() -> dict[str, Any]:
    with _lock:
        return _merge(DEFAULT_SETTINGS, _read_json(SETTINGS_FILE, {}))


def save_settings(new: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        merged = _merge(_merge(DEFAULT_SETTINGS, _read_json(SETTINGS_FILE, {})), new)
        _write_json(SETTINGS_FILE, merged)
        return merged


def get_api_key(provider: str) -> str | None:
    env = KEY_ENV_VARS.get(provider)
    if env and os.environ.get(env):
        return os.environ[env]
    return _read_json(SECRETS_FILE, {}).get(provider) or None


def key_source(provider: str) -> str:
    env = KEY_ENV_VARS.get(provider)
    if env and os.environ.get(env):
        return f"environment ({env})"
    if _read_json(SECRETS_FILE, {}).get(provider):
        return "saved on this machine"
    return "not set"


def save_api_key(provider: str, key: str | None) -> None:
    with _lock:
        secrets = _read_json(SECRETS_FILE, {})
        if key:
            secrets[provider] = key
        else:
            secrets.pop(provider, None)
        _write_json(SECRETS_FILE, secrets)


def mask(key: str | None) -> str:
    if not key:
        return ""
    return key[:4] + "…" + key[-4:] if len(key) > 12 else "••••"


def all_secret_values() -> list[str]:
    vals = [os.environ.get(v, "") for v in KEY_ENV_VARS.values()]
    vals += list(_read_json(SECRETS_FILE, {}).values())
    return [v for v in vals if v and len(v) >= 8]
