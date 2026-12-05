"""Curated Demo Mode outputs (part 2): test case impact (two attempts, to show
the validator fix loop), test code impact, risk & regression, report narrative.
Authored before v1.1 was implemented; predictions are not tuned to results."""

H, M, L = "High", "Medium", "Low"

# (tc, action, reason, chgs, reqs, prediction, prediction_reason, field_changes, confidence)
A = [
    ("TC-001", "Keep", "Registration is untouched by CR-001.", [], ["FR-01"], "pass", "No changed data or endpoint.", {}, H),
    ("TC-002", "Keep", "Password policy unchanged.", [], ["FR-01"], "pass", "No changed data or endpoint.", {}, H),
    ("TC-003", "Keep", "Duplicate-email rule unchanged.", [], ["FR-01"], "pass", "No changed data or endpoint.", {}, H),
    ("TC-004", "Keep", "Login unchanged.", [], ["FR-02"], "pass", "Seeded credentials unchanged.", {}, H),
    ("TC-005", "Keep", "Login error unchanged.", [], ["FR-02"], "pass", "No change.", {}, H),
    ("TC-006", "Keep", "Books still start in want_to_read; regression for the extended Book schema.", ["CHG-01"], ["FR-03"], "pass",
     "Asserts 201 and status want_to_read, both unchanged.", {}, H),
    ("TC-007", "Keep", "ISBN validation unchanged.", [], ["FR-03"], "pass", "No change.", {}, H),
    ("TC-008", "Keep", "Editing descriptive fields unchanged; regression for FR-04.", ["CHG-04"], ["FR-04"], "pass", "Edits an active book only.", {}, H),
    ("TC-009", "Retire", "It verifies permanent deletion (GET returns 404 because the row is gone). Permanent deletion no longer exists in v1.1; archive and restore behaviour is covered by new test cases.",
     ["CHG-04"], ["FR-05"], "uncertain",
     "Passes only if an archived book's detail returns 404 and delete still returns 204 (AMB-05 default). If detail returns the archived book, it fails.", {}, M),
    ("TC-010", "Keep", "Cross-user delete still returns 404; regression for the new archive semantics.", ["CHG-04"], ["FR-05", "NFR-01"], "pass",
     "Asserts 404 for GET and DELETE on another user's book; unchanged.", {}, H),
    ("TC-011", "Keep", "Owner scoping unchanged; seeded counts stay 5 and 1 if the seed keeps existing users' books (NFR-04 note).", ["CHG-04"], ["FR-06"], "pass",
     "Seed has no archived books; counts unchanged unless the seed is changed.", {}, M),
    ("TC-012", "Modify", "Uses status 'abandoned', which v1.1 renames to 'did_not_finish', and does not cover Paused.",
     ["CHG-02", "CHG-03"], ["FR-07"], "fail", "Posts status=abandoned; v1.1 rejects the old value with 422 (AMB-01 default), so the 200 assertion fails.",
     {"title": "Valid status transitions succeed and set derived fields (incl. Paused and Did Not Finish)",
      "steps": "POST .../status reading, then .../status paused, then .../status reading, then .../status finished. On a second book: reading, then did_not_finish.",
      "expected": "reading sets current_page=0; paused → reading keeps current_page; finished/did_not_finish set finished_at (UTC now); every call HTTP 200."}, H),
    ("TC-013", "Modify", "Add invalid transitions introduced by Paused (want_to_read → paused, paused → finished) and the removed value 'abandoned'.",
     ["CHG-02", "CHG-03"], ["FR-07"], "pass", "Its two existing invalid transitions stay invalid in v1.1.",
     {"steps": "POST .../status finished from want_to_read; POST .../status reading from finished; POST .../status paused from want_to_read; POST .../status finished from paused; POST .../status abandoned from reading.",
      "expected": "All rejected with HTTP 422 (code=invalid_transition, or a validation error for the retired value 'abandoned')."}, H),
    ("TC-014", "Keep", "Progress calculation unchanged.", [], ["FR-08"], "pass", "No change.", {}, H),
    ("TC-015", "Modify", "Progress must also be rejected while Paused (AMB-03).", ["CHG-02"], ["FR-08"], "pass",
     "Its existing want_to_read case still returns invalid_state.",
     {"preconditions": "A book in want_to_read, and a book in paused (current_page=120).",
      "steps": "POST .../progress current_page=10 on each book.",
      "expected": "Both HTTP 422, code=invalid_state; the paused book keeps current_page=120."}, M),
    ("TC-016", "Modify", "Extend valid rating data to half-star values.", ["CHG-01"], ["FR-09"], "pass",
     "Rating 5 is still valid; 5 == 5.0 when the API returns a number.",
     {"title": "Set a valid whole or half-star rating while Finished", "test_data": "rating=5; rating=4.5",
      "steps": "POST .../rating rating=5, then rating=4.5.", "expected": "HTTP 200 each time; rating=5 then rating=4.5 in the response."}, M),
    ("TC-017", "Modify", "Out-of-range data must reflect the half-star scale (0, 3.3, 5.5) and the renamed terminal status.",
     ["CHG-01", "CHG-03"], ["FR-09"], "pass", "7 is still out of range and want_to_read is still not terminal.",
     {"test_data": "rating=7; rating=5.5; rating=3.3; rating=0; rating=4 on want_to_read",
      "steps": "POST .../rating with each invalid value on the finished book; POST .../rating rating=4 on the want_to_read book.",
      "expected": "All HTTP 422 (range/step validation, or code=invalid_state for the want_to_read book)."}, H),
    ("TC-018", "Keep", "Review on a finished book unchanged; DNF review is a new test case.", ["CHG-03"], ["FR-10"], "pass", "Uses finished only.", {}, H),
    ("TC-019", "Keep", "Shelf creation unchanged.", [], ["FR-11"], "pass", "No change.", {}, H),
    ("TC-020", "Keep", "Duplicate shelf rule unchanged; the reserved 'Lent Out' name is a new test case.", ["CHG-10"], ["FR-11"], "pass", "No change for 'favorites'.", {}, H),
    ("TC-021", "Keep", "Deleting a shelf keeps its books; unchanged.", [], ["FR-11"], "pass", "No change.", {}, H),
    ("TC-022", "Keep", "Add/remove shelf idempotency unchanged for user shelves.", ["CHG-10"], ["FR-12"], "pass", "Active book and user shelf.", {}, H),
    ("TC-023", "Keep", "Tag rules unchanged.", [], ["FR-13"], "pass", "No change.", {}, H),
    ("TC-024", "Keep", "Search matching unchanged; archived-book exclusion is a new test case.", ["CHG-04"], ["FR-14"], "pass",
     "Seed has no archived books.", {}, H),
    ("TC-025", "Keep", "AND-combination of filters unchanged; half-star and new status filter values are new test cases.", ["CHG-01"], ["FR-15"], "pass",
     "min_rating=5 is still valid; both seeded books rated 5.", {}, M),
    ("TC-026", "Keep", "Sort options unchanged.", [], ["FR-16"], "pass", "No change.", {}, H),
    ("TC-027", "Re-baseline", "Default page size changes from 20 to 25.", ["CHG-06"], ["FR-16"], "fail",
     "Asserts page_size == 20 on a request without page_size; v1.1 returns 25.",
     {"title": "Pagination defaults to page_size=25 and enforces the max of 100",
      "expected": "First call's page_size field is 25; second call is HTTP 422."}, H),
    ("TC-028", "Keep", "Goal upsert and progress unchanged for active books; archived-book exclusion is a new test case.", ["CHG-04"], ["FR-17"], "pass",
     "Seed has 2 finished books this year and none archived.", {}, M),
    ("TC-029", "Keep", "No-goal response unchanged.", [], ["FR-17"], "pass", "No change.", {}, H),
    ("TC-030", "Re-baseline", "status_breakdown keys change: 'abandoned' becomes 'did_not_finish' (and 'paused' may appear).",
     ["CHG-02", "CHG-03"], ["FR-18"], "fail",
     "Asserts the exact dict with key 'abandoned'; after migration the seeded book is did_not_finish.",
     {"preconditions": "Seeded library (2 finished books this year, 1 did_not_finish, 1 reading, 1 want_to_read).",
      "expected": "books_finished=2; pages_read=sum of those two books' pages; average_rating correct; status_breakdown = {finished:2, reading:1, want_to_read:1, did_not_finish:1} with no 'abandoned' key."}, H),
    ("TC-031", "Keep", "JWT enforcement unchanged.", [], ["NFR-01"], "pass", "No change.", {}, H),
    ("TC-032", "Keep", "Cross-user shelf 404 unchanged.", [], ["NFR-01"], "pass", "No change.", {}, H),
    ("TC-033", "Keep", "Error JSON shape unchanged; new endpoints get their own test case.", [], ["NFR-03"], "pass", "No change.", {}, H),
    ("TC-034", "Keep", "ISBN checksum rules unchanged.", [], ["NFR-05"], "pass", "No change.", {}, H),
    ("TC-035", "Keep", "Health unchanged.", [], ["NFR-06"], "pass", "No change.", {}, H),
    ("TC-036", "Keep", "Seed reset still produces a fixed dataset; existing users' counts must stay 5 and 1.", ["CHG-03"], ["NFR-04"], "pass",
     "Counts unchanged if new seed data is added for other users or as additional data that keeps priya at 5 books.", {}, M),
    ("TC-037", "Keep", "Register UI unchanged.", [], ["FR-01"], "pass", "No change.", {}, H),
    ("TC-038", "Keep", "Login UI unchanged.", [], ["FR-02"], "pass", "No change.", {}, H),
    ("TC-039", "Keep", "Add Book UI unchanged.", [], ["FR-03"], "pass", "No change.", {}, H),
    ("TC-040", "Keep", "Edit Book UI unchanged.", [], ["FR-04"], "pass", "No change.", {}, H),
    ("TC-041", "Modify", "Delete now archives: the flow must also check the book is in the Archive.", ["CHG-04"], ["FR-05"], "pass",
     "Clicking Delete still removes the row from the Library, assuming no confirmation dialog is added.",
     {"title": "Delete Book archives it and returns to the Library",
      "steps": "Open the book, click Delete; open the Archive page.",
      "expected": "Redirected to Library; book no longer listed; the book is listed on the Archive page."}, M),
    ("TC-042", "Re-baseline", "Status badges must show reader-facing labels (e.g. 'Finished', 'Did Not Finish') once Abandoned is renamed on screen.",
     ["CHG-03"], ["FR-06"], "fail",
     "Asserts the raw text 'finished'. Showing 'Did Not Finish' on screen needs a label map, which changes every status badge's text (HID-05).",
     {"expected": "5 book rows rendered, each with a reader-facing status label (e.g. 'Finished'); no badge shows 'Abandoned'."}, M),
    ("TC-043", "Modify", "Also check the buttons offered for a reading book (Paused, Finished, Did Not Finish) and that no Abandoned button exists.",
     ["CHG-02", "CHG-03"], ["FR-07"], "pass", "Its want_to_read assertions are unaffected by the change.",
     {"preconditions": "A book in want_to_read and a book in reading.",
      "steps": "Open each book's detail page.",
      "expected": "want_to_read: only 'Mark as reading'. reading: Paused, Finished and Did Not Finish buttons; no Abandoned button anywhere."}, H),
    ("TC-044", "Keep", "Progress display unchanged.", [], ["FR-08"], "pass", "No change.", {}, H),
    ("TC-045", "Modify", "Rating form must accept half-stars and the status label is reader-facing.", ["CHG-01", "CHG-03"], ["FR-09", "FR-10"], "fail",
     "Asserts book-detail-status == 'finished' (raw value); the reader-facing label changes it (HID-05).",
     {"title": "Rating/review form appears only once Finished or Did Not Finish, and accepts half-stars",
      "steps": "Check the detail page before and after the finished transition; enter rating 4.5 and save.",
      "expected": "Rating/review form is absent before and present after; rating 4.5 is saved and shown; status shows 'Finished'."}, M),
    ("TC-046", "Keep", "Shelf create and toggle unchanged for user shelves.", ["CHG-10"], ["FR-11", "FR-12"], "uncertain",
     "Clicks the LAST shelf toggle on the detail page. If 'Lent Out' is rendered as a toggle it may become the last one (AMB-08).", {}, L),
    ("TC-047", "Keep", "Tag editor unchanged.", [], ["FR-13"], "pass", "No change.", {}, H),
    ("TC-048", "Keep", "Live search unchanged.", [], ["FR-14"], "pass", "No change.", {}, H),
    ("TC-049", "Modify", "Status filter options change (Paused, Did Not Finish; no Abandoned).", ["CHG-02", "CHG-03"], ["FR-15", "FR-16"], "pass",
     "Selects option value 'finished', which still exists.",
     {"steps": "Check the status filter options; select status=finished; select status=did_not_finish; change sort to title.",
      "expected": "Options include Paused and Did Not Finish and not Abandoned; finished shows 2 books; did_not_finish shows 1; sort changes the order."}, H),
    ("TC-050", "Modify", "Test data creates 25 books, which is exactly one page at the new page size of 25.", ["CHG-06"], ["FR-16"], "fail",
     "With 5 seeded + 20 filler books and 25 per page there is no page 2: Next stays disabled and the click times out.",
     {"preconditions": "A library with more than 25 books (5 seeded + 21 or more added).",
      "test_data": "21 filler books (26 total)", "expected": "page-info shows Page 1 of 2, then Page 2 of 2, then Page 1 of 2."}, H),
    ("TC-051", "Keep", "Goal page unchanged.", [], ["FR-17"], "pass", "Seed unchanged.", {}, H),
    ("TC-052", "Keep", "Stats page unchanged in layout.", ["CHG-01"], ["FR-18"], "pass",
     "Average 5.0 still renders as '5' unless the page starts formatting to one decimal.", {}, M),
    ("TC-053", "Modify", "Latency threshold tightens from 300 ms to 200 ms.", ["CHG-11"], ["NFR-02"], "pass",
     "The v1.0 test asserts < 300 ms, which a faster v1.1 also meets.",
     {"title": "Search/list response time meets the v1.1 target", "expected": "95th-percentile response time is under 200ms (archived books excluded)."}, M),
]


