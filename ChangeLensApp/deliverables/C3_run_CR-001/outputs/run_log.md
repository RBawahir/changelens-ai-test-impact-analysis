# ChangeLens run log — 20261205-033903-33fc3c

- Mode: **DEMO MODE — no LLM calls**
- Provider / model: demo / demo-replay
- Status: completed
- Total tokens: 0 (Demo Mode replays curated outputs; no LLM was called, so token usage is 0 (not estimated).)
- Validator fix loops: 1

| Agent | Kind | Status | Runs | Provider calls | Input tok | Output tok | Duration (s) |
|---|---|---|---|---|---|---|---|
| Baseline Ingestion | Tools + LLM | done | 1 | 1 | 0 | 0 | 0.75 |
| CR Analyzer | LLM | done | 1 | 1 | 0 | 0 | 0.68 |
| Requirement Impact | LLM | done | 1 | 1 | 0 | 0 | 0.74 |
| API Impact | LLM + tools | done | 1 | 1 | 0 | 0 | 0.56 |
| Test Case Impact | LLM | done | 2 | 2 | 0 | 0 | 2.17 |
| Test Code Impact | Tools + LLM | done | 2 | 2 | 0 | 0 | 0.41 |
| Risk & Regression | LLM | done | 2 | 2 | 0 | 0 | 0.25 |
| Report Writer | LLM + renderer | done | 1 | 1 | 0 | 0 | 0.38 |
| Test Case Document Updater | LLM + code | done | 1 | 1 | 0 | 0 | 1.17 |

## Gates

- Change items (CR Analyzer): approved by auto (gate switched off) at 2026-12-05T03:39:04+00:00
- Impact Report: approved by Rashida Bawahir at 2026-12-05T04:08:25+00:00
- Test Case Document v1.1: approved by auto (gate switched off) at 2026-12-05T04:08:42+00:00

## Validation

- analysis loop 0: 1 error(s), 0 warning(s): [V3] FR-17 is 'Indirectly impacted' (CHG-04, CHG-03) but no test case is modified, re-baselined, retired or added for it.
- analysis loop 1: 0 error(s), 0 warning(s)
- tcd: passed

Each agent's input, prompt(s), raw response(s), output and log are in `agents/<agent>/` inside the run folder.