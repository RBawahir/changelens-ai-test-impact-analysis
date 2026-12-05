# ChangeLens Design Note v1.0

| Field | Value |
|---|---|
| Document | ChangeLens_Design v1.0 |
| Product | ChangeLens, an agentic test change-impact analyser |
| First target | Books Tracker v1.0 baseline + CR-001 |
| Author | Rashida Bawahir (QA Lead), with Claude |
| Date | 5 December 2026 |
| Status | For review (C1 checkpoint) |

## 1. Purpose and success criteria

ChangeLens takes a product's approved baseline artifacts and a change request, and produces two things:

1. A **Test Impact Analysis Report** that a QA manager reviews and approves.
2. Only after that approval, an updated **Test Case Document** (next version) with a change log.

ChangeLens is successful when:
- a QA engineer goes from "CR received" to an approved, traceable impact report and an updated test case document in minutes;
- when the changed application is run against the unchanged old test suite, the tests that break are the ones the report predicted. ChangeLens measures this itself (Section 10) instead of asking anyone to trust it.

Design principles:
- **Traceable by ID.** Every finding links CR → change item (CHG) → requirement (FR/NFR) → endpoint → test case (TC) → test function.
- **No invented IDs.** Anything not in the baseline or the CR is marked *proposed* or *inferred*, with a confidence level.
- **"Not mentioned" is not "not impacted".** Indirect impact is found through data, state and shared endpoints, using a dependency graph built at ingestion.
- **Deterministic where possible, LLM where judgement is needed.** Parsing, ID checks, rendering and file output are plain code. Interpretation, impact judgement and drafting are LLM work.
- **Vendor-neutral.** Agents talk to one `LLMProvider` interface and never import a vendor SDK.

## 2. Architecture at a glance

ChangeLens is one local Python process: a FastAPI server that hosts the web UI, the REST endpoints the UI calls, and the orchestrator that runs the agents in background threads. There is no cloud deployment, no message queue and no microservices.

```
Browser (server-rendered pages + small JS)
    |  HTTP + Server-Sent Events (live progress)
FastAPI app (changelens/web)
    |
Orchestrator  ---- RunStore (runs/<run_id>/ on disk: state, inputs, agent I/O, outputs)
    |
Agents (10)  ---- Tools: parsers, ID index, dependency graph, renderers, pytest runner
    |
LLMProvider interface
    |-- AnthropicProvider   (anthropic SDK)
    |-- OpenAIProvider      (openai SDK)
    |-- ClaudeCliProvider   (local `claude` CLI, uses the user's Claude subscription)
    |-- DemoProvider        (offline replay of curated outputs, no network, no key)
```

Stack: Python 3.11+, FastAPI, Jinja2 templates, plain JavaScript, Pydantic v2, jsonschema, python-docx, openpyxl, PyYAML, pypdf, difflib. One-command start: `start.bat` (Windows) or `./start.sh`.

## 3. Agents

Each agent has its own prompt file (`prompts/<agent>.md`), its own input and output JSON schema (`schemas/<agent>.input.json`, `schemas/<agent>.output.json`) and its own log (`runs/<run_id>/agents/<agent>/`). Every agent extends one `Agent` base class that handles schema validation, logging, token accounting and retry.

| # | Agent | Kind | Reads | Produces |
|---|---|---|---|---|
| 0 | Orchestrator | Code | Run config | Plan, stage order, retries, gate pauses |
| 1 | Baseline Ingestion | Tools + LLM | PRD, API spec, TCD, test code | Baseline Model + traceability gaps |
| 2 | CR Analyzer | LLM | CR text, baseline glossary | Change items (CHG-xx), ambiguities |
| 3 | Requirement Impact | LLM | Baseline Model, change items | Requirement impact matrix, v1.1 text, proposed new FRs |
| 4 | API Impact | LLM + tools | Baseline Model, change items | Endpoint/schema/status/default changes, breaking flags, new endpoints |
| 5 | Test Case Impact | LLM | Baseline Model, req + API impact | Action per TC, predicted v1.0-on-v1.1 result, new TCs, coverage gaps |
| 6 | Test Code Impact | Tools + LLM | TC impact, test function index | File/function → action, effort |
| 7 | Risk & Regression | LLM | All impacts | Risk per CHG, regression suite, effort |
| 8 | Report Writer | LLM + renderer | All of the above | Impact Report (.json, .docx, .xlsx) |
| 9 | TCD Updater | LLM + code | Approved report, baseline TCD | Test Case Document v1.1 (.docx, .xlsx) + change log |
| 10 | Reviewer/Validator | Code (+ LLM note) | Any stage output | Issues routed to the responsible agent |

