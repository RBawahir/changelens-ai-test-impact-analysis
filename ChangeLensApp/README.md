# ChangeLens

**An AI agent team that works out how a change request affects testing, then proves whether it was right.**

Give ChangeLens a product's approved baseline (requirements, API spec, test cases, automated tests) and a
change request. In minutes it produces:

1. a **Test Impact Analysis Report**: impacted requirements, API changes (breaking or not), an action for
   every test case, new test cases, hidden side effects, risk, effort and open questions. A QA manager must
   approve it;
2. after approval, an updated **Test Case Document** with stable IDs, visible retirements, highlighted
   changes and a change log;
3. a **prediction check** that runs the old tests against the changed app and scores its own predictions
   (precision and recall).

It ships with a complete worked example, **Books Tracker v1.0 + change request CR-001**, and an offline
**Demo Mode**, so you can try everything without an API key.

![Pipeline view](docs/images/02_pipeline.png)

## Results on the worked example

| | |
|---|---|
| Change request split into | 11 change items + 12 open questions for the product owner |
| Requirements | 17 of 24 modified or indirectly impacted; 5 new proposed |
| API | 20 changes, 6 breaking |
| Existing 53 test cases | 38 keep, 11 modify, 3 re-baseline, 1 retire; **28 new** |
| Prediction check (old tests on the new app) | 6 failed; **all 6 predicted** (recall 1.0, precision 0.75) |

It also found side effects the change request never mentioned. For example, archived books would still have
counted toward stats, the reading goal and shelf counts. And one UI test would break only because its test
data made exactly one page at the new page size.

> The recorded run uses **Demo Mode**: a curated analysis written against the real files and replayed by the
> tool, labelled "DEMO MODE — no LLM calls" everywhere. The predictions were committed to Git before the
> changed app was written. See `deliverables/C4_validation/` for the full, honest write-up.

## Quick start (Windows, about 5 minutes)

