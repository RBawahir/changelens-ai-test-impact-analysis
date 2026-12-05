@echo off
REM One-command start for Windows: creates .venv on first run, installs requirements, serves ChangeLens.
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\python -m pip install -r requirements.txt
)
if "%CHANGELENS_PORT%"=="" set CHANGELENS_PORT=8765
start "" http://127.0.0.1:%CHANGELENS_PORT%
.venv\Scripts\python -m changelens.cli serve --port %CHANGELENS_PORT%