def actions():
    out = []
    for i, (tc, act, reason, chgs, reqs, pred, pred_reason, fields, conf) in enumerate(A, start=1):
        out.append({"impact_id": f"IMP-T-{i:02d}", "tc_id": tc, "action": act, "reason": reason, "chg_ids": chgs,
                    "req_ids": reqs, "predicted_v10_on_v11": pred, "prediction_reason": pred_reason,
                    "field_changes": fields, "confidence": conf})
    return out


def ntc(n, title, reqs, chgs, tech, area, prio, pre, steps, data, exp, amb=()):
    return {"new_id": f"NTC-{n:02d}", "impact_id": "", "title": title, "req_ids": reqs, "chg_ids": chgs, "technique": tech,
            "area": area, "type": "functional" if tech not in ("Performance measurement",) else "performance",
            "priority": prio, "preconditions": pre, "steps": steps, "test_data": data, "expected": exp, "amb_ids": list(amb)}


NEW = [
    ntc(1, "Half-star rating boundaries are accepted", ["FR-09", "NFR-05"], ["CHG-01"], "Boundary value analysis", "api", "high",
        "A book in finished.", "POST .../rating with each value.", "0.5, 1.0, 4.5, 5.0", "Each returns HTTP 200 and the same value in the response."),
    ntc(2, "Invalid ratings are rejected", ["FR-09", "NFR-05"], ["CHG-01"], "Boundary value analysis", "api", "high",
        "A book in finished.", "POST .../rating with each value.", "0, 0.0, -0.5, 0.4, 3.3, 5.5, 6", "Each returns HTTP 422; the stored rating is unchanged."),
    ntc(3, "Existing whole-star ratings keep their value after the upgrade", ["FR-09"], ["CHG-01"], "Data migration check", "api", "medium",
        "Seeded priya library (Dune rated 5, A Brief History of Time rated 2).", "GET /api/books/{id} for both books.", "seed",
        "Ratings are 5 and 2 (numerically equal to the v1.0 values)."),
    ntc(4, "min_rating filter accepts half-star values", ["FR-15"], ["CHG-01"], "Equivalence partitioning", "api", "medium",
        "Finished books rated 4.0, 4.5 and 5.0.", "GET /api/books?min_rating=4.5", "min_rating=4.5; also min_rating=4.3 (invalid step)",
        "Only the 4.5 and 5.0 books are returned; min_rating=4.3 returns HTTP 422.", ["AMB-09"]),
    ntc(5, "Pause and resume a book keeps the current page", ["FR-07", "FR-08"], ["CHG-02"], "State transition", "api", "high",
        "A book in reading with current_page=120.", "POST .../status paused; GET the book; POST .../status reading.", "current_page=120",
        "Both transitions HTTP 200; status paused then reading; current_page stays 120 throughout."),
    ntc(6, "Invalid Paused transitions and progress while Paused are rejected", ["FR-07", "FR-08"], ["CHG-02"], "State transition", "api", "high",
        "A book in want_to_read and a book in paused.", "POST want_to_read → paused; POST paused → finished; POST .../progress on the paused book.",
        "n/a", "Transitions return HTTP 422 invalid_transition; progress returns HTTP 422 invalid_state.", ["AMB-02", "AMB-03"]),
    ntc(7, "Did Not Finish replaces Abandoned", ["FR-07", "FR-09", "FR-10"], ["CHG-03"], "State transition", "api", "high",
        "A book in reading; a book in paused.", "POST .../status did_not_finish on each; rate 3.5 and review one of them; POST .../status abandoned on another reading book.",
        "rating=3.5, review text", "did_not_finish returns HTTP 200 and sets finished_at; rating and review are saved; 'abandoned' returns HTTP 422.", ["AMB-01", "AMB-02"]),
    ntc(8, "Books marked Abandoned before the upgrade show as Did Not Finish", ["FR-07"], ["CHG-03"], "Data migration check", "api", "high",
        "Seeded priya library (A Brief History of Time was abandoned in v1.0).", "GET /api/books?status=did_not_finish", "seed",
        "Returns A Brief History of Time with status did_not_finish, finished_at and rating 2 preserved.", ["AMB-01"]),
    ntc(9, "No screen shows 'Abandoned'; status filter offers Paused and Did Not Finish", ["FR-07", "FR-15"], ["CHG-02", "CHG-03"], "Use case", "ui", "high",
        "Seeded priya account.", "Open the Library, the status filter, the detail page of the migrated book and of a reading book.", "n/a",
        "No visible text contains 'Abandoned'; filter has Paused and Did Not Finish; migrated book shows 'Did Not Finish'."),
    ntc(10, "Deleting a book archives it: hidden from list and search, listed in the Archive", ["FR-05", "FR-06", "FR-14", "FR-19"], ["CHG-04", "CHG-05"], "Use case", "api", "high",
        "A finished book with rating, review, a shelf and tags.", "DELETE /api/books/{id}; GET /api/books; GET /api/books?q=<title>; GET /api/books/{id}; GET /api/books/archive.",
        "n/a", "DELETE returns 204; book absent from list and search; detail returns 404; the book is listed in the archive.", ["AMB-05"]),
    ntc(11, "Restore returns the book unchanged", ["FR-19", "FR-13"], ["CHG-05"], "Use case", "api", "high",
        "An archived book that had status reading, current_page 120, a shelf and 2 tags.", "POST /api/books/{id}/restore; GET /api/books/{id}; GET /api/books.",
        "n/a", "Restore returns 200; status, progress, rating, review, shelf_ids and tags equal the pre-archive values; the book is back in the list."),
    ntc(12, "Other users cannot archive, list or restore my books", ["NFR-01", "FR-19"], ["CHG-04", "CHG-05"], "Negative testing", "api", "high",
        "priya's book archived; sam logged in.", "As sam: DELETE priya's book, GET /api/books/archive, POST .../restore on priya's book.", "n/a",
        "404 for delete and restore; sam's archive list does not contain priya's book; never 403."),
    ntc(13, "Archived books are excluded from stats and reading-goal progress", ["FR-17", "FR-18"], ["CHG-04"], "Decision table", "api", "high",
        "priya seeded: 2 books finished this year, goal 24.", "Archive Dune; GET /api/stats; GET /api/goals/{year}; restore Dune; repeat.", "n/a",
        "While archived: books_finished=1, pages_read=476, books_read=1, status_breakdown excludes Dune. After restore: values return to 2 / 888 / 2.", ["AMB-04"]),
    ntc(14, "Stats status breakdown uses the new statuses", ["FR-18"], ["CHG-02", "CHG-03"], "Equivalence partitioning", "api", "medium",
        "Seeded priya library with The Hobbit paused.", "Pause The Hobbit; GET /api/stats.", "n/a",
        "status_breakdown = {finished:2, paused:1, want_to_read:1, did_not_finish:1}; no 'abandoned' or 'reading' key with a stale count."),
    ntc(15, "Shelf book counts exclude archived books", ["FR-11"], ["CHG-04"], "Equivalence partitioning", "api", "medium",
        "priya's Favorites shelf has 2 books.", "Archive Dune; GET /api/shelves.", "n/a", "Favorites book_count is 1; after restore it is 2 again.", ["AMB-04"]),
    ntc(16, "Default page size is 25", ["FR-16"], ["CHG-06"], "Boundary value analysis", "api", "high",
        "A user with 30 books (and one with exactly 25 and 26).", "GET /api/books; GET /api/books?page=2.", "30 books; 25; 26",
        "page_size=25; page 1 has 25 items, page 2 has 5; total_pages is 1 for 25 books and 2 for 26."),
    ntc(17, "Record a loan and see it on the Lent Out shelf", ["FR-20", "FR-23"], ["CHG-07", "CHG-10"], "Use case", "api", "high",
        "An active book with no open loan.", "POST /api/books/{id}/loans; GET /api/shelves/lent-out; GET /api/books/{id}.",
        "borrower_name=Asha, lent_on=today, due_on=today+14", "201 with an open loan; the book is on Lent Out; the book's current_loan shows Asha."),
    ntc(18, "Loan validation rules", ["FR-20", "NFR-05", "NFR-03"], ["CHG-07"], "Equivalence partitioning", "api", "high",
        "An active book.", "POST loans with each invalid payload; then a valid loan; then a second loan for the same book.",
        "empty borrower; due_on = lent_on - 1 day; due_on = lent_on (valid boundary)",
        "Empty borrower and due before lend return 422 with the standard error shape; due_on == lent_on is accepted; a second open loan returns 409.", ["AMB-07"]),
    ntc(19, "Mark a loan returned", ["FR-21", "FR-23"], ["CHG-08", "CHG-10"], "State transition", "api", "high",
        "An open loan.", "POST /api/loans/{id}/return twice; GET /api/shelves/lent-out.", "n/a",
        "First call 200 with returned_on set; the book leaves Lent Out; second call 409."),
    ntc(20, "Overdue list boundaries", ["FR-22"], ["CHG-09"], "Boundary value analysis", "api", "high",
        "Open loans due yesterday, today and tomorrow; a returned loan due last week.", "GET /api/loans?status=overdue", "due yesterday / today / tomorrow / returned",
        "Only the loan due yesterday is listed.", ["AMB-10"]),
    ntc(21, "Other users cannot see or change my loans", ["NFR-01", "FR-20", "FR-21"], ["CHG-07", "CHG-08", "CHG-09"], "Negative testing", "api", "high",
        "priya has an open loan; sam logged in.", "As sam: GET /api/loans, POST /api/loans/{priya_loan}/return, POST /api/books/{priya_book}/loans.", "n/a",
        "sam sees no priya loans; return and create return 404."),
    ntc(22, "Lent Out is a reserved, read-only shelf", ["FR-11", "FR-12", "FR-23"], ["CHG-10"], "Negative testing", "api", "medium",
        "Logged in.", "POST /api/shelves name='Lent Out' and 'lent out'; GET /api/shelves.", "n/a",
        "Both create calls return 409; the user shelf list has no editable 'Lent Out' shelf.", ["AMB-08"]),
    ntc(23, "Search meets 200 ms p95 with 500 books (archived excluded)", ["NFR-02", "FR-14"], ["CHG-11", "CHG-04"], "Performance measurement", "api", "high",
        "500 books for one user, 50 of them archived.", "Issue 20 GET /api/books?q=<term> requests and measure latency.", "500-book fixture",
        "p95 < 200 ms; no archived book appears in any result.", ["AMB-11"]),
    ntc(24, "Archive and restore from the UI", ["FR-19", "FR-05", "NFR-04"], ["CHG-04", "CHG-05"], "Use case", "ui", "high",
        "Seeded priya account.", "Delete Dune from its detail page; open Archive; click Restore; open Library.", "n/a",
        "Dune leaves the Library, appears in the Archive with a restore button (data-testid), and returns to the Library after restore."),
    ntc(25, "Lend, return and overdue from the UI", ["FR-20", "FR-21", "FR-22", "FR-23", "NFR-04"], ["CHG-07", "CHG-08", "CHG-09", "CHG-10"], "Use case", "ui", "high",
        "Seeded priya account.", "On Educated's detail page record a loan due yesterday; open Shelves → Lent Out; open Loans → Overdue; mark returned.",
        "borrower=Ravi, due yesterday", "Educated is on Lent Out and in Overdue; after return it leaves both; all controls have data-testids."),
    ntc(26, "Half-star rating in the UI", ["FR-09"], ["CHG-01"], "Boundary value analysis", "ui", "medium",
        "A finished book.", "Enter 3.5 in the rating field and save; enter 3.3 and save.", "3.5; 3.3",
        "3.5 is saved and displayed; 3.3 shows a validation message and is not saved."),
    ntc(27, "An archived book cannot be lent and a lent book cannot be archived", ["FR-20", "FR-05"], ["CHG-07", "CHG-04"], "Decision table", "api", "medium",
        "One archived book; one book with an open loan.", "POST loans on the archived book; DELETE the lent book.", "n/a",
        "Lending the archived book returns 404; deleting the lent book returns 409 and it stays in the library.", ["AMB-06"]),
    ntc(28, "New endpoints require a token and use the standard error shape", ["NFR-01", "NFR-03"], ["CHG-05", "CHG-07", "CHG-08", "CHG-09"], "Negative testing", "api", "medium",
        "None.", "Call GET /api/books/archive, POST .../restore, POST .../loans, POST /api/loans/{id}/return, GET /api/loans without a token and with an invalid token.",
        "n/a", "All return 401 with body keys exactly {code, message, details}."),
]


