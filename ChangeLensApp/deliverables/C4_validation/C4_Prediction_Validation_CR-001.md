# C4: Validating ChangeLens's Impact Predictions for CR-001

| Field | Value |
|---|---|
| Change request | CR-001: Reading Flexibility and Book Lending |
| Impact report | TIA-CR-001 (ChangeLens run 20261205-033903-33fc3c, Demo Mode), approved at Gate 2 by Rashida Bawahir |
| Baseline | Books Tracker v1.0, tag `v1.0` (commit 468c8c4) |
| Changed application | Books Tracker v1.1, branch `cr-001`, tag `v1.1` (commit 879d001) |
| Test suite | Unchanged v1.0 suite: 37 API (pytest) + 16 UI (pytest-playwright) = 53 tests |
| Date | 5 December 2026 |

## 1. Result in one paragraph

ChangeLens predicted that 6 of the 53 unchanged v1.0 tests would fail against v1.1, and flagged 2 more as uncertain because they depended on unanswered product questions. When the v1.0 suite was run against v1.1, exactly those 6 tests failed and the other 47 passed. Every actual failure was predicted (recall 1.0). Both "uncertain" tests passed. The headline scoring counts "uncertain" as a predicted failure so it cannot flatter the result, which gives precision 0.75. Counting only firm "fail" predictions, precision and recall are both 1.0. The same suite passes 53/53 on v1.0, so the failures come from the change, not from the test harness.

## 2. How the check was run

1. CR-001 was implemented on branch `cr-001` and tagged `v1.1`. The implementation follows the assumptions stated in the approved report (AMB-01 to AMB-12). The `tests/` folder is byte-identical at `v1.0` and `v1.1`.
2. The ChangeLens prediction check (`python -m changelens.cli check ...`):
   - created a git worktree at `v1.1`;
   - overlaid the `v1.0` tests;
   - linked `app/frontend/node_modules`;
   - ran `pytest tests/api tests/ui` with a JUnit report;
   - mapped each test function back to its TC ID;
   - compared the results with `predicted_v10_on_v11` in the approved report.
3. Control run: the same unchanged suite, run the same way against `v1.0`, gave **53 passed**.
4. The full check was run twice. Both runs gave the same 6 failures and the same scores.

Order of work: the predictions were committed in ChangeLens (commit b532282, 2026-12-05 09:08 IST) **before** any v1.1 code existed (Books Tracker commit 879d001, 09:42 IST).

## 3. Scores

Positive class = "the unchanged v1.0 test fails on v1.1". The headline scores count "uncertain" as predicted-fail.

| Measure | Value |
|---|---|
| Tests scored | 53 (0 not run) |
| Actual failures on v1.1 | 6 |
| Predicted fail or uncertain | 8 (6 fail + 2 uncertain) |
| True positives | 6 |
| False positives | 2 (both "uncertain") |
| False negatives | 0 |
| True negatives | 45 |
| **Precision** | **0.75** |
| **Recall** | **1.00** |
| F1 | 0.857 |
| Precision / recall, firm "fail" predictions only | 1.00 / 1.00 |

## 4. Per test case

| TC | Test | Predicted | Actual | Outcome | Why it failed (or passed) on v1.1 | Matches predicted reason? |
|---|---|---|---|---|---|---|
| TC-012 | Valid status transitions | fail | fail | TP | `status=abandoned` now returns 422 (`assert 422 == 200`) | Yes |
| TC-027 | Pagination default and max | fail | fail | TP | Default page size is 25 (`assert 25 == 20`) | Yes |
| TC-030 | Stats dashboard totals | fail | fail | TP | Breakdown key `did_not_finish` instead of `abandoned` | Yes |
| TC-042 | Library lists seeded books (UI) | fail | fail | TP | Badge shows `Finished`, test expects `finished` | Yes |
| TC-045 | Rating form gated by status (UI) | fail | fail | TP | Status shows `Finished`, test expects `finished` | Yes |
| TC-050 | Pagination controls (UI) | fail | fail | TP | 25 books = one page at 25 per page; Next stays disabled and the click times out | Yes in 3 of 4 v1.1 runs. Once the test read the page counter before the list had loaded (section 6.1) |
| TC-009 | Delete an owned book | uncertain | pass | FP | Delete still returns 204, and an archived book's detail returns 404 (AMB-05 default), so the hard-delete assertions still hold | Prediction named this exact condition |
| TC-046 | Create shelf and toggle (UI) | uncertain | pass | FP | Lent Out was built as an automatic shelf that is not a checkbox (AMB-08 default), so the last checkbox is still the user's shelf | Prediction named this exact condition |

