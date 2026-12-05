# C3: recorded ChangeLens run on Books Tracker v1.0 + CR-001

- Run ID: 20261205-033903-33fc3c, provider: **Demo Mode — no LLM calls** (curated agent outputs replayed; parsing,
  validation, fix loop, gates and rendering ran for real; token usage 0, not estimated).
- Gates: Gate 1 and Gate 3 switched off for this automatic run; Gate 2 (Impact Report) is mandatory and was not.
- Gate 2 approved by Rashida Bawahir on 2026-12-05 (recorded with report SHA-256 in `state.json`). The first
  resume after approval failed on a bug (input files had moved); it was fixed and the run resumed. Both are in the run history.
- `outputs/` holds the deliverables: `Test_Impact_Analysis_Report_CR-001.{docx,xlsx,json}`, `run_log.{json,md}`
  `Test_Case_Document_v1.1.{docx,xlsx,json}` (produced after Gate 2 approval) and the C4 prediction check
  `Prediction_Check_CR-001.{json,xlsx}`.
- `agents/<agent>/` holds each agent's input, the exact prompt sent, the raw response, the accepted output and its log.
- `state.json` is the run record (stages, gates with approver and report hash, validation history);
  `events.jsonl` is the live event stream shown in the UI.