### 3.1 Orchestrator
Plain code, not an LLM. It builds the stage plan from a static dependency graph, runs independent agents in parallel (thread pool), retries a failed agent call up to 2 times, pauses at review gates, persists state after every step so a run survives a server restart, and drives the validator fix loop (maximum 2 loops).

### 3.2 Baseline Ingestion Agent
Two steps:
- **Tool step (deterministic).** Parsers extract requirements (FR, NFR, US IDs with text and acceptance criteria) from the PRD (.md or .docx); endpoints, parameters with defaults and constraints, schemas and `x-fr-ids` from `openapi.yaml`; test cases from the TCD (.xlsx, .docx or .md tables); and test functions from the test code using Python's `ast` (file, function, docstring TC/FR IDs, URLs called, `data-testid`s used, literal values asserted). It builds the ID index and the explicit links Req → TC → test function and endpoint → Req.
- **LLM step.** Infers what the parsers cannot see: which requirement reads or writes which data fields and states (for example, the reading goal *reads* `Book.status` and `finished_at`), which TCs exercise which endpoints, and which assertions depend on a default value or an enum. This **dependency graph** is what lets later agents find side effects the CR never mentions.
- It reports **traceability gaps**: requirements with no TC, TCs with no requirement, TCs with no test function, test functions with no TC, endpoints with no FR.

### 3.3 CR Analyzer Agent
Splits the CR into atomic change items `CHG-01..n`, each labelled **Modify, Add, Remove, Rename or NFR change**, with the CR excerpt it came from, its own acceptance criteria and priority. It also lists **ambiguities and open questions** (`AMB-01..n`) for the product owner, each with why it matters and the assumption ChangeLens uses if nobody answers. It does not map to FR IDs; that is the next agent's job.

### 3.4 Requirement Impact Agent
For every baseline requirement (all of them, not only the obvious ones) it assigns one label: **Modified, Deprecated, New, Indirectly impacted, Regression-only or Not impacted**, with the linked CHG IDs, a rationale, a confidence (High, Medium, Low) and an `inferred` flag. For Modified requirements it drafts the v1.1 text. For new behaviour it proposes new IDs that continue the numbering (`FR-19`, `FR-20`, ...), clearly marked *proposed*.

### 3.5 API Impact Agent
Lists every impacted endpoint, schema field, status code, enum and default value. Each change is labelled **breaking** or **non-breaking** with a reason (for example, a changed default is breaking for clients that rely on it; a new optional field is not). It lists new endpoints, each traced to a CHG and a proposed FR. A tool cross-checks every cited method and path against the baseline spec.

### 3.6 Test Case Impact Agent
For **every** existing TC it decides one action:
- **Keep (regression):** still valid, include in regression.
- **Modify:** steps, data or preconditions change.
- **Re-baseline expected result:** steps stay; only the expected result changes.
- **Retire:** the behaviour no longer exists. The TC is kept in the document, marked Retired.

Separately, it predicts **whether the unchanged v1.0 test will pass or fail against v1.1** (`pass`, `fail`, `uncertain`). This is not the same as the action: a TC can need modifying to cover new behaviour and still pass. Section 10 uses this prediction to score accuracy. It also lists coverage gaps and specifies each new TC with its design technique (boundary value analysis, equivalence partitioning, state transition, decision table, error guessing, negative testing).

