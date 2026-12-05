# Books Tracker — Product Requirements Document

**Version:** 1.0
**Status:** Approved baseline (pre-CR-001)
**Owner:** Rashida Bawahir (QA Lead)

## 1. Overview

Books Tracker is a single-user web application that lets a reader track the
books they own or want to read: reading status and progress, ratings and
reviews, custom organization via shelves and tags, and a yearly reading goal
with a stats dashboard. This document is the v1.0 baseline against which
Change Request CR-001 will later be analyzed by ChangeLens. It is scoped
deliberately small (about 20 functional requirements) so the resulting
impact analysis stays reviewable by a QA manager in one sitting.

## 2. Personas

| Persona | Description | Needs |
|---|---|---|
| **Priya — the Avid Reader** | Reads 30-50 books a year, tracks progress on books in flight, rates and reviews everything she finishes, and sets a yearly goal she checks often. | Fast status/progress updates, an accurate goal-progress view, a satisfying stats dashboard. |
| **Sam — the Casual Reader** | Reads a handful of books a year, mostly wants a simple want-to-read list and a record of what's done. | Minimal friction; doesn't use shelves/tags heavily. |

## 3. Scope

**In scope (v1.0):**
- Single-user account registration, login, and JWT-based session authentication.
- Add, edit, delete, and view books (title, author, ISBN-10/13, genre, pages, published year, cover URL).
- Reading status lifecycle (Want to Read / Reading / Finished / Abandoned) with defined transitions.
- Reading progress (current page, percent complete) while a book is in Reading status.
- Star rating (integer 1-5) and free-text review, recorded once a book reaches Finished or Abandoned.
- Custom shelves and free-text tags, many-to-many with books.
- Search (title/author/ISBN), filtering (status/genre/shelf/rating), sorting, and pagination (default page size 20).
- A yearly reading goal (target number of books) with progress tracking.
- A stats dashboard summarizing the current year's reading activity.
- A `/health` endpoint and a seed/reset endpoint for deterministic test fixtures.

**Out of scope (v1.0 — explicitly not built, left for future CRs):**
- Multi-user sharing, social features, or book clubs.
- Lending or borrowing books to/from other people.
- Half-star or fractional ratings.
- Soft-delete/archive/restore of books (v1.0 deletion is permanent).
- Mobile apps; this is a web app only.

## 4. User Stories

| ID | As a... | I want to... | So that... | FR(s) |
|---|---|---|---|---|
| US-01 | visitor | register an account | I can start tracking my books | FR-01 |
| US-02 | registered user | log in | I get a session to use the app | FR-02 |
| US-03 | logged-in user | add a book with title/author/ISBN | I can record a book I own or want to read | FR-03 |
| US-04 | logged-in user | edit a book's details | I can fix mistakes or add info later | FR-04 |
| US-05 | logged-in user | delete a book | I can remove something I added by mistake | FR-05 |
| US-06 | logged-in user | view my library and a single book's detail | I can see what I'm tracking | FR-06 |
| US-07 | logged-in user | move a book through Want to Read → Reading → Finished/Abandoned | I can reflect my real reading state | FR-07 |
| US-08 | logged-in user | record my current page while reading | I know where I left off | FR-08 |
| US-09 | logged-in user | rate a book 1-5 once I finish or abandon it | I remember how I felt about it | FR-09 |
| US-10 | logged-in user | write a short review | I can capture my thoughts | FR-10 |
| US-11 | logged-in user | create and manage custom shelves | I can organize my library my own way | FR-11 |
| US-12 | logged-in user | put a book on one or more shelves | I can group related books | FR-12 |
| US-13 | logged-in user | tag a book with free-text labels | I can find books by my own labels later | FR-13 |
| US-14 | logged-in user | search my library by title/author/ISBN | I can find a specific book quickly | FR-14 |
| US-15 | logged-in user | filter by status/genre/shelf/rating | I can narrow a large library | FR-15 |
| US-16 | logged-in user | sort and page through my book list | I can browse a large library comfortably | FR-16 |
| US-17 | logged-in user | set a yearly reading goal and see my progress | I have a target and know if I'm on track | FR-17 |
| US-18 | logged-in user | see a stats dashboard for the year | I get a satisfying summary of my reading | FR-18 |

## 5. Functional Requirements

Each FR below carries Given/When/Then acceptance criteria. Unless stated
otherwise, every endpoint requires a valid JWT and operates only on data
owned by the authenticated user.

### FR-01 — User registration
- Given a visitor on the registration screen, When they submit a unique email and a password meeting the policy (min. 8 characters, at least one letter and one number), Then a new account is created, the password is stored only as a salted hash, and the response includes a valid JWT access token.
- Given an email already registered, When registration is attempted again with that email, Then the request is rejected with HTTP 409.