def new_test_cases(include_goal_test: bool):
    out = []
    for n in NEW:
        if not include_goal_test and n["new_id"] == "NTC-13":
            continue
        out.append(dict(n))
    base = len(A)
    for i, n in enumerate(out, start=1):
        n["impact_id"] = f"IMP-T-{base + i:02d}"
    return out


def tc_impact(attempt: int):
    news = new_test_cases(include_goal_test=attempt >= 2)
    gaps = [
        {"req_id": "FR-19", "gap": "No baseline coverage for archive listing and restore.", "covered_by_new": ["NTC-10", "NTC-11", "NTC-12", "NTC-24"]},
        {"req_id": "FR-20", "gap": "Lending is new.", "covered_by_new": ["NTC-17", "NTC-18", "NTC-27"]},
        {"req_id": "FR-22", "gap": "Overdue boundary (due today) untested.", "covered_by_new": ["NTC-20"]},
        {"req_id": "FR-08", "gap": "Progress while paused.", "covered_by_new": ["NTC-05", "NTC-06"]},
        {"req_id": "FR-18", "gap": "Status breakdown with new statuses.", "covered_by_new": ["NTC-14"] + (["NTC-13"] if attempt >= 2 else [])},
    ]
    if attempt >= 2:
        gaps.append({"req_id": "FR-17", "gap": "Archived finished books in goal progress (found by the validator).", "covered_by_new": ["NTC-13"]})
    return {"actions": actions(), "new_test_cases": news, "coverage_gaps": gaps}


