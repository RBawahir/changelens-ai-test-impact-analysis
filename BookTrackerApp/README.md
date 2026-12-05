# Books Tracker

A web app for tracking books, reading progress, ratings, shelves and a yearly reading goal.
FastAPI + SQLite backend (`app/backend`), React + Vite frontend (`app/frontend`).

| Folder | Version |
|---|---|
| `BookTrackerApp` | v1.0 (approved baseline) + CR-001 document |
| `BookTrackerApp_v1.1` | v1.1 = CR-001 implemented (half-star ratings, Paused, Did Not Finish, archive/restore, 25 per page, lending) |

Both folders work the same way. Use the steps below in whichever one you want to run.

## Needs

- Python 3.10 or newer (`py -3 --version` or `python --version`)
- Node.js 18 or newer (`node --version`)

## Run the app (Windows)

```
start.bat
```

- **First run:** creates `.venv`, installs the backend packages and runs `npm install` (a few minutes).
- **Every run:** opens two windows, the API on http://localhost:8000 and the web app on http://localhost:5173, then opens the browser.
- **To stop:** close the two server windows.

To start with clean sample data, open http://localhost:8000/docs and run `POST /api/dev/reset-seed`.
Sample logins:

| Login | Password | Library |
|---|---|---|
| `priya@example.com` | `readMore26` | 5 books |
| `sam@example.com` | `casualRead1` | 1 book |

v1.1 upgrades an existing v1.0 database automatically on start: Abandoned becomes Did Not Finish, ratings are kept and an archive column is added.

## Run the tests (Windows)

```
run_tests.bat              all tests (37 API + 16 UI)
run_tests.bat tests\api    API tests only
```

The first run also installs the test packages and the Playwright browser. The UI tests start their own servers
on ports 8899 and 4899; their logs go to `tests\ui\ui_backend.log` and `ui_frontend.log`.

Expected results:
- In this folder (v1.0): **53 passed**.
- In `BookTrackerApp_v1.1`, which still carries the v1.0 tests on purpose: **6 failed, 47 passed** (TC-012, TC-027, TC-030, TC-042, TC-045, TC-050), as predicted by the ChangeLens impact report.

## Manual start (any OS)

```
python -m venv .venv
.venv\Scripts\pip install -r app\backend\requirements.txt        (macOS/Linux: .venv/bin/pip)
cd app\backend  &&  ..\..\.venv\Scripts\python -m uvicorn app.main:app --port 8000
cd app\frontend &&  npm install  &&  npm run dev
```

## Documents

- `docs/` holds the PRD v1.0 and the Test Case Document v1.0.
- `api/` holds the OpenAPI spec and the API spec. In v1.1, `openapi.yaml` is regenerated with FR-19 to FR-23.
- `change_request/CR-001` is the change request.
