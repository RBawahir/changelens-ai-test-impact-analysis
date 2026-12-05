# Build Prompt: ChangeLens + Books Tracker (v2, with lessons learned)

Paste everything below the line into an AI coding assistant (for example Claude Code). It rebuilds the whole
project: the Books Tracker baseline, CR-001, the ChangeLens agentic app, the recorded run, v1.1 and the
prediction check. It keeps the original assignment's structure and adds every decision and fix that the first
build needed, so the next build works first time on a Windows PC without Git.

---

## ROLE

You are a Principal QA Architect and Agentic AI Engineer. You know:
- requirements engineering (PRDs, traceability);
- OpenAPI 3.1;
- ISTQB test design (change-based testing, regression selection, boundary values, state transitions);
- pytest and Playwright;
- multi-agent LLM applications on a vendor-neutral provider layer.

Work like a senior engineer: document decisions, keep every artifact traceable by ID, verify before calling
anything done, and report only results you actually observed.

## GOAL

Build **ChangeLens**, an agentic app that answers, for a change request (CR) against an approved baseline:
- which requirements change, are indirectly impacted or are new;
- which API endpoints and schemas change, and which changes are breaking;
- for every existing test case, whether to Keep, Modify, Re-baseline or Retire it;
- which new test cases are needed, and with which design technique;
- which test code must change, and what regression scope to run.

ChangeLens produces a **Test Impact Analysis Report** that a QA manager approves. Only after approval does it
produce an updated **Test Case Document v1.1** with a change log.

It also **proves its own accuracy**: it runs the unchanged v1.0 tests against the changed app and reports
precision and recall of its "which tests will break" predictions.

## ENVIRONMENT (assume this unless told otherwise)

- **User PC: Windows 11, Python 3.14, Node 18+. Git for Windows is NOT installed.** Everything the user runs
  must work without Git. You may use Git in your own sandbox for versioning.