# ---------------------------------------------------------------- test_code_impact
def ti(file, function, tcs, action, detail, hours):
    return {"file": file, "function": function, "tc_ids": tcs, "action": action, "detail": detail, "effort_hours": hours}


TEST_CODE = {"items": [
    ti("api/test_books_crud.py", "test_delete_own_book", ["TC-009"], "Removal",
       "Remove (TC-009 retired). Archive behaviour moves to tests/api/test_archive.py (NTC-10).", 0.25),
    ti("api/test_status_progress.py", "test_valid_transitions", ["TC-012"], "Assertion change",
       "Replace status 'abandoned' with 'did_not_finish'; add reading → paused → reading and check current_page is kept.", 0.75),
    ti("api/test_status_progress.py", "test_invalid_transitions_rejected", ["TC-013"], "Assertion change",
       "Add want_to_read → paused, paused → finished and status=abandoned cases.", 0.5),
    ti("api/test_status_progress.py", "test_progress_rejected_when_not_reading", ["TC-015"], "Assertion change",
       "Add a paused book; assert invalid_state and current_page unchanged.", 0.5),
    ti("api/test_rating_review.py", "test_set_valid_rating", ["TC-016"], "Test data change", "Add rating=4.5.", 0.25),
    ti("api/test_rating_review.py", "test_rating_rejected_out_of_range_or_wrong_state", ["TC-017"], "Test data change",
       "Add 0, 3.3 and 5.5 to the invalid values.", 0.25),
    ti("api/test_search_filter_sort.py", "test_pagination_default_and_max", ["TC-027"], "Assertion change", "Assert page_size == 25.", 0.1),
    ti("api/test_goal_stats.py", "test_stats_dashboard_totals", ["TC-030"], "Assertion change",
       "status_breakdown key 'abandoned' → 'did_not_finish'.", 0.1),
    ti("api/test_performance.py", "test_search_latency_p95_under_target", ["TC-053"], "Assertion change",
       "Threshold 300 → 200 ms; archive 50 of the 500 fixture books and assert none is returned.", 0.5),
    ti("ui/test_book_crud_ui.py", "test_delete_book_flow", ["TC-041"], "Assertion change", "After delete, open the Archive page and assert the book is listed.", 0.5),
    ti("ui/test_library_ui.py", "test_library_lists_seeded_books", ["TC-042"], "Assertion change", "Expect the label 'Finished' instead of 'finished'.", 0.1),
    ti("ui/test_library_ui.py", "test_filter_and_sort_controls", ["TC-049"], "Assertion change",
       "Assert filter options include paused and did_not_finish and not abandoned; select did_not_finish → 1 row.", 0.5),
    ti("ui/test_library_ui.py", "test_pagination_controls", ["TC-050"], "Test data change", "Create 21 filler books instead of 20 so a second page exists at 25 per page.", 0.1),
    ti("ui/test_status_ui.py", "test_only_valid_transitions_shown", ["TC-043"], "Assertion change",
       "Add a reading book (The Hobbit): expect status-to-paused, status-to-finished, status-to-did_not_finish; no status-to-abandoned.", 0.5),
    ti("ui/test_status_ui.py", "test_rating_form_gated_by_status", ["TC-045"], "Assertion change",
       "Expect status label 'Finished'; enter 4.5 and assert it is shown.", 0.25),
    ti("ui/test_shelves_ui.py", "test_create_and_toggle_shelf", ["TC-046"], "No change",
       "No change if Lent Out is not rendered as a toggle (AMB-08). If it is, select the toggle by shelf name instead of '.last'.", 0.0),
    ti("api/conftest.py", "archived_book, open_loan (fixtures)", ["NTC-10", "NTC-11", "NTC-17", "NTC-19", "NTC-27"], "New fixture",
       "Fixtures that create an archived book and an open loan (with configurable due date) for the new API tests.", 0.75),
    ti("api/test_rating_review.py", "test_half_star_boundaries_accepted / test_invalid_ratings_rejected / test_whole_star_ratings_preserved",
       ["NTC-01", "NTC-02", "NTC-03"], "New test", "Parametrized boundary tests for valid and invalid half-star ratings; migration check on seeded ratings.", 1.0),
    ti("api/test_search_filter_sort.py", "test_min_rating_half_star / test_default_page_size_25", ["NTC-04", "NTC-16"], "New test",
       "Half-star min_rating filter and page-size boundaries at 25/26/30 books.", 1.0),
    ti("api/test_status_progress.py", "test_pause_resume_keeps_page / test_invalid_paused_transitions / test_did_not_finish / test_abandoned_migrated",
       ["NTC-05", "NTC-06", "NTC-07", "NTC-08"], "New test", "State transition tests for Paused and Did Not Finish; migration check.", 1.5),
    ti("api/test_archive.py", "test_delete_archives / test_restore_unchanged / test_cross_user_archive / test_shelf_counts_exclude_archived / test_archived_not_lendable",
       ["NTC-10", "NTC-11", "NTC-12", "NTC-15", "NTC-27"], "New test", "New file for archive and restore.", 2.5),
    ti("api/test_goal_stats.py", "test_archived_excluded_from_stats_and_goal / test_breakdown_new_statuses", ["NTC-13", "NTC-14"], "New test",
       "Archive, check stats and goal, restore, check again.", 1.0),
    ti("api/test_lending.py", "test_record_loan / test_loan_validation / test_return_loan / test_overdue_boundaries / test_cross_user_loans / test_lent_out_reserved / test_new_endpoints_auth",
       ["NTC-17", "NTC-18", "NTC-19", "NTC-20", "NTC-21", "NTC-22", "NTC-28"], "New test", "New file for lending.", 3.5),
    ti("api/test_performance.py", "test_search_latency_with_archive", ["NTC-23"], "New test", "Merged into the modified TC-053 test if preferred.", 0.5),
    ti("ui/test_archive_lending_ui.py", "test_archive_restore_flow / test_lend_return_overdue_flow", ["NTC-24", "NTC-25"], "New test",
       "New Playwright file; needs Archive and Loans pages with data-testids.", 3.0),
    ti("ui/test_status_ui.py", "test_no_abandoned_text / test_half_star_rating_ui", ["NTC-09", "NTC-26"], "New test", "Text scan for 'Abandoned'; half-star input.", 1.5),
]}