### 3.7 Test Code Impact Agent
Maps impacted TCs to test files and functions using the test function index, then estimates the change each needs: **assertion change, new fixture, new test, removal or no change**, with an effort in hours. At this stage it only reports; it never edits code.

### 3.8 Risk & Regression Agent
Rates each CHG by likelihood and impact (High, Medium, Low), selects the regression suite in tiers (must-run, should-run, full-regression recommendation), and estimates effort (test design, test code, execution).

### 3.9 Report Writer Agent
The LLM writes the executive summary for a non-specialist approver. Everything else is assembled by code from the validated agent outputs, so tables cannot drift from the data. It renders the report as JSON (the source of truth), .docx and .xlsx.

### 3.10 Test Case Document Updater Agent
Runs only after Gate 2 approval. The LLM drafts full text for modified and new TCs. Code then applies the approved actions: v1.0 TC IDs stay stable, new TCs continue the numbering (`TC-054`, ...), modified TCs get a revision and a list of changed fields (highlighted in the .docx and .xlsx), retired TCs stay with status *Retired (CR-001)* and a reason, every change links to its impact ID in the report, and the change log and traceability matrix are regenerated.

### 3.11 Reviewer/Validator Agent
Deterministic checks, run after the analysis stages and again after the TCD update:
- every CHG item is covered by at least one requirement impact;
- every requirement that is not "Not impacted" has at least one TC action or new TC;
- no TC is orphaned (every baseline TC has exactly one action; every new TC traces to a requirement);
- no invented IDs (every FR, TC, endpoint and CHG ID cited exists in the baseline, the CR analysis or the proposed-new list);
- v1.1 traceability is complete (every v1.1 requirement has at least one active TC).

Each issue names the responsible agent. The orchestrator re-runs that agent with the issues as feedback, then re-runs everything downstream of it. At most 2 loops; anything left over is shown in the report as an open validation issue, never hidden.

## 4. Orchestration flow

```
Inputs + settings
   |
   +--> [1] Baseline Ingestion ---+        (run in parallel)
   +--> [2] CR Analyzer ----------+
                                  |
                     GATE 1: review change items (optional)
                                  |
   +--> [3] Requirement Impact ---+        (run in parallel)
   +--> [4] API Impact -----------+
                                  |
        [5] Test Case Impact
                                  |
        [6] Test Code Impact --> [7] Risk & Regression
                                  |
        [10] Validator  --issues--> responsible agent (max 2 loops)
                                  |
        [8] Report Writer --> Impact Report (.json/.docx/.xlsx)
                                  |
                     GATE 2: approve Impact Report (MANDATORY)
                                  |
        [9] TCD Updater --> Test Case Document v1.1 (.docx/.xlsx) + change log
                                  |
        [10] Validator (v1.1 traceability)
                                  |
                     GATE 3: approve TCD v1.1 (optional)
                                  |
        Optional: Prediction check against the v1.1 app (Section 10)
```

Run states: `created → running → awaiting_gate_1 → running → awaiting_gate_2 → running → awaiting_gate_3 → completed`, plus `rejected` and `failed`.

## 5. Data contracts

All inter-agent data is JSON validated against a JSON Schema (Draft 2020-12) before it is passed on. A response that fails validation is sent back to the model with the validation errors, up to 2 times. Key fields:

### 5.1 BaselineModel (Ingestion output)
```
{ product, version,
  requirements: [{id, kind: FR|NFR|US, title, text, acceptance_criteria[], user_stories[]}],
  endpoints:    [{method, path, operation_id, req_ids[], params: [{name, in, default, constraints}],
                  request_schema, response_schema, status_codes[]}],
  schemas:      [{name, fields: [{name, type, enum[], constraints}]}],
  test_cases:   [{id, req_ids[], area, type, priority, title, preconditions, steps,
                  test_data, expected, test_ref}],
  test_functions: [{ref, file, function, tc_ids[], req_ids[], urls_called[], testids_used[],
                    asserted_literals[]}],
  links:        {req_to_tc{}, tc_to_function{}, endpoint_to_req{}},
  dependencies: [{req_id, reads[], writes[], states[], endpoints[], inferred, confidence}],
  gaps:         [{type, id, detail}] }
```