### FR-02 — User login
- Given a registered user, When they submit the correct email and password, Then they receive a valid JWT access token and HTTP 200.
- Given an incorrect email or password, When login is attempted, Then the request is rejected with HTTP 401, and the error message does not reveal which field was wrong.

### FR-03 — Add a book
- Given a logged-in user, When they submit a new book with title, author, and a valid ISBN-10 or ISBN-13 (checksum-validated), Then the book is created with status `want_to_read` and HTTP 201 is returned.
- Given an invalid ISBN checksum, When the book is submitted, Then the request is rejected with HTTP 422 and a field-level error.
- Genre, pages, published year, and cover URL are optional at creation.

### FR-04 — Edit a book
- Given a logged-in user and a book they own, When they submit updated fields, Then the book is updated and the new values are returned; ISBN and rating validation rules apply identically to edits.

### FR-05 — Delete a book
- Given a logged-in user and a book they own, When they request deletion, Then the book and its shelf/tag associations are permanently removed and HTTP 204 is returned.
- Given a book belonging to another user, When deletion is attempted, Then the request is rejected with HTTP 404 (not 403), so as not to confirm the book's existence to a non-owner.

### FR-06 — View library and book detail
- Given a logged-in user, When they request their book list or a single book by ID, Then only books they own are returned, including computed fields (current shelves, current tags).

### FR-07 — Reading status transitions
- The valid states are `want_to_read`, `reading`, `finished`, `abandoned`. Valid transitions: `want_to_read → reading`, `reading → finished`, `reading → abandoned`. All other transitions (e.g. `finished → reading`, `want_to_read → finished`) are rejected with HTTP 422.
- Given a book moves into `reading`, When no prior progress exists, Then `current_page` initializes to 0.
- Given a book moves into `finished` or `abandoned`, When the transition occurs, Then `finished_at` is set to the current UTC timestamp.

### FR-08 — Reading progress
- Given a book in `reading` status, When the user sets `current_page`, Then `percent_complete` is recomputed as `current_page / total_pages` (capped at 100%, rounded to the nearest whole percent); if `total_pages` is unknown, `percent_complete` is omitted.
- Given a book not in `reading` status, When a progress update is attempted, Then it is rejected with HTTP 422.

### FR-09 — Rating
- Given a book in `finished` or `abandoned` status, When the user sets a rating, Then it must be an integer 1-5; any other value is rejected with HTTP 422.
- Given a book not yet in a terminal status, When a rating is attempted, Then it is rejected with HTTP 422.

### FR-10 — Review
- Given a book in `finished` or `abandoned` status, When the user submits review text (0-2000 characters), Then it is stored and returned verbatim with the book.

### FR-11 — Shelf management
- Given a logged-in user, When they create a shelf with a non-empty name (max 50 characters), Then it is created scoped to that user; shelf names are unique per user, case-insensitive (a duplicate returns HTTP 409).
- Given a logged-in user, When they delete a shelf, Then the shelf and its book associations are removed, but the books themselves are not deleted.

### FR-12 — Assign book to shelf
- Given a logged-in user, a book they own, and a shelf they own, When they add the book to the shelf, Then the association is created (idempotent); a book may be on any number of shelves.
- Given a book currently on a shelf, When removed, Then the association is deleted and both the book and shelf continue to exist.

### FR-13 — Tagging
- Given a logged-in user and a book they own, When they add one or more free-text tags (max 30 characters each, max 10 tags per book), Then the tags are stored and returned with the book; tag comparison is case-insensitive (adding "Sci-fi" when "sci-fi" exists on the same book has no additional effect).

### FR-14 — Search
- Given a `q` query parameter, When supplied, Then books whose title, author, or ISBN contains the (case-insensitive) search term are returned.

### FR-15 — Filtering
- Given any combination of `status`, `genre`, `shelf_id`, and `min_rating` query parameters, When supplied, Then results are restricted to books matching all supplied filters simultaneously (logical AND).

### FR-16 — Sorting and pagination
- Given a `sort` parameter (`title`, `author`, `date_added`, `date_finished`, or `rating`) and `page`/`page_size` parameters (defaults: `page=1`, `page_size=20`, max 100), When supplied, Then the correctly sorted and paginated slice is returned along with `total_count`, `page`, `page_size`, and `total_pages`; a `page_size` above 100 is rejected with HTTP 422.

### FR-17 — Yearly reading goal
- Given a logged-in user, When they set a goal for a calendar year (`year`, `target_books`, a positive integer ≤ 1000), Then the goal is created or, if one exists for that year, updated (one goal per user per year).
- Given a user has a goal for year Y, When progress is requested, Then the server computes `books_read` = count of that user's books with status `finished` and `finished_at` within calendar year Y (UTC), and returns `books_read`, `target_books`, and `percent_complete` (capped at 100%).
- Given no goal exists for the requested year, When progress is requested, Then the response indicates no goal is set (not an error).