**You need:** Python 3.10+ and Node.js 18+ (Node is only needed for the prediction check's browser tests).
Git is **not** needed.

Put the three folders side by side:

```
<any folder>\
  ChangeLensApp\          this repository
  BookTrackerApp\         Books Tracker v1.0 + CR-001 (the worked example)
  BookTrackerApp_v1.1\    Books Tracker v1.1 (CR-001 implemented), used by the prediction check
```

Then:

```
cd ChangeLensApp
start.bat
```

The first run creates `.venv` and installs the requirements. After that it opens http://127.0.0.1:8765.
On macOS/Linux use `./start.sh`.

### Try it

1. On **New run**, click **Use Books Tracker v1.0 + CR-001**, leave the provider on **Demo Mode** and click
   **Start analysis**.
2. Watch the agents work: status, live log, streamed output and **I/O & logs** for each agent.
3. At each **review gate** (shown at the top of the page), enter your name and **Approve**. You can also
   **Edit and approve**, **Regenerate with feedback** or **Reject**. Gate 2, the Impact Report, cannot be
   skipped.
4. Download the report and the updated Test Case Document from **Downloads**, and open
   **Side-by-side v1.0 vs v1.1**.

![Gate 2 review](docs/images/03_gate2_review.png)

### Run the prediction check

1. **One-time setup.** Install Books Tracker's test packages into its own Python:
   ```
   cd ..\BookTrackerApp
   run_tests.bat tests\api
   ```
   This takes a few minutes the first time (it downloads a browser for the UI tests) and should end with
   **37 passed**.
2. On a completed run's page, go to **Prediction check**. Choose **Two folders (no Git needed)**; the
   folders are filled in. Leave **Python for the tests** empty, so ChangeLens uses Books Tracker's own
   `.venv`.
3. Click **Run prediction check**. After about 2 minutes you should see 6 failed / 47 passed, precision
   0.75, recall 1.0.

![Prediction check](docs/images/05_prediction_check.png)

## Use a real AI model

Open **Settings** and pick a provider:

| Provider | What you need | Default model |
|---|---|---|
| Demo Mode | nothing (offline) | curated replay |
| Anthropic API | `ANTHROPIC_API_KEY` or a key saved on the Settings page | `claude-opus-5-5` |
| OpenAI API | `OPENAI_API_KEY` or a key saved on the Settings page | `gpt-6.2-sol` |
| Claude CLI | Claude Code installed and signed in (`claude` on PATH) | CLI default |

Model lists were checked against the vendor docs on 2026-12-05; any newer model ID can be typed into
**Custom model ID**. **Test connection** makes one tiny call.

Keys stay on your machine (`data/secrets.json`, git-ignored; environment variables win), and they are
redacted from every log.

## How it works

```
Baseline Ingestion ─┐ parallel                  Gate 1 (optional): review change items
CR Analyzer ────────┘ ──────────────────────────────┐
Requirement Impact ─┐ parallel                      │
API Impact ─────────┘ → Test Case Impact → Test Code Impact → Risk & Regression
→ Reviewer/Validator (sends fixes back, max 2 loops) → Report Writer
→ Gate 2 (MANDATORY) → Test Case Document Updater → Validator (v1.1) → Gate 3 (optional)
→ Prediction check (optional)
```

- **Ten agents behind an orchestrator.** Each agent has a prompt (`changelens/prompts/`), a JSON schema for
  its output (`changelens/schemas/`) and a full record of input, prompt, response and output
  (`runs/<run_id>/agents/`).
- **Vendor-neutral.** Agents only talk to one `LLMProvider` interface, which validates every reply against
  its schema and retries with the errors.
- **Code where exactness matters, AI where judgement matters.** Parsing, ID checks, the validator, every
  report table and the document rendering are plain code.
- **The approval gate is enforced in code.** The updater refuses to run without a recorded approval whose
  SHA-256 matches the report on disk.
- **Runs are resumable.** State is saved after every step.

Full design: [`docs/ChangeLens_Design.docx`](docs/ChangeLens_Design.docx).
Plain-language overview: [`docs/ChangeLens_Interview_Pitch.docx`](docs/ChangeLens_Interview_Pitch.docx).

![Side-by-side comparison](docs/images/04_compare.png)

## Command line

```
.venv\Scripts\python -m changelens.cli run --prd ..\BookTrackerApp\docs\Books_Tracker_PRD_v1.0.md ^
  --api ..\BookTrackerApp\api\openapi.yaml --tcd ..\BookTrackerApp\docs\Test_Case_Document_v1.0.xlsx ^
  --tests ..\BookTrackerApp\tests --cr ..\BookTrackerApp\change_request\CR-001.md --provider demo
.venv\Scripts\python -m changelens.cli status <run_id>
.venv\Scripts\python -m changelens.cli decide <run_id> --gate gate_2 --decision approve --approver "Your Name"
.venv\Scripts\python -m changelens.cli resume <run_id>
.venv\Scripts\python -m changelens.cli check <run_id> --changed-app-dir ..\BookTrackerApp_v1.1 --baseline-tests-dir ..\BookTrackerApp\tests
.venv\Scripts\python -m changelens.cli check <run_id> --repo ..\BookTrackerApp --baseline-ref v1.0 --changed-ref v1.1   (needs Git)
```

`run` stops at every enabled gate. `--no-gate-1` and `--no-gate-3` switch the optional gates off; Gate 2
always stops.

## Repository layout

```
changelens/          the app: agents, providers, parsers, renderers, prediction check, web UI, orchestrator, CLI
demo/fixtures/       curated Demo Mode outputs (generated and validated by tools/build_demo_fixtures.py)
docs/                design note, plain-language overview, build prompt, screenshots
deliverables/        the recorded CR-001 run (C3), the prediction validation (C4), the final summary (C5)
tests/               ChangeLens's own tests:  .venv\Scripts\python -m pytest tests -q
tools/               schema and fixture generators
data/, runs/         local settings/keys and run folders (git-ignored)
```

To rebuild the whole project from scratch with an AI coding assistant, use
[`docs/ChangeLens_Build_Prompt.md`](docs/ChangeLens_Build_Prompt.md).

## Troubleshooting

| Problem | Fix |
|---|---|
| `start.bat` fails at once | Check `python --version` (3.10+) or `py -3 --version` |
| A gate looks "stuck" | It's waiting for you. The review panel is at the top of the run page |
| Prediction check: "missing the package 'X'" | Run `run_tests.bat tests\api` once in `BookTrackerApp` |
| Prediction check: "Git is not installed" | Use **Two folders (no Git needed)** mode |
| Prediction check: "port already in use" | Close other Books Tracker windows (the tests use ports 8899 and 4899) |
| Demo Mode refuses my inputs | Demo Mode only knows Books Tracker + CR-001. Use a real provider for other products |

## Known limitations

- No live AI run has been recorded yet; the live providers are tested with simulated responses.
- The prediction check measures one thing: which existing tests break. It does not judge the new test cases.
- Input formats: Markdown or Word PRDs with `FR-xx`/`NFR-xx` headings, OpenAPI 3.x, test case tables with a
  TC ID column, pytest test code.
- Single user, local only. No login; it binds to 127.0.0.1.

## Credits

Built by Rashida Bawahir for the GenAI and Agentic AI course (Neural Chaos), with Claude as an AI pair
programmer.