# ---------------------------------------------------------------- risk_regression
MUST = ["TC-006", "TC-008", "TC-009", "TC-010", "TC-011", "TC-012", "TC-013", "TC-015", "TC-016", "TC-017", "TC-018", "TC-022", "TC-024",
        "TC-025", "TC-027", "TC-028", "TC-030", "TC-036", "TC-041", "TC-042", "TC-043", "TC-045", "TC-046", "TC-049", "TC-050", "TC-051",
        "TC-052", "TC-053"]
ALL = [f"TC-{i:03d}" for i in range(1, 54)]
RISK = {
    "risks": [
        {"chg_id": "CHG-01", "likelihood": M, "impact": M, "level": M, "rationale": "Column and API type change (integer → number), migration of existing ratings, breaking for typed clients (IMP-A-02); touches rating, filter and stats.",
         "mitigation": "Boundary tests NTC-01/02/26, migration check NTC-03, contract note to API consumers."},
        {"chg_id": "CHG-02", "likelihood": M, "impact": M, "level": M, "rationale": "New state in a hard-coded transition graph; progress rule interaction (AMB-02/03 unanswered).",
         "mitigation": "Answer AMB-02/03; state transition tests NTC-05/06, TC-012/013 updates."},
        {"chg_id": "CHG-03", "likelihood": H, "impact": H, "level": H, "rationale": "Breaking enum rename (IMP-A-04/06/13), data migration, and raw status values shown throughout the UI (HID-05); 4 predicted v1.0 test failures.",
         "mitigation": "Confirm AMB-01; migration test NTC-08; UI text scan NTC-09; update TC-012/030/042/045."},
        {"chg_id": "CHG-04", "likelihood": H, "impact": H, "level": H, "rationale": "Changes the meaning of delete and silently affects every aggregate (stats, goal, shelf counts, search) that reads all books (HID-01/02/03); AMB-04/05 unanswered.",
         "mitigation": "Answer AMB-04/05 before development; NTC-10/13/15/27; full regression."},
        {"chg_id": "CHG-05", "likelihood": M, "impact": M, "level": M, "rationale": "Restore must bring back shelves, tags and progress exactly.", "mitigation": "NTC-11 compares all fields before and after."},
        {"chg_id": "CHG-06", "likelihood": L, "impact": L, "level": L, "rationale": "One config value, but breaks a UI test through its test data (HID-04).", "mitigation": "TC-027 re-baseline, TC-050 test data, NTC-16."},
        {"chg_id": "CHG-07", "likelihood": M, "impact": M, "level": M, "rationale": "New entity and endpoints; date validation and interaction with archive (AMB-06/07).", "mitigation": "NTC-17/18/21/27/28."},
        {"chg_id": "CHG-08", "likelihood": L, "impact": M, "level": L, "rationale": "Simple state change on a loan.", "mitigation": "NTC-19."},
        {"chg_id": "CHG-09", "likelihood": M, "impact": L, "level": L, "rationale": "Date boundary and time zone (AMB-10).", "mitigation": "NTC-20 with yesterday/today/tomorrow."},
        {"chg_id": "CHG-10", "likelihood": M, "impact": M, "level": M, "rationale": "A system shelf could collide with user shelves and the shelf toggle list (HID-06; TC-046 uncertain).", "mitigation": "Answer AMB-08; NTC-22."},
        {"chg_id": "CHG-11", "likelihood": M, "impact": M, "level": M, "rationale": "Tighter target on the same query that gains an archive filter (HID-07); in-process measurement only.",
         "mitigation": "Index on (owner_id, archived_at); TC-053 and NTC-23 at 200 ms; an end-to-end load test as a follow-up."},
    ],
    "regression": {"must_run": MUST, "should_run": [t for t in ALL if t not in MUST], "full_regression_recommended": True,
                   "rationale": "The full v1.0 suite runs in about 2 minutes and CR-001 changes shared data (statuses, deletion) that most features read, so run all 53 plus the 28 new test cases."},
    "effort": {"design_hours": 14.0, "code_hours": 22.5, "execution_hours": 2.0, "total_hours": 38.5,
               "assumptions": ["0.5 h to design each new test case, 0.25 h per modified one.",
                               "Code effort from the test code impact table (about 22 h).",
                               "Execution includes two full runs plus triage.",
                               "Open questions AMB-01..12 answered before development; each changed answer adds rework."]},
}

