@echo off
REM Books Tracker: run the automated tests on Windows (API + UI).
REM Usage: run_tests.bat            (all tests)
REM        run_tests.bat tests\api  (only the API tests)
cd /d "%~dp0"
if not exist .venv (
  py -3 -m venv .venv || python -m venv .venv
)
.venv\Scripts\python -m pip install -q -r app\backend\requirements.txt -r tests\requirements-test.txt
.venv\Scripts\python -m playwright install chromium
if not exist app\frontend\node_modules (
  pushd app\frontend
  call npm install
  popd
)
set TARGETS=%*
if "%TARGETS%"=="" set TARGETS=tests\api tests\ui
.venv\Scripts\python -m pytest %TARGETS% -v
