#!/usr/bin/env bash
# One-command start: creates a virtual environment on first run, installs
# requirements, then serves ChangeLens on http://127.0.0.1:${CHANGELENS_PORT:-8765}
set -euo pipefail
cd "$(dirname "$0")"
PY=${PYTHON:-python3}
if [ ! -d .venv ]; then
  "$PY" -m venv .venv
  .venv/bin/python -m pip install --upgrade pip >/dev/null
  .venv/bin/python -m pip install -r requirements.txt
fi
exec .venv/bin/python -m changelens.cli serve --port "${CHANGELENS_PORT:-8765}"