# ---------------------------------------------------------------- report_writer
REPORT = {
    "executive_summary": (
        "CR-001 makes six changes to Books Tracker: half-star ratings, a Paused status, renaming Abandoned to Did Not Finish, "
        "turning delete into a restorable archive, 25 books per page, and a new lending feature, plus a faster search target. "
        "ChangeLens split it into 11 change items and checked all 24 baseline requirements and 53 test cases against them.\n"
        "The test impact is moderate but real: 17 requirements change or are indirectly affected, 6 API changes are breaking, "
        "15 existing test cases need updating, 1 is retired and 28 new test cases are needed. ChangeLens predicts that 6 of the 53 "
        "current automated tests will fail against the new version as written, and 2 more depend on unanswered questions.\n"
        "The biggest risks are not in the CR text. Archiving a book would still count it in the stats dashboard, the reading goal and "
        "shelf counts unless the team decides otherwise, and the status rename changes words readers see on every screen. "
        "Twelve open questions for the product owner are listed; four of them (AMB-01, AMB-04, AMB-05 and AMB-08) should be answered before development starts."),
    "key_messages": [
        "11 change items; 17 of 24 requirements are modified or indirectly impacted; 5 new requirements proposed (FR-19 to FR-23).",
        "6 breaking API changes, mostly from the status rename, the rating type and the page-size default.",
        "53 existing test cases: 38 keep, 11 modify, 3 re-baseline, 1 retire (TC-009, permanent delete); 28 new test cases.",
        "Predicted on the unchanged v1.0 suite: 45 pass, 6 fail, 2 uncertain.",
        "Hidden impacts found: stats, goal and shelf counts would include archived books; UI labels change for every status; a pagination UI test breaks through its test data.",
        "Full regression recommended: the suite is fast and the change touches shared data.",
        "Approve on condition that AMB-01, AMB-04, AMB-05 and AMB-08 are answered or the stated assumptions are accepted.",
    ],
    "indirect_impacts": [
        {"id": "HID-01", "title": "Status breakdown keys change on the stats dashboard",
         "description": "The stats endpoint returns raw status values as keys. After the rename, 'abandoned' disappears and 'did_not_finish' and 'paused' appear. Dashboards or clients keyed on 'abandoned' break.",
         "how_found": "FR-18 dependency on Book.status values; TC-030 asserts the exact breakdown dict.", "chg_ids": ["CHG-02", "CHG-03"], "req_ids": ["FR-18"], "tc_ids": ["TC-030", "NTC-14"]},
        {"id": "HID-02", "title": "Archived books would still count in stats and the reading goal",
         "description": "Stats and goal progress count every finished book the user owns. The CR only removes archived books from lists and search, so a reader who archives a finished book would still see it counted.",
         "how_found": "FR-17 and FR-18 read Book.status and finished_at with no notion of hidden books.", "chg_ids": ["CHG-04"], "req_ids": ["FR-17", "FR-18"], "tc_ids": ["NTC-13"]},
        {"id": "HID-03", "title": "Shelf book counts include archived books",
         "description": "Shelf book_count counts every link row, so archived books would still be counted on their shelves.",
         "how_found": "FR-11 dependency on BookShelf rows.", "chg_ids": ["CHG-04"], "req_ids": ["FR-11"], "tc_ids": ["NTC-15"]},
        {"id": "HID-04", "title": "A UI pagination test breaks through its test data",
         "description": "The pagination UI test creates 20 books on top of 5 seeded ones, i.e. exactly 25. At 25 per page there is no second page, so the test fails even though pagination works.",
         "how_found": "TC-050's test data and the page-size dependency.", "chg_ids": ["CHG-06"], "req_ids": ["FR-16"], "tc_ids": ["TC-050"]},
        {"id": "HID-05", "title": "Status labels change on every screen",
         "description": "The UI shows raw status values ('finished', 'abandoned'). Showing 'Did Not Finish' needs reader-facing labels, which changes the visible text of every status and breaks UI tests that check it.",
         "how_found": "Ingestion note: status values are rendered raw; TC-042 and TC-045 assert the raw text.", "chg_ids": ["CHG-03"], "req_ids": ["FR-06", "FR-07"], "tc_ids": ["TC-042", "TC-045", "NTC-09"]},
        {"id": "HID-06", "title": "'Lent Out' could collide with user shelves",
         "description": "If Lent Out is a normal shelf, readers could create a duplicate, toggle books on and off it by hand, and it would appear in the shelf checkboxes on the book page.",
         "how_found": "FR-11/FR-12 dependency: all shelves are user-managed; TC-046 clicks the last shelf checkbox.", "chg_ids": ["CHG-10"], "req_ids": ["FR-11", "FR-12"], "tc_ids": ["TC-046", "NTC-22"]},
        {"id": "HID-07", "title": "The archive filter lands on the performance-critical query",
         "description": "Search must now exclude archived books while meeting a tighter 200 ms target on the same query.",
         "how_found": "FR-14 and NFR-02 share GET /api/books.", "chg_ids": ["CHG-04", "CHG-11"], "req_ids": ["FR-14", "NFR-02"], "tc_ids": ["TC-053", "NTC-23"]},
        {"id": "HID-08", "title": "Seed data changes would break count-based tests",
         "description": "Several tests assert seeded counts (5 and 1 books, 2 finished). Seed data for the new features must be added without changing these counts.",
         "how_found": "NFR-04 dependency and tc_dependencies for TC-011, TC-036, TC-028, TC-042.", "chg_ids": ["CHG-03", "CHG-07"], "req_ids": ["NFR-04"], "tc_ids": ["TC-011", "TC-036", "TC-042"]},
        {"id": "HID-09", "title": "Existing data must be migrated",
         "description": "Stored 'abandoned' statuses and integer ratings must be converted; the CR says existing books and ratings must look the same.",
         "how_found": "FR-07 and FR-09 store enum and integer values in the database.", "chg_ids": ["CHG-01", "CHG-03"], "req_ids": ["FR-07", "FR-09"], "tc_ids": ["NTC-03", "NTC-08"]},
        {"id": "HID-10", "title": "Rating type change can break API clients",
         "description": "Ratings become decimal numbers (4.5) in every book response; clients that expect integers may fail.",
         "how_found": "BookOut.rating schema type.", "chg_ids": ["CHG-01"], "req_ids": ["FR-09"], "tc_ids": ["TC-016"]},
    ],
    "recommendation": ("Approve the impact analysis as the basis for test planning, on condition that the product owner answers AMB-01 (API rename), "
                       "AMB-04 (archived books in stats, goal and shelf counts), AMB-05 (archived book detail) and AMB-08 (Lent Out shelf) "
                       "before development starts, or explicitly accepts the stated assumptions. Run the full regression suite plus the 28 new "
                       "test cases on v1.1, and re-run ChangeLens if any answer differs from the assumption."),
}
