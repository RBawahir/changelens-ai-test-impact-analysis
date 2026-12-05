# ChangeLens: What I Built and Why

| | |
|---|---|
| Project | ChangeLens, an AI agent team that works out how a change request affects testing |
| Built for | GenAI and Agentic AI course (Neural Chaos), assignment RBT_ICT |
| Built by | Rashida Bawahir, with an AI coding assistant (Claude) as pair programmer |
| Date | December 2026 |

## 1. The one-line pitch

**ChangeLens reads a change request and tells a QA team, in minutes and with evidence, exactly which
requirements, APIs and tests it affects. It then checks its own predictions against the real changed app.**

## 2. The 60-second version

> "When a product owner raises a change request, QA has to work out what it breaks: which requirements
> change, which test cases need updating, which can be retired, what new tests are needed. Today that's done
> by hand. It's slow, it depends on who does it, and it misses the side effects nobody wrote down.
>
> I built ChangeLens: a team of AI agents, each with one job, that reads the product requirements, the API
> spec, the test cases and the test code, plus the change request. It produces an impact report a QA manager
> approves, and then an updated test case document. A human approval gate is built in, and nothing changes
> until the report is signed off.
>
> Then I tested whether it was right. I implemented the change, ran the old test suite against the new
> version, and compared. It predicted every test that broke (6 out of 6). It also found side effects the
> change request never mentioned, like archived books still counting toward reading goals."

## 3. The problem it solves

Every change to a product raises the same questions for a QA team:

- **What changed?** Which requirements are modified, which are new, and which are affected indirectly?
- **What breaks?** Which API endpoints change, and will existing clients break?
- **What about our tests?** For each existing test case: keep it, update it or retire it? What new tests do we need?
- **What do we re-run?** What is the regression scope, and how much effort is it?

Answering these by hand takes days. The result depends on the person, and the hardest part is easy to miss:
**side effects the change request doesn't mention.** Product owners describe what they want, not everything
it touches.

## 4. What ChangeLens does, in plain words

**You give it:**

| Input | Example |
|---|---|
| The product requirements | Books Tracker PRD: 18 functional and 6 non-functional requirements |
| The API specification | OpenAPI file: 21 endpoints |
| The test case document | 53 test cases |
| The automated test code | 37 API tests + 16 browser tests |
| The change request | CR-001: half-star ratings, a "Paused" status, delete becomes archive, book lending, … |

**It gives you:**

1. **An Impact Analysis Report** for a QA manager to approve. It covers:
   - each change broken into small items;
   - every requirement and API change, rated;
   - an action for every test case, and the new test cases needed;
   - hidden side effects, risks and effort;
   - open questions for the product owner.
2. **After approval, an updated Test Case Document (v1.1).** Test IDs stay stable, retired tests stay visible,
   changes are highlighted and there's a change log.
3. **A prediction check.** It runs the old tests against the new version of the app and scores how accurate
   its predictions were.

## 5. How it works: a team of specialists

Think of it as a QA department where each person has one job, plus a coordinator and a reviewer.

| Agent | Like a… | Job |
|---|---|---|
| Orchestrator | Project manager | Runs the team in the right order, runs work in parallel where possible, pauses for human approval |
| Baseline Ingestion | Business analyst | Reads all the documents and code, links everything by ID, and maps what data each requirement depends on |
| CR Analyzer | Product analyst | Splits the change request into small, testable change items, and lists open questions |
| Requirement Impact | Requirements engineer | Rates every requirement: modified, new, indirectly affected, regression-only or not affected |
| API Impact | API architect | Finds every API change and flags which ones break existing clients |
| Test Case Impact | Senior test analyst | Decides keep / update / retire for every test, predicts which will fail, designs new tests |
| Test Code Impact | Test automation engineer | Maps those decisions to the actual test files and estimates the effort |
| Risk & Regression | Test manager | Rates risk per change and picks the regression suite |
| Report Writer | Technical writer | Writes the summary; the tables are filled in by code so they can't drift from the data |
| Test Case Document Updater | Test lead | After approval, produces the new test case document |
| Reviewer / Validator | Quality reviewer | Checks the team's work for gaps and sends it back for fixes (at most twice) |

