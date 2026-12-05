# Books Tracker v1.0 — Verification Log

This is the real, unedited evidence behind the "53/53 passed" claim printed in
`Test_Case_Document_v1.0.xlsx`/`.docx`. Per the assignment's instruction
("never claim tests pass or predictions are accurate unless you actually run
them and observe the results"), nothing below is asserted without having been
run in this session immediately before this log was written.

Run timestamp: **2026-11-28 04:20 UTC**

## 1. API test suite (pytest + FastAPI TestClient)

Command:
```
export JWT_SECRET_KEY=<32-byte random hex>
export DATABASE_URL="sqlite:///./test_api.db"
rm -f test_api.db
python3 -m pytest tests/api -q
```

Raw output:
```
.....................................                                    [100%]
37 passed in 35.06s
```

37/37 passed. No skips, no xfails, no warnings suppressed.

## 2. UI test suite (pytest-playwright, real backend + built frontend)

The `tests/ui/conftest.py` `servers` fixture launches a real backend
(uvicorn, port 8899) and rebuilds the frontend with
`VITE_API_BASE_URL` pointed at that same port before running `vite preview`
(port 4899) — this is the fix for the earlier stale-build bug recorded during
development, where a `dist/` built against the dev-default port silently
failed every fetch.

Command:
```
python3 -m pytest tests/ui -q
```

Raw output:
```
................                                                         [100%]
16 passed in 26.48s
```

16/16 passed, against real running servers and a real Chromium browser via
Playwright, not mocked network calls.

## 3. Traceability drift check

Confirms `test_design/test_cases.py` (the single source of truth behind both
the `.xlsx` and `.docx` Test Case Documents) has not drifted from the actual,
collectible pytest functions.

Command:
```
python3 test_design/check_traceability.py
```

Raw output:
```
TEST_CASES declares 53 test_ref entries
pytest actually collects 53 test functions
Matched: 53
OK: no traceability drift between TEST_CASES and the real test suite.
```

## 4. Requirement coverage

All 24 FR/NFR IDs in the v1.0 PRD (FR-01..FR-18, NFR-01..NFR-06) are covered
by at least one test case — see the "Requirements covered: 24 / 24 (0
uncovered)" line in the Test Case Document and the full matrix in its
"Traceability Matrix" sheet/section.

## Summary

| Suite | Tests | Result |
|---|---|---|
| API (pytest) | 37 | 37 passed |
| UI (pytest-playwright) | 16 | 16 passed |
| **Total** | **53** | **53 passed (100%)** |

Traceability drift between the documented test inventory and the real test
suite: **none** (53 declared, 53 collected, 53 matched).

## Known limitations, stated honestly

- **NFR-02 (performance)** is measured via FastAPI's in-process `TestClient`
  (`tests/api/test_performance.py::test_search_latency_p95_under_target`),
  which exercises real route/DB/serialization code but not real network
  round-trip latency (TCP, TLS, OS scheduling). The test and the PRD both
  note this; the baseline target is set accordingly as an application-layer
  latency budget, not an end-to-end SLA.
- UI tests run against Chromium only (the default pytest-playwright browser),
  not a cross-browser matrix — acceptable for a coursework baseline of this
  size per the "don't over-engineer" instruction.
- The UI suite was additionally run twice in a row during earlier development
  to confirm the goal-page async-race fix (see `Goal.jsx`) was not flaky;
  this log reflects the most recent single run, which is consistent with
  those two prior runs.