### FR-18 — Stats dashboard
- Given a logged-in user, When they request dashboard stats for a year (default: current year), Then the response includes: count of books finished that year, total pages read that year, average rating across books finished that year, and a count of books by status.

## 6. Non-Functional Requirements

### NFR-01 — Security
- Passwords are stored only as salted hashes (bcrypt or equivalent), never in plaintext or reversibly encrypted.
- JWT access tokens expire after 60 minutes.
- Any endpoint other than registration, login, and `/health` rejects a request with a missing, invalid, or expired JWT with HTTP 401.
- Cross-user access to another user's resource returns HTTP 404, never HTTP 403 (does not confirm existence).
- The seed/reset endpoint (FR-supporting, see NFR-04) is disabled whenever `ENV=production`.

### NFR-02 — Performance
- The book-list/search endpoint responds within 300ms at the 95th percentile for a library of up to 500 books, measured under the baseline load-test configuration documented in the test plan.

### NFR-03 — Reliability / error handling
- Every error response across every endpoint uses the consistent JSON shape `{"code": "...", "message": "...", "details": {...}}`, with `details` omitted or empty when there is nothing further to report.

### NFR-04 — Testability
- A `POST /api/dev/reset-seed` endpoint wipes and repopulates the database with a fixed, documented seed dataset (fixed users with known credentials, a fixed set of books/shelves/goals) so automated tests always start from an identical, known state. Disabled per NFR-01 in production.
- Every interactive element in the UI carries a stable `data-testid` attribute.

### NFR-05 — Data integrity
- ISBN-10 and ISBN-13 values are checksum-validated, not merely format-validated.
- Rating is strictly an integer in the closed range 1-5; any other value (including decimals) is rejected.
- `page_size` above 100 and `target_books` above 1000 are rejected with HTTP 422.

### NFR-06 — Availability
- `GET /health` requires no authentication and returns HTTP 200 within 100ms whenever the application is running, reporting at minimum `{"status": "ok"}`.

## 7. Data Model (conceptual)

```
User
  id, email (unique), password_hash, created_at

Book  (owner_id -> User)
  id, owner_id, title, author, isbn, genre, pages, published_year,
  cover_url, status (want_to_read|reading|finished|abandoned),
  current_page, percent_complete, rating (1-5, nullable),
  review (text, nullable), finished_at (nullable), created_at, updated_at

Shelf  (owner_id -> User)
  id, owner_id, name, created_at
  -- unique (owner_id, lower(name))

BookShelf  (book_id -> Book, shelf_id -> Shelf)
  book_id, shelf_id
  -- many-to-many join; no extra attributes

Tag  (book_id -> Book)
  id, book_id, label
  -- up to 10 per book; case-insensitive uniqueness within a book

ReadingGoal  (owner_id -> User)
  id, owner_id, year, target_books
  -- unique (owner_id, year)
```

## 8. Screens

1. **Register / Login** — email + password forms, link between the two.
2. **Library (list)** — search box, filter controls (status/genre/shelf/rating), sort dropdown, paginated book cards/rows, "Add book" action.
3. **Add / Edit Book** — form for all book fields, status control (only valid transitions enabled), progress field (visible only in Reading), rating/review fields (visible only once Finished/Abandoned).
4. **Book Detail** — full book info, shelves, tags, rating/review, status-change action.
5. **Shelves** — list of shelves with book counts; create/delete shelf; manage a shelf's books.
6. **Reading Goal** — set/update the yearly target; progress bar.
7. **Stats Dashboard** — year selector, books-finished count, pages-read total, average rating, status breakdown.

## 9. Assumptions

1. Single-user only; no sharing, teams, or admin roles in v1.0.
2. "Year" for the goal and dashboard means calendar year in UTC, based on the server clock, not the user's local timezone — called out explicitly so generated tests use UTC-based fixtures.
3. Deletion is a hard delete in v1.0 (permanently removed); this is a deliberate contrast point for later change requests.
4. The frontend is a React (Vite) single-page app calling the FastAPI backend; a server-rendered alternative is not built.
5. No email verification or password-reset flow in v1.0 (out of scope, not a defect).

## 10. Traceability Summary

Every FR above maps to at least one user story (§4) and will map to at least
one endpoint (§ API spec, A2) and at least one test case (§ Test Case
Document, A4). The full requirement → test case traceability matrix lives
in `Test_Case_Document_v1.0.xlsx`, not duplicated here to avoid drift
between two copies of the same data.