**The flow:** read everything → analyse the change → assess impact → review → **human approval** →
update the test case document → (optional) human review → prediction check.

## 6. Why you can trust it: six guardrails

1. **A human approves before anything changes.** The approval gate is enforced in code, not just on screen:
   the updater refuses to run unless the report has a recorded approval, and it checks the report hasn't been
   edited since.
2. **A reviewer that is code, not AI.** It checks that every change item is covered, every affected
   requirement has a test, no test case is orphaned and no ID was made up. It caught a real gap during the
   demo run (the reading goal had no test) and sent it back to be fixed.
3. **Strict data contracts.** Every agent's output must match a defined structure, or it is sent back with
   the errors.
4. **No invented IDs.** Anything inferred is labelled as inferred, with a confidence level.
5. **It measures its own accuracy.** The prediction check compares what it said would break with what actually broke.
6. **Honest labelling.** The offline demo mode is labelled on every page and file, and reports zero AI usage.
   It never pretends to be a live model.

## 7. What it found on the Books Tracker change

| Measure | Result |
|---|---|
| Change items found in the CR | 11, plus 12 open questions for the product owner |
| Requirements modified or indirectly affected | 17 of 24, plus 5 new ones proposed |
| API changes | 20, of which 6 would break existing clients |
| Existing test cases | 38 keep, 11 update, 3 new expected result, 1 retire |
| New test cases needed | 28, each with a named test design technique |

**The side effects the change request never mentioned**, which are the most valuable part:

- **Archived books would still count in the stats, the reading goal and shelf counts.** The CR only said
  they disappear from lists and search.
- **Renaming "Abandoned" changes every status label on screen**, which breaks UI tests that check the text.
- **One UI test would break just because of its test data.** It creates exactly 25 books, which becomes one
  page when the page size changes to 25.
- **A "Lent Out" shelf could clash** with a user's own shelf of the same name.
- **Existing data needs migrating:** old ratings and old "Abandoned" records.

## 8. The proof: was it right?

I implemented the change (Books Tracker v1.1) and ran the **unchanged** old test suite against it.

| Question | Answer |
|---|---|
| Of the tests that actually broke, how many did it predict? (recall) | **6 of 6: 100%** |
| Of the tests it flagged, how many actually broke? (precision) | **6 of 8: 75%** |
| The 2 it flagged that didn't break | Both were marked "uncertain" because they depended on open product questions; it said exactly why |
| Control: same tests on the old version | 53 of 53 passed, so the failures come from the change |

**Honest caveats** (I bring these up myself in interviews):

- The run used **demo mode**: a curated analysis, written by hand against the real files and replayed by
  the tool, not a live AI model. To keep the test fair, those predictions were committed to version control
  **before** any v1.1 code existed.
- Six failures is a small sample. And this checks only one kind of prediction: which existing tests break.
- The live AI providers (Anthropic, OpenAI, Claude CLI) are built and tested with simulated responses; a
  live comparison run is the next step.

## 9. Key design decisions and why

| Decision | Why | Trade-off |
|---|---|---|
| Many small agents instead of one big prompt | Each step can be checked, logged, retried and replaced on its own | More moving parts to orchestrate |
| Code for parsing, checking and tables; AI for judgement | Code is exact and repeatable; AI is good at interpretation | Needs input formats it knows |
| Separate "what to do with this test" from "will it fail" | A test can need updating and still pass, so mixing them makes accuracy unmeasurable | One more thing for the model to get right |
| Human approval enforced in code | Approval must mean something; a button alone can be bypassed | A person must be available |
| One provider interface, four providers | No lock-in to one AI vendor; works offline in demo mode | Lowest-common-denominator features |
| Prediction check built into the tool | Trust has to be earned with evidence, not claimed | Needs the changed app and a working test setup |
| Simple local web app, files on disk | Easy to run on a laptop, easy to inspect and audit | Single user only |

## 10. What went wrong, and what I learned

These are good interview stories, because they show real engineering rather than a happy path.