### 5.2 ChangeItems (CR Analyzer output)
```
{ cr_id, title,
  items: [{id: "CHG-01", type: Modify|Add|Remove|Rename|NFR, title, description,
           source_excerpt, acceptance_criteria[], priority}],
  ambiguities: [{id: "AMB-01", chg_ids[], question, why_it_matters, default_assumption}] }
```

### 5.3 RequirementImpact
```
{ impacts: [{impact_id: "IMP-R-01", req_id, v10_text, change_type, chg_ids[],
             v11_text, rationale, confidence: High|Medium|Low, inferred: bool}],
  proposed_requirements: [{id: "FR-19", title, text, acceptance_criteria[], chg_ids[]}] }
```

### 5.4 ApiImpact
```
{ changes: [{impact_id: "IMP-A-01", method, path, element, kind: request|response|status|default|enum|behaviour,
             before, after, breaking: bool, rationale, chg_ids[], req_ids[]}],
  new_endpoints: [{impact_id, method, path, purpose, req_ids[], chg_ids[]}] }
```

### 5.5 TestCaseImpact
```
{ actions: [{impact_id: "IMP-T-01", tc_id, action: Keep|Modify|Re-baseline|Retire, reason,
             chg_ids[], req_ids[], predicted_v10_on_v11: pass|fail|uncertain,
             field_changes: {steps?, test_data?, expected?, preconditions?}, confidence}],
  new_test_cases: [{new_id: "NTC-01", title, req_ids[], chg_ids[], technique, area, type,
                    priority, preconditions, steps, test_data, expected}],
  coverage_gaps: [{req_id, gap, covered_by_new[]}] }
```

### 5.6 TestCodeImpact, RiskRegression, ValidationIssues
```
TestCodeImpact:  { items: [{file, function, tc_ids[], action, detail, effort_hours}] }
RiskRegression:  { risks: [{chg_id, likelihood, impact, level, rationale, mitigation}],
                   regression: {must_run[], should_run[], full_regression_recommended, rationale},
                   effort: {design_hours, code_hours, execution_hours, total_hours, assumptions[]} }
ValidationIssues:{ loop, issues: [{rule, severity, agent, ids[], detail}], passed: bool }
```

### 5.7 ImpactReport and TestCaseDocument v1.1
The Impact Report JSON bundles every section in Section 7 plus `run_id`, provider, model and an `approval` block. The TCD v1.1 JSON holds each TC with `status (Active|Retired)`, `revision`, `changed_fields[]`, `change_ref` (impact ID) and `cr_ref`, plus `change_log[]` and `traceability[]`.

## 6. Provider layer

One interface; agents only ever receive an `LLMProvider`.

```
class LLMProvider(Protocol):
    name: str
    def generate(self, req: LLMRequest) -> LLMResponse            # text + TokenUsage
    def stream(self, req: LLMRequest) -> Iterator[StreamEvent]    # text deltas, then usage
    def generate_json(self, req: LLMRequest, schema: dict,
                      max_retries: int = 2) -> tuple[dict, LLMResponse]
    def test_connection(self) -> ConnectionResult
```

`generate_json` is implemented once in the base class: ask for JSON only, extract the JSON object, validate it against the schema, and on failure send the validation errors back to the model and retry. Usage from every attempt is added up, so retries are visible in the token count.