The other 45 tests were predicted to pass and passed.

## 5. Explaining the misses

- **False negatives: none.** No test broke that ChangeLens did not expect.
- **The 2 false positives were deliberate "uncertain" calls, not wrong calls.** Each depended on an open product question:
  - TC-009 on AMB-05 (can an archived book be opened by its link);
  - TC-046 on AMB-08 (is Lent Out a normal shelf).

  The report stated both conditions. v1.1 followed the report's default assumptions, and under those defaults both tests pass. Had the product owner chosen otherwise, both would have failed.
- **Passing is not the same as still being valid.** TC-009 passes, but it no longer tests what its title says: delete is no longer permanent. That is why the approved report retires it, independent of its pass/fail prediction. The same logic applies to the 11 Modify and 3 Re-baseline actions: most of those tests still pass but no longer cover the changed behaviour.

## 6. Findings beyond the scores

### 6.1 A timing weakness in the v1.0 UI pagination test (TC-050)
In the first full run, TC-050 failed one step earlier than predicted: it read the page counter immediately after `page.reload()`, before the list had loaded, and saw "Page  of 1 (0 books)". Clean reruns of TC-050 alone:

| Ref | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| v1.0 | pass | pass | pass |
| v1.1 | fail (read before load) | fail (Next disabled) | fail (Next disabled) |

The test fails on v1.1 every time, so it is a genuine true positive. But it has a race: it asserts on `page-info` without waiting for data. v1.1 serialises an extra loan relationship per book, which makes the list slightly slower and exposes the race more often. **Recommendation:** when TC-050 is modified (as the report requires), wait for the page-info text to contain the book count before asserting.

### 6.2 The v1.0 UI test fixture leaks a server process
`tests/ui/conftest.py` stops the `npx` wrapper on teardown but not the Vite preview process under it. The leaked server keeps port 4899 busy and serves a stale build to the next run. During my reruns this made TC-050 time out on the login page even on v1.0, until I found and killed the leaked process. ChangeLens's prediction check now runs pytest in its own process group and kills the whole group afterwards, so this cannot contaminate a check. **Recommendation:** fix the fixture (start Vite directly, or kill the process group) when the test code is updated for v1.1.

### 6.3 A v1.1 implementation bug that no test case would have caught
While building v1.1, a smoke check found that the app's validation-error handler crashed (HTTP 500) when a custom validator rejected input, for example a rating of 3.3. It was fixed before tagging v1.1. Nothing in the v1.0 suite exercises custom validators, so this is a gap the new test cases NTC-02 and NTC-18 (invalid ratings and loan validation, with the standard error shape) are designed to close.

## 7. Honest limitations

- **The predictions come from Demo Mode.** They are the curated analysis I wrote by hand against the baseline, replayed by ChangeLens; they are not a live LLM's output. This check measures that analysis and ChangeLens's pipeline (parsing, traceability, validation, scoring), not a model. A live-provider run should be scored the same way.
- **The same author wrote the predictions and v1.1.** Mitigations:
  - the predictions were committed before any v1.1 code existed;
  - v1.1 follows the approved report's stated assumptions, which is what a development team would receive;
  - the two cases that hinged on those assumptions were scored against ChangeLens.
- **The sample is small:** 6 actual failures. Recall 1.0 on 6 failures is encouraging, not proof.
- **This checks one kind of prediction:** which unchanged tests break. It does not measure the quality of the 28 new test cases, the requirement impact labels or the hidden-impact findings. Those need the new tests to be automated and run against v1.1.
- **The v1.1 smoke checks are ad-hoc scripts, not a test suite:** 36 API and 13 UI checks, all passing. The v1.1 automated suite (modified and new test cases) has not been written yet.

## 8. Evidence files

| File | Content |
|---|---|
| `Prediction_Check_CR-001.json` / `.xlsx` | Scores and per-TC predicted vs actual, from the second full run |
| `prediction_check_pytest_output.txt` | Raw pytest output of that run against v1.1 (6 failed, 47 passed) |
| `control_run_v1.0_pytest_output.txt` | Raw pytest output of the control run against v1.0 (53 passed) |
| `../C3_run_CR-001/outputs/Test_Impact_Analysis_Report_CR-001.*` | The approved report the predictions came from |
