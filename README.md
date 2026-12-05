# ChangeLens: AI agents for test change-impact analysis

**A team of AI agents that reads a change request and tells a QA team, with evidence, which requirements,
APIs and tests it affects. Then it checks its own predictions against the real changed app.**

![ChangeLens pipeline view](ChangeLensApp/docs/images/02_pipeline.png)

## Why I built it

When a product owner raises a change request, QA has to work out what it breaks. Which requirements change?
Which test cases need updating, which can be retired, and what new tests are needed? Today that is done by
hand. It is slow, depends on who does it, and misses the side effects nobody wrote down.

ChangeLens does this analysis in minutes, keeps a human in charge through approval gates, and measures how
accurate it was.

## Results on the worked example

The repository includes a complete example: **Books Tracker v1.0** (a full-stack app with requirements, an
API spec, 53 test cases and an automated test suite) and a change request, **CR-001**.

| | |
|---|---|
| Change request split into | 11 change items + 12 open questions for the product owner |
| Requirements | 17 of 24 modified or indirectly impacted; 5 new proposed |
| API | 20 changes, 6 of them breaking |
| Existing 53 test cases | 38 keep, 11 modify, 3 re-baseline, 1 retire; **28 new** |
| Prediction check (v1.0 tests run on v1.1) | 6 tests failed, **all 6 predicted** (recall 1.0, precision 0.75) |

It also found side effects the change request never mentioned. For example, archived books would still have
counted toward stats, the reading goal and shelf counts.

## How it works

Ten agents, each with one job, run as a pipeline with three human review gates:

1. **Read the baseline:** requirements, API spec, test cases and test code are parsed and linked.
2. **Analyse the change:** the change request is split into change items and open questions.
3. **Work out the impact:** separate agents assess requirements, the API, every test case and the test code,
   then risk and regression scope.
4. **Check the work:** a rule-based validator catches gaps (for example, a new requirement with no test) and
   sends the work back for a fix, up to twice.
5. **Report and approve:** a QA manager must approve the Impact Report (Word, Excel and JSON). Approval is
   locked to the exact report that was reviewed.
6. **Update the test cases:** only after approval, an updated Test Case Document is produced with stable
   IDs, visible retirements and a change log.
7. **Prove it:** the prediction check runs the old test suite against the changed app and scores the
   predictions with precision and recall.

![Gate 2 review: the Impact Report must be approved](ChangeLensApp/docs/images/03_gate2_review.png)

![Prediction check results](ChangeLensApp/docs/images/05_prediction_check.png)

## What this project shows

- **Agentic AI design:** single-purpose agents, parallel stages, schema-validated outputs, a validator with
  a fix loop, and resumable runs.
- **Human in the loop:** mandatory approval gates, with edit, regenerate-with-feedback and reject options.
- **Provider-agnostic LLM layer:** Anthropic, OpenAI, the Claude CLI, and an offline Demo Mode.
- **Test engineering:** traceability from requirements to test cases to test code, regression scoping, and
  measuring prediction accuracy against real test results.
- **Full-stack delivery:** FastAPI web app with live progress, plus Word and Excel report generation.

## Tech stack

| Part | Technology |
|---|---|
| ChangeLens | Python, FastAPI, Jinja2, server-sent events, Pydantic, JSON Schema, python-docx, openpyxl, Anthropic and OpenAI SDKs, pytest |
| Books Tracker (the example app) | FastAPI, SQLAlchemy, SQLite, JWT auth, React, Vite |
| Books Tracker tests | pytest (API tests), Playwright (UI tests) |

## Repository layout

```
ChangeLensApp/          the ChangeLens app, docs and the recorded run (deliverables/)
BookTrackerApp/         Books Tracker v1.0 baseline + change request CR-001
BookTrackerApp_v1.1/    Books Tracker v1.1 with CR-001 implemented (used by the prediction check)
```

## Try it

You need Python 3.10+ and Node.js 18+. Git and an API key are **not** needed: Demo Mode runs offline.

```
cd ChangeLensApp
start.bat          (Windows)
./start.sh         (macOS / Linux)
```

Then open http://127.0.0.1:8765, click **Use Books Tracker v1.0 + CR-001**, keep **Demo Mode** and click
**Start analysis**. Full steps are in [ChangeLensApp/README.md](ChangeLensApp/README.md).

## Read more

- [Project story, in plain language](ChangeLensApp/docs/ChangeLens_Interview_Pitch.md)
- [Technical design](ChangeLensApp/docs/ChangeLens_Design.md)
- [Prediction validation write-up](ChangeLensApp/deliverables/C4_validation/C4_Prediction_Validation_CR-001.md)
- [Final summary](ChangeLensApp/deliverables/C5_Final_Summary.md)
- [Running Books Tracker on its own](BookTrackerApp/README.md)

## A note on honesty

- The recorded run uses **Demo Mode**: a curated analysis written against the real files and replayed by the
  tool, labelled as Demo Mode everywhere it appears. With an API key, the same pipeline runs on a live model.
- The precision and recall figures come from actually running the v1.0 test suite against v1.1.
- Built as part of the GenAI and Agentic AI course (Neural Chaos), with Claude as an AI pair programmer.

## Author

**Rashida Bawahir**