| Provider | Key source | Models offered (checked 5 Dec 2026 against vendor docs) | Notes |
|---|---|---|---|
| Anthropic | UI (masked) or `ANTHROPIC_API_KEY` | `claude-opus-5-5` (default), `claude-sonnet-5-5`, `claude-haiku-5-5`, `claude-fable-5-2`, or a custom ID | Messages API with streaming. Temperature is sent only if set; if the model rejects it, the provider retries once without it and logs a warning. |
| OpenAI | UI (masked) or `OPENAI_API_KEY` | `gpt-6.2-sol` (default), `gpt-6.2-astra`, `gpt-6.1-terra`, `gpt-6-luna`, or a custom ID | Responses API with streaming. |
| Claude CLI | None (uses the signed-in `claude` CLI) | Whatever the CLI accepts via `--model`; blank uses the CLI default | Prompt passed on stdin; `--output-format json` gives the result and usage. Clear errors if the CLI is missing or not signed in. |
| Demo Mode | None | n/a | Offline. Labelled "DEMO MODE — no LLM calls". |

Settings page: provider, model dropdown plus custom model ID, temperature, max tokens, masked API key field, "Test connection" button. Every run can override these. Keys are kept only on this machine (`data/secrets.json`, git-ignored) or read from environment variables. A logging filter redacts anything that looks like a key, and keys are never written to run logs.

## 7. Impact Report contents

1. Executive summary (plain language, for the approver)
2. CR summary and change item list (CHG)
3. Requirement impact matrix: Req ID, v1.0 text, change type, v1.1 text, rationale, confidence
4. API impact table, with breaking changes called out
5. Test case impact table: TC ID → action → reason → linked CHG/Req → predicted v1.0 result
6. Test code impact table: file/function → action → effort
7. New test cases required, with design technique
8. Indirect and hidden impacts (those not stated in the CR)
9. Regression suite selection
10. Risk and effort
11. Ambiguities and open questions for the product owner
12. Traceability chain: CR → CHG → Req → API → TC → test code
13. Validation result (checks run, issues, fix loops used)
14. Approval sign-off

Formats: `.json` (source of truth), `.docx` (for reading and approval) and `.xlsx` (one sheet per table, for filtering).

## 8. Demo Mode

- `DemoProvider` implements the same interface but never opens a network connection and needs no key. It looks up a curated response for each agent task in `demo/fixtures/books_tracker_cr001/`.
- The fixtures are a curated, realistic analysis of Books Tracker v1.0 and CR-001, written against the real baseline IDs. They are validated against the same JSON schemas as live output.
- Everything else is real: parsing, validation, the fix loop, gates, rendering and output files. The Test Case Impact fixture deliberately has one omission on its first attempt, so the demo shows the validator catching it and the fix loop correcting it.
- Streaming is simulated: the response is released in small chunks with short delays, so the pipeline view shows live agent-by-agent progress.
- Every page, report and log is stamped **DEMO MODE — no LLM calls**, and token usage is reported as 0, not estimated.
- Demo Mode only knows Books Tracker + CR-001. Pointed at other inputs, it stops with a clear message instead of inventing results.

## 9. Human review gates

| Gate | After | Default | Can be switched off? |
|---|---|---|---|
| Gate 1 | CR Analyzer (change items and ambiguities) | On | Yes |
| Gate 2 | Impact Report | On | **No. Mandatory.** |
| Gate 3 | Test Case Document v1.1 | On | Yes |

Options at every gate:
- **Approve.** Continue.
- **Edit and approve.** Edit the output (table view or JSON editor); it is re-validated against the schema, and the edit is recorded with the reviewer's name.
- **Regenerate with feedback.** Re-run the agents before the gate with the reviewer's feedback added to their prompts.
- **Reject.** End the run as `rejected`. Nothing downstream runs.

Hard rule: the TCD Updater cannot start unless the run record holds a Gate 2 approval (approver name, timestamp, report hash). The orchestrator checks this in code, not just in the UI.

## 10. Prediction check (validation against the changed app)

Optional final step, given a git repository with a baseline ref (`v1.0`) and a changed ref (`v1.1`):
1. Create a temporary git worktree at the changed ref.
2. Overlay the **unchanged** test code from the baseline ref.
3. Run pytest with a JUnit XML report.
4. Map each test function back to its TC IDs through the Baseline Model.
5. Compare actual failures with `predicted_v10_on_v11`: true/false positives and negatives, precision, recall, and a list of misses with their reasons.