- **The reviewer caught a real gap.** The test analyst step missed a test for the reading goal; the code
  reviewer flagged it and the agent fixed it on the second pass. Lesson: let independent checks find
  problems instead of trusting a single pass.
- **"Works on my machine" was real.** The test setup started servers with Linux-style commands
  (`python3`, `npx`) that don't work from Python on Windows, and the user had no Git. I made the tests
  cross-platform and added a no-Git mode to ChangeLens. Lesson: design for the user's machine, not the
  developer's.
- **A leaked test server polluted later runs.** A background web server from one test run stayed alive and
  answered the next run with old code. ChangeLens now runs tests in an isolated process group and cleans up
  everything. Lesson: test infrastructure needs testing too.
- **A small UI change exposed a flaky test.** Adding a "Saved" message shifted timing, and a pagination test
  started failing. The root cause was the page briefly showing "Page  of 1 (0 books)" before loading. I fixed
  the page, not the test. Lesson: a flaky test is often a real UX bug.
- **"Saves don't work" was a feedback problem.** The data was saved; the page just never said so. Lesson:
  check the data before assuming the logic is broken.
- **Approvals must come from people.** When the AI assistant tried to record an approval from an ambiguous
  message, it was blocked. It asked explicitly instead. Lesson: keep humans in charge of sign-off.

## 11. What I would do next

1. Run a live AI model on the same inputs and compare its report and accuracy with the demo baseline.
2. Get the product owner's answers to the open questions, and re-run if they differ from the assumptions.
3. Automate the 28 new test cases, then measure the quality of the new tests, not just predictions about old ones.
4. Add a "Test Code Updater" agent that drafts the test code changes as a reviewable diff, behind its own approval gate.
5. Try it on a second product and change request to see how well it generalises.

## 12. Questions interviewers are likely to ask

**Why agents instead of one prompt?**
Each agent has a narrow job, a strict output format and its own log. I can see exactly where a mistake came
from, retry just that step, and have a reviewer send specific work back. One giant prompt is a black box.

**How do you stop the AI making things up?**
Three layers. Strict output schemas. A code-based reviewer that rejects any ID not in the inputs. And the
rule that anything inferred is labelled with a confidence level. The tables in the report are built by code
from validated data, not written by the AI.

**How do you know it's accurate?**
I don't just claim it, I measure it. The prediction check runs the old tests against the new app and
scores the predictions. In this run: 100% recall and 75% precision, with both misses explained.

**What was the hardest part?**
Finding side effects nobody wrote down. The key was a dependency map built at the start: what data and
states each requirement reads. If a change touches that data, the requirement is flagged even if the CR
never mentions it.

**Why keep a human in the loop?**
Impact analysis drives what gets tested and released. A QA manager should own that decision, so approval
is a hard gate, enforced in code, with an audit trail (who approved, when, and a fingerprint of exactly what
was approved).

**Isn't the demo mode cheating?**
It's labelled everywhere and reports zero AI usage. It exists so the tool can be shown without an API key,
and so the rest of the pipeline (parsing, checking, approval, documents, scoring) can be tested
deterministically. The live providers use exactly the same pipeline.

**What would break it?**
Input formats it doesn't know (it expects FR-xx style requirements, OpenAPI and pytest), very large
baselines, and ambiguous change requests. That last one is why it lists open questions instead of guessing
silently.

**What did you personally do versus the AI assistant?**
I owned the problem, the requirements, the review and approval decisions, and the testing on my own
machine, where the real-world issues showed up. The AI assistant wrote most of the code under my direction.
That's how I'd expect a modern engineering team to work.

## 13. Glossary

| Term | Meaning |
|---|---|
| Change request (CR) | A product owner's request to change the product |
| Baseline | The approved current version: requirements, API, tests |
| Regression testing | Re-running existing tests to make sure nothing else broke |
| Traceability | Being able to follow a link from a requirement to its tests and code |
| Agent | An AI step with one job, defined inputs and a defined output |
| Precision | Of the tests it said would break, the share that did |
| Recall | Of the tests that broke, the share it predicted |
| Human-in-the-loop gate | A point where a person must approve before the process continues |
