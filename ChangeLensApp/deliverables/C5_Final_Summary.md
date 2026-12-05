# C5: ChangeLens Final Summary

| Field | Value |
|---|---|
| Assignment | RBT_ICT: Test Change-Impact Analysis with an Agentic App (Books Tracker) |
| Owner | Rashida Bawahir (QA Lead) |
| Date | 5 December 2026 |
| Folder | `D:\Rashida_Change Mgmt CR\` with `BookTrackerApp\` and `ChangeLensApp\`, both under git |

## 1. What was built

| Part | Deliverable | Where | Status |
|---|---|---|---|
| A1-A5 | Books Tracker v1.0: PRD, OpenAPI spec, app, Test Case Document (53 TCs), pytest + Playwright suite | `BookTrackerApp` tag `v1.0` | Reused from the earlier build; re-verified 53/53 pass |
| B1 | CR-001 in product-owner language (no IDs, no side effects stated) | `BookTrackerApp\change_request\CR-001.md/.docx` | Approved at checkpoint |
| C1 | Design note: 10 agents + orchestrator, data contracts, provider layer, Demo Mode, gates, folders | `ChangeLensApp\docs\ChangeLens_Design.docx/.md` | Approved at checkpoint |
| C2 | ChangeLens app: web UI, CLI, 4 providers, JSON-schema contracts, validator fix loop, gates, renderers, prediction check, 19 tests | `ChangeLensApp\` | Done |
| C3 | Run on v1.0 + CR-001: Impact Report (.docx/.xlsx/.json), Test Case Document v1.1 (.docx/.xlsx) with change log, run log | `ChangeLensApp\deliverables\C3_run_CR-001\` | Done; Gate 2 approved by Rashida Bawahir |
| C4 | Books Tracker v1.1 (CR-001 implemented); unchanged v1.0 suite run against it; precision/recall | `BookTrackerApp` branch `cr-001`, tag `v1.1`; `ChangeLensApp\deliverables\C4_validation\` | Done |
| C5 | This summary | `ChangeLensApp\deliverables\C5_Final_Summary.md/.docx` | Done |

## 2. Key results

**Impact analysis (C3)**
- 11 change items and 12 open questions for the product owner.
- 17 of 24 requirements modified or indirectly impacted; 5 new requirements proposed (FR-19 to FR-23).
- 20 API changes, 6 of them breaking.
- Test cases: 38 kept, 11 modified, 3 re-baselined, 1 retired, 28 new.
- Test Case Document v1.1 has 81 test cases. No v1.0 ID was dropped or renumbered, TC-009 is visibly retired, the new ones are TC-054 to TC-081, and every requirement has an active test.
- The validator caught a planted gap: FR-17 had no test on the first pass. One fix loop closed it.

**Hidden impacts found** (none stated in the CR):
- archived books would still count in stats, the reading goal and shelf counts;
- the status rename changes the visible text of every status;
- a pagination UI test breaks through its test data;
- the 'Lent Out' shelf could collide with user shelves;
- existing data must be migrated.

**Prediction accuracy (C4)**
- The unchanged v1.0 suite on v1.1 gave 6 failed and 47 passed. All 6 were predicted.
- Precision 0.75 (2 "uncertain" calls passed), recall 1.00.
- Counting firm predictions only, precision and recall are both 1.00.
- Control run on v1.0: 53/53 pass. Result reproduced in two full runs.

## 3. How to run

**ChangeLens**
```
cd "D:\Rashida_Change Mgmt CR\ChangeLensApp"
start.bat
```
- The first run creates `.venv` and installs the requirements, then opens http://127.0.0.1:8765.
- On **New run**, click **Use Books Tracker v1.0 + CR-001**, keep **Demo Mode**, then **Start analysis**.
- Approve at each gate. Then use **Downloads** and **Side-by-side v1.0 vs v1.1**.
- Command line: `.venv\Scripts\python -m changelens.cli --help`. ChangeLens's own tests: `.venv\Scripts\python -m pytest tests -q`.

**Books Tracker v1.1**
```
cd "D:\Rashida_Change Mgmt CR\BookTrackerApp"
git checkout cr-001        (git checkout main returns to v1.0)
```
- Start the backend and frontend as before.
- The existing database is migrated automatically on start: Abandoned becomes Did Not Finish, ratings are kept and the archive column is added.

**Prediction check from the UI**
- Open a completed run and fill in **Run prediction check**: repo = the BookTrackerApp folder, refs `v1.0` and `v1.1`.
- It takes about 2 minutes. It needs the Books Tracker test packages, installed once:
  `.venv\Scripts\pip install -r ..\BookTrackerApp\app\backend\requirements.txt pytest-playwright` and
  `.venv\Scripts\python -m playwright install chromium`. Alternatively, put another Python that has them in
  **Python for the tests**.

## 4. Known limitations

1. **No live LLM run yet.** All recorded results come from Demo Mode, which replays an analysis I wrote by hand. The Anthropic, OpenAI and Claude CLI providers are implemented and unit-tested with fake clients, but have not been run end to end. (OpenAI was not reachable from the build environment, and you chose Demo Mode for this round.)
2. **Same author for predictions and v1.1.** I wrote both the curated predictions and the v1.1 code. The predictions were committed before any v1.1 code, and v1.1 follows the approved report's assumptions, but an independent implementation would be a stronger test.
3. **Small sample:** 6 actual failures. The check also covers only "which existing tests break". It doesn't validate the 28 new test cases or the requirement labels.
4. **No v1.1 automated suite yet.** ChangeLens reports the test code changes but doesn't write them (by design at this stage). The 36 API and 13 UI smoke checks of v1.1 were ad-hoc scripts.
5. **Demo Mode covers only Books Tracker + CR-001.** Parsers expect `FR-xx`/`NFR-xx` PRD headings, OpenAPI 3.x, TCD tables with a TC ID column and pytest code.
6. **Local, single-user tool.** No login on the web UI; it binds to 127.0.0.1.
7. **Pre-existing Books Tracker test issues found along the way:** the UI fixture leaks the Vite server process, and TC-050 has a timing race. Both are reported in C4 and not yet fixed, because test code was deliberately left unchanged.

## 5. Recommended next steps

1. **Live run.** Run ChangeLens with Anthropic (`claude-opus-5-5`), OpenAI or the Claude CLI on the same inputs. Compare its report and prediction scores with the Demo Mode baseline, using the same prediction check.
2. **Answer the open questions.** The product owner should answer AMB-01, AMB-04, AMB-05 and AMB-08. If any answer differs from the assumption, re-run ChangeLens.
3. **Automate Test Case Document v1.1.** Apply the test code impact plan (about 22.5 h): update 15 tests, retire `test_delete_own_book`, add `test_archive.py`, `test_lending.py` and the UI file. Fix the TC-050 race and the fixture leak at the same time.
4. **Next ChangeLens step:** a Test Code Updater agent that drafts those test changes as a reviewable diff, behind its own gate.
5. **Push both repos to GitHub** and tag the ChangeLens release that produced the recorded results.