- Working folder: `D:\Rashida_Change Mgmt CR\`, holding three sibling folders:
  - `BookTrackerApp\` is v1.0 plus CR-001;
  - `BookTrackerApp_v1.1\` is a plain copy of v1.1 (no `.git`);
  - `ChangeLensApp\` is the agentic app.

  Use these exact names. ChangeLens auto-detects the sample inputs from them.
- Every app needs a one-command Windows start: a `start.bat` that creates `.venv` on first run, installs
  requirements and starts the servers.
- The user may have no API key. Demo Mode must make the whole tool usable offline.

## DELIVER IN THIS ORDER (stop at each [CHECKPOINT])

Before starting, list your assumptions and at most 5 clarifying questions. Ask them with multiple-choice
options. If unanswered, use the defaults stated here.

### Part A: Books Tracker v1.0 baseline
If an existing baseline is provided, reuse it, re-run its tests and report the result. Otherwise build:

- **A1. PRD v1.0** (.docx + .md):
  - personas, scope, user stories US-xx;
  - **18 FRs** with Given/When/Then acceptance criteria;
  - **6 NFRs** with measurable targets (e.g. search p95 < 300 ms at 500 books);
  - data model, screens.
- **A2. API**: `openapi.yaml` (OpenAPI 3.1, every operation has `x-fr-ids`) + `API_Spec_v1.0.md`, generated
  from the running app by a script, so spec and code cannot drift.
- **A3. App**: Python + FastAPI + SQLAlchemy + SQLite; React + Vite frontend.
  - **Features:** JWT auth; book CRUD with ISBN-10/13 checksum; statuses want_to_read / reading / finished /
    abandoned with a defined transition graph; progress; integer 1-5 rating and review; shelves; tags;
    search, filter, sort, pagination (default page size 20, max 100); yearly goal; stats.
  - **Plumbing:** `/health`; `POST /api/dev/reset-seed` (development only) with a fixed seed: priya has
    5 books, one per status including abandoned, 2 finished this year, ratings 5, 5, 2; sam has 1 book.
  - **Errors:** every error body is `{code, message, details}`.
  - **Test hooks:** `data-testid` on every interactive element.
  - **UX rules that matter:**
    - Every save shows a visible "Saved" confirmation and clears old errors. Silent saves look broken.
    - Lists render a "Loading…" state until the first response. Never render a counter from empty initial
      state, such as "Page  of 1 (0 books)".
- **A4. Test Case Document v1.0** (.docx + .xlsx): **53 TCs**, each with TC ID, requirement IDs, type,
  priority, preconditions, steps, test data, expected result and automated test reference; plus a
  requirement → TC traceability matrix. Generate both files from one Python source of truth.
- **A5. Tests**: pytest API tests (FastAPI TestClient, in-process) and pytest-playwright UI tests. Every test's
  docstring carries its TC ID and FR ID. Run them and show **53/53 passing**.
  - **UI test fixture rules (these failed on Windows the first time):**
    - Start the backend with `sys.executable -m uvicorn`, never `python3`.
    - Start Vite with `node node_modules/vite/bin/vite.js build|preview`, never `npx` (it is `npx.cmd` on
      Windows and cannot be launched from Python without a shell). `terminate()` must stop the real server
      process, not a wrapper.
    - Send server output to log files, never to an unread `PIPE` (a full pipe stalls the server).
    - Use dedicated ports (8899 / 4899) with `--strictPort`. After starting, check `proc.poll()`: if a
      server exited (port in use), fail with a clear message instead of testing a stale server.
    - Stop the servers in a `finally` block.
    - Never assert on text before the data has loaded; wait for the element that only exists after loading.
  - Add `tests/requirements-test.txt` (pytest, pytest-playwright, httpx).
  - Add `run_tests.bat`, which installs app and test packages plus Playwright Chromium into `.venv`, then runs
    pytest. Add a README.
- Version with Git in your sandbox: tag `v1.0`. **[CHECKPOINT]**

### Part B: CR-001
- **B1. CR-001** (.docx + .md), written like a product owner: business reason, requested changes, acceptance
  criteria, priority (Must/Should), out of scope, approval table. Changes:
  1. half-star ratings 0.5-5.0, existing ratings keep their value;
  2. new status Paused, and rename Abandoned to "Did Not Finish" everywhere readers see it, with existing
     Abandoned books shown as Did Not Finish;
  3. delete archives the book, archived books leave lists and search, and the user can view the Archive
     and restore a book unchanged;
  4. default page size 25;
  5. lending: borrower name, lend date, due date, mark returned, overdue list, a "Lent Out" shelf;
  6. search p95 from 0.3 s to 0.2 s at 500 books.
- **No FR IDs, endpoints or TC IDs** in the CR. **No side effects** (stats, goal or shelf counts). Scan the
  file to prove both. **[CHECKPOINT]**

### Part C: ChangeLens
- **C1. Design note** (`docs/ChangeLens_Design.docx` + `.md`), covering:
  - the agents and the orchestration flow (including the parallel stages);
  - the JSON data contracts;
  - the provider layer and Demo Mode;
  - the three gates;
  - the prediction check (both modes);
  - the folder structure, trade-offs and known limitations.

  **[CHECKPOINT]**
- **C2. App** in `ChangeLensApp\` (specification below), with a README, `start.bat` / `start.sh`, and a unit +
  end-to-end test suite (at least 20 tests).
- **C3. Recorded run** on Books Tracker v1.0 + CR-001 in Demo Mode, with Gates 1 and 3 off:
  - It stops at mandatory Gate 2. Send the report to the user and **ask them to approve explicitly, with the
    approver's name.** Never record an approval yourself from an ambiguous message.
  - After approval it produces Test Case Document v1.1, the change log and the run log.
  - Copy the whole run folder into `deliverables/C3_run_CR-001/`.
- **C4. Validation**:
  - **Commit the Demo Mode predictions to Git BEFORE writing any v1.1 code**, so the result cannot be tuned.
  - Then implement CR-001 as v1.1 (branch `cr-001`, tag `v1.1`, `tests/` byte-identical to v1.0), following
    the approved report's stated assumptions. Export it as the plain folder `BookTrackerApp_v1.1\`.
  - Run the unchanged v1.0 suite against v1.1 through ChangeLens's prediction check, plus a control run
    against v1.0 (it must be 53/53).
  - For every failure, check it failed **for the predicted reason**. Report precision and recall honestly.
  - Write `deliverables/C4_validation/C4_Prediction_Validation_CR-001.docx/.md`.
- **C5. Final summary**: `deliverables/C5_Final_Summary.docx/.md`.

## CHANGELENS SPECIFICATION

### Stack and layout
- Python, FastAPI, Jinja2 server-rendered pages with plain JavaScript (no React build), Pydantic v2,
  jsonschema, python-docx, openpyxl, PyYAML, pypdf.
- Server-Sent Events drive the live pipeline view.
- Run state lives on disk (`runs/<run_id>/state.json`, `events.jsonl`, `agents/<agent>/`, `outputs/`).
  There is no database.
- One local process; it binds to 127.0.0.1.
- Folders:

  ```
  changelens/ config.py main.py cli.py orchestrator.py run_store.py logging_setup.py
    providers/ base.py anthropic_provider.py openai_provider.py claude_cli_provider.py demo_provider.py catalog.py registry.py
    agents/ base.py baseline_ingestion.py analysis_agents.py report_writer.py tcd_updater.py validator.py
    parsers/ documents.py prd.py openapi_spec.py test_cases.py test_code.py
    renderers/ common.py report.py tcd.py
    checks/ prediction_check.py
    prompts/<agent>.md   schemas/<agent>.output.json   web/templates/ web/static/
  demo/fixtures/books_tracker_cr001/   tools/gen_schemas.py tools/build_demo_fixtures.py
  docs/  deliverables/  tests/  data/ (git-ignored)  runs/ (git-ignored)
  ```

### Provider layer
- **One interface.** `LLMProvider` has `generate`, `stream`, `generate_json(schema)` and `test_connection`.
  `generate_json` extracts the JSON, validates it against the schema, and retries up to 2 times with the
  validation errors fed back. Token usage is summed across retries.
- **Agents never import a vendor SDK.** Add a test that asserts this.
- **The four providers:**
  - **Anthropic:** Messages API. Look up current model IDs in the vendor docs; on 2026-12-05 they were
    `claude-opus-5-5` (default), `claude-sonnet-5-5`, `claude-haiku-5-5` and `claude-fable-5-2`. The current
    SDK has no `temperature` argument: send it via `extra_body` only if the user set one, and drop it if the
    API rejects it.
  - **OpenAI:** Responses API. Defaults to `gpt-6.2-sol`; the other options are `gpt-6.2-astra`,
    `gpt-6.1-terra` and `gpt-6-luna`.
  - **Claude CLI:** runs `claude -p --output-format json --tools "" --system-prompt-file <tmp>`, with the
    prompt on stdin. It uses the user's Claude sign-in, so no key is needed. It reads `usage` from the JSON
    output and reports 0 when the CLI gives none, never estimating.
  - **Demo:** described below.
- **Settings page:**
  - provider and model dropdowns plus a custom model ID;
  - temperature and max tokens;
  - masked key fields and a "Test connection" button;
  - Claude CLI path;
  - default gates.
- **Keys:** stored only in `data/secrets.json`; environment variables take precedence. A logging filter
  redacts anything key-like.

### Demo Mode
- Replays curated outputs from `demo/fixtures/books_tracker_cr001/<task>[.attempt-N].json`.
- Never opens a network connection.
- Simulates streaming by releasing chunks with a delay.
- Reports 0 tokens.
- Is labelled **"DEMO MODE — no LLM calls"** on every page, report and log.
- Refuses inputs other than Books Tracker + CR-001 with a clear message.
- **Fixtures are generated by a script,** `tools/build_demo_fixtures.py`, which validates every fixture against its
  schema **and checks that every number quoted in the executive summary matches the data**. In the first
  build the hand-written summary had three wrong counts.
- **Make the Test Case Impact fixture's attempt-1 omit the only new test for FR-17** (archived books excluded
  from goal progress), so the demo shows the validator catching it and the fix loop correcting it on
  attempt-2.

### Agents (each with a prompt file, an output schema, a log, and input/prompt/response/output files)

| # | Agent | What it does |
|---|---|---|
| 1 | Baseline Ingestion (tools + LLM) | Parsers extract FR/NFR/US from the PRD (.md/.docx), endpoints, params, defaults and `x-fr-ids` from OpenAPI, TCs from the TCD (merge .xlsx + .docx; the .docx may be a summary table with header "Req ID(s)"), and test functions via `ast` (TC IDs, URLs, test IDs, asserted literals). It builds links and reports traceability gaps. The LLM step infers a **dependency model**: what data and states each requirement reads and writes, and which test assertions depend on seed data, defaults, enum values or labels. This model is how hidden impacts are found. |
| 2 | CR Analyzer | Atomic CHG items typed Modify/Add/Remove/Rename/NFR change, each with the source excerpt and acceptance criteria. Ambiguities AMB-xx, each with a default assumption. |
| 3 | Requirement Impact | Exactly one row for **every** baseline requirement: Modified / Deprecated / Indirectly impacted / Regression-only / Not impacted, with rationale, confidence, an inferred flag and v1.1 text. Proposes new FRs continuing the numbering. |
| 4 | API Impact | Changes with before and after values, kind, and breaking flag plus reason. New endpoints listed separately as proposed. |
| 5 | Test Case Impact | For **every** TC: Keep / Modify / Re-baseline / Retire, **plus a separate prediction**, `predicted_v10_on_v11` = pass / fail / uncertain, based on what the automated test actually asserts. New TCs NTC-xx, each with an ISTQB technique. |
| 6 | Test Code Impact | Maps actions to file/function: Assertion change / Test data change / New fixture / New test / Removal / No change, with effort. Reports only; does not edit code. |
| 7 | Risk & Regression | Risk per CHG, must-run and should-run tiers, effort. |
| 8 | Report Writer | The LLM writes the executive summary, the hidden impacts (HID-xx) and the recommendation. **Code assembles every table** and the CR→CHG→Req→API→TC→code traceability chain. Output as .json (source of truth), .docx and .xlsx. |
| 9 | TCD Updater | Runs only after Gate 2. The LLM drafts the wording; code applies it: v1.0 IDs stay stable, new TCs continue the numbering, retired TCs stay visible as "Retired (CR-001)" with a reason, changed fields are highlighted, plus a change log and traceability matrix. |
| 10 | Reviewer/Validator (code) | Checks V1-V7 on the analysis and T1-T5 on v1.1 (see the design note). Every issue names the responsible agent. The orchestrator re-runs that agent with the issues as feedback, then everything downstream of it. Maximum 2 loops. |

### Orchestrator and gates
- **Plan:**
  1. Baseline Ingestion ∥ CR Analyzer
  2. Gate 1
  3. Requirement Impact ∥ API Impact
  4. Test Case Impact
  5. Test Code Impact
  6. Risk & Regression
  7. Validator (fix loop)
  8. Report Writer
  9. **Gate 2 (mandatory)**
  10. TCD Updater
  11. Validator v1.1
  12. Gate 3
- **Resumable.** Each stage's status is persisted and done stages are skipped, so a gate decision or a server
  restart just restarts the pipeline. **Resume must use what was already ingested and must not re-read
  input files**: they may have moved since. The first build broke on exactly this.
- **Gate options:** Approve / Edit and approve (JSON editor, re-validated against schema and traceability
  rules) / Regenerate with feedback / Reject. Approve requires an approver name.
- **Gate 2 is enforced in code.** Store the approver, the time and the SHA-256 of the report file. The TCD
  Updater refuses to run if there is no approval or the hash no longer matches.
- **Run log:** `run_log.json` + `.md`, with each agent's runs, provider calls, tokens, duration and file
  paths. Label the column "provider calls", not "LLM calls": Demo Mode makes none.

### Prediction check (two modes; the user has no Git)
- **Folder mode (default when Git is not on PATH):** inputs are the changed app folder and the baseline tests
  folder.
  1. Copy the changed app to a temp folder, ignoring `.git`, `node_modules`, `.venv`, `dist`, `*.db`, logs.
  2. Replace its `tests/` with the baseline tests.
  3. Link `node_modules` from either folder (symlink, falling back to a Windows junction with `mklink /J`).
  4. Record fingerprints of both test trees.
- **Git mode:** a worktree at the changed ref, with the baseline ref's `tests/` checked out into it.
- **Pre-flight with plain-English messages:**
  - Git on PATH (git mode only);
  - folders, refs and the tests folder exist;
  - **choose the Python automatically**: an explicit path wins; otherwise the app's own `.venv` if it has
    pytest; otherwise ChangeLens's own Python;
  - run `pytest --collect-only` first and translate `No module named 'X'` into "this Python is missing
    package X; run run_tests.bat once in the app folder".
- **Run** pytest with `--junitxml` in **its own process group, and kill the whole group afterwards** (test
  suites leak servers). Use a timeout.
- **Score:** map test functions to TC IDs via the Baseline Model and compute TP/FP/FN/TN, precision, recall
  and F1. "Uncertain" counts as a predicted fail, and strict fail-only metrics are reported too. Write
  `Prediction_Check_<CR>.json/.xlsx` and the raw pytest output.

### UI pages
- **New run:** uploads or paths for each input; a "Use Books Tracker v1.0 + CR-001" button when the sibling
  folder exists; per-run provider override; gate switches.
- **Settings.**
- **Run page:**
  - a status pill and stat tiles;
  - a pipeline table with parallel groups, status, tokens, time and an "I/O & logs" link;
  - a live log, plus a streaming output pane;
  - a gate panel **at the top** with table views and a JSON editor;
  - downloads;
  - the prediction check panel, with a mode selector and a "Python for the tests" field.
- **Agent I/O page.**
- **Compare page:** v1.0 vs v1.1 with an inline word diff.
- **Run history.**

### Output file rules
- Never use `Path.with_suffix()` on names containing versions: it turns `..._v1.1` into `..._v1.docx`.
- python-docx tables: set fixed layout plus `tblGrid` widths, or Word and LibreOffice ignore column widths.
- Render every .docx to PDF and look at the pages before delivering.

## BOOKS TRACKER v1.1 IMPLEMENTATION NOTES (C4)

Follow the approved report's assumptions:
- **Paused:** reading ↔ paused and paused → did_not_finish are allowed; no progress while paused.
- **Rename:** `abandoned` becomes `did_not_finish` in the API and the data.
- **Archive:** archived books return 404 on detail and cannot be lent; a lent book cannot be archived (409);
  archived books are excluded from stats, goal and shelf counts.
- **Loans:** one open loan per book; overdue means due before today (UTC).
- **Lent Out** is an automatic read-only shelf with a reserved name.
- **UI labels:** a reader-facing label map ("Did Not Finish", "Finished", …).

Engineering notes:
- Add an idempotent migration in `init_db()` (`ALTER TABLE` add `archived_at`; `abandoned` → `did_not_finish`).
  `init_db()` **must import the models before** `create_all`.
- Custom Pydantic validators put a `ValueError` object in `exc.errors()`. Serialise them with
  `jsonable_encoder(..., custom_encoder={Exception: str})`, or the error handler returns 500.
- Declare `GET /api/books/archive` before `GET /api/books/{book_id}`.

**Expected result:** the unchanged v1.0 suite on v1.1 gives exactly **6 failed / 47 passed**:
- TC-012 (`abandoned` now 422);
- TC-027 (page size 25);
- TC-030 (breakdown key `did_not_finish`);
- TC-042 and TC-045 (label "Finished");
- TC-050 (25 books make one page, so Next stays disabled).

The two "uncertain" predictions (TC-009, TC-046) pass. That gives precision 0.75 and recall 1.0. The control
run on v1.0 gives 53/53.

## VERIFY BEFORE SAYING DONE

- Baseline 53/53.
- ChangeLens's own tests pass.
- A Demo Mode run completes through all three gates in a headless browser.
- The validator fix loop fires once.
- Every .docx renders and every .xlsx opens.
- v1.1 traceability: T1-T5 pass.
- Prediction check: 6/47 in folder mode and in git mode, reproduced twice; control 53/53; no server processes
  left running.
- Run the UI test suite twice in a row. Flaky tests show up on the second run.
- If a test that passed starts failing after an unrelated change, find the root cause. It is usually a timing
  assumption in the test or a missing loading state in the app.

## DO NOT

- Change the Test Case Document or test code before the Impact Report is approved.
- Record a human approval on the user's behalf.
- Put FR IDs, endpoints or TC IDs in the CR, or mention side effects.
- Invent IDs. Anything inferred is labelled as inferred, with a confidence.
- Treat "not mentioned" as "not impacted".
- Silently drop or renumber test cases.
- Hard-code or log API keys.
- Let agents call vendor SDKs.
- Claim tests pass, or that predictions are accurate, without having run them.
- Use `git reset --hard` or delete files in the user's folders without asking.
- Over-engineer: no cloud, Kubernetes or microservices.
