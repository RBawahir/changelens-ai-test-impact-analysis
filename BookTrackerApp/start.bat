@echo off
REM Books Tracker: one-command start on Windows.
REM First run: creates .venv, installs backend packages and runs npm install.
REM Then opens two windows (API on :8000, web app on :5173) and the browser.
cd /d "%~dp0"
if not exist .venv (
  echo Creating Python virtual environment...
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\python -m pip install --upgrade pip
  .venv\Scripts\python -m pip install -r app\backend\requirements.txt
)
if not exist app\frontend\node_modules (
  echo Installing frontend packages...
  pushd app\frontend
  call npm install
  popd
)
start "Books Tracker API (port 8000)" /D "%~dp0app\backend" cmd /k "..\..\.venv\Scripts\python -m uvicorn app.main:app --port 8000"
start "Books Tracker web (port 5173)" /D "%~dp0app\frontend" cmd /k "npm run dev"
timeout /t 5 /nobreak >nul
start "" http://localhost:5173
echo Books Tracker is starting. Close the two server windows to stop it.