"Uncertain" predictions are counted as predicted-fail for the score and also listed separately, so they can't flatter the result.

## 11. User interface

| Page | Content |
|---|---|
| New Run | Upload files or give local paths / a git URL for PRD, API spec, TCD, test code, CR (or paste CR text); optional v1.1 repo and refs; per-run provider override; gate switches |
| Settings | Provider, model dropdown + custom ID, temperature, max tokens, masked key, Test connection |
| Pipeline | Live status per agent (queued, running, done, failed), streamed output, prompt and response, tokens, duration, validator loops |
| Review | Gate panels with table view, JSON editor and the four options |
| Compare | Side-by-side TCD v1.0 vs v1.1, changed fields highlighted, filter by action |
| Downloads | All output files for the run |
| History | Past runs with status, provider, model, tokens, date |

## 12. Folder structure

```
ChangeLensApp/
  README.md  start.bat  start.sh  requirements.txt  .env.example  .gitignore
  docs/ChangeLens_Design.md, ChangeLens_Design.docx
  changelens/
    config.py  main.py  cli.py  orchestrator.py  run_store.py  logging_setup.py
    providers/  base.py  anthropic_provider.py  openai_provider.py
                claude_cli_provider.py  demo_provider.py  catalog.py  registry.py
    agents/     base.py  baseline_ingestion.py  cr_analyzer.py  requirement_impact.py
                api_impact.py  test_case_impact.py  test_code_impact.py
                risk_regression.py  report_writer.py  tcd_updater.py  validator.py
    parsers/    prd.py  openapi_spec.py  test_cases.py  test_code.py  change_request.py
    renderers/  report_docx.py  report_xlsx.py  tcd_docx.py  tcd_xlsx.py
    checks/     prediction_check.py
    prompts/    <agent>.md            (one per LLM agent)
    schemas/    <agent>.output.json   (one per agent)
    web/        routes.py  templates/  static/
  demo/fixtures/books_tracker_cr001/  <agent>[.attempt-N].json
  tests/        unit tests for parsers, providers, validator, orchestrator, renderers
  data/         settings.json, secrets.json   (git-ignored)
  runs/         <run_id>/ state.json, inputs/, agents/<agent>/, outputs/, run_log.json   (git-ignored)
```

## 13. Error handling and logging

- Structured JSON-lines logs per run and per agent: timestamp, agent, event, duration, token usage. API keys are redacted by a logging filter.
- Provider errors (authentication, rate limit, timeout) are retried with backoff where that makes sense; otherwise the agent fails, the run stops in `failed` with a readable message, and everything produced so far stays on disk.
- Input problems (missing file, unparseable PRD, unknown format) are reported on the New Run page before any agent runs.

## 14. Key decisions and trade-offs

| Decision | Why | Trade-off |
|---|---|---|
| Server-rendered UI, no React build | One process, one command to start on Windows | Less rich interactivity |
| Deterministic parsers before LLM | Exact IDs, cheap, repeatable | Needs formats it knows (md, docx, xlsx, OpenAPI, pytest) |
| JSON schemas between agents | Catches drift and invented fields early | Prompts must be strict |
| Separate "action" and "predicted result" per TC | Honest accuracy scoring | One more field for the model to get right |
| Validator is code | Repeatable checks, no hallucinated approvals | Catches structural issues, not every judgement error |
| Run state on disk, not a database | Easy to inspect, back up and diff | No multi-user concurrency (not needed) |

## 15. Known limitations (at design time)

- Demo Mode fixtures cover only Books Tracker + CR-001.
- Precision and recall are only as good as the changed app's tests are deterministic. UI timing flakiness would show up as false negatives and is reported as such.
- The OpenAI provider cannot be exercised live from the build environment (network policy), and you chose Demo Mode only for this run. Real providers are covered by unit tests with fake clients; a live run is a next step on your machine.
