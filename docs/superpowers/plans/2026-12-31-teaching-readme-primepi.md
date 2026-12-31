# Teaching README of primepi: Implementation Plan

spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
scope: primepi

> **Status: DONE** (math#400, merged 2026-12-31).

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development to implement this plan task-by-task.

**Goal:** `primepi/README.md` becomes a lesson that opens with a true story, and its manual moves to `primepi/REFERENCE.md`, with every computed figure still checked by a test.

**Architecture:** Task 1 moves the text into the new order without rewriting it, together with the test that reads the figures by section. Task 2 rewrites the opening and the path through the four methods. Reviews and fresh readers follow.

**Tech Stack:** Markdown, Python 3.14 (standard library, unittest), bats for the hook.

## Global Constraints

- No change to what `primepi` does, no new dependency, no new method (N1 to N4).
- Plain short English. Persisted text says nothing about how the file changed.
- The mathematics keeps its true level; the paragraph "What you need" names it.
- Every story and every date has a source that was opened.

## How the whole is verified

`python3 scripts/check_project_readmes.py` exits 0 with `primepi` out of `OLD_LAYOUT`; `tests.test_primepi_readme` passes with no fewer statements than before (count them on master first); `make test` at the root passes; one reviewer recomputes the claims, and two fresh readers at the named level read the lesson.

## Where the text goes

| Today | New place |
| --- | --- |
| What it computes | What it computes |
| Definitions; The fact that the three faster methods use; Precision | How it works |
| Why there are four methods; legendre; table; meissel; lmo; One example by hand; The four methods side by side; Which method to choose; Which is fastest in each language | Ways to solve it |
| Algorithm; What threads change; Repeated questions; From math to code | How this program does it |
| References | Outside work, References |
| Performance: the table of times that a reader needs | Our results, Performance |
| Steps; Time and memory (the long tables and how they were measured) | REFERENCE.md, How we measured |
| Usage; Correctness; Build and test | REFERENCE.md, sections of the same name |
| Quick start | How to run it, Quick start |

---

### Task 1: Move the text and its test

```yaml-task
id: 1
description: Move primepi's README text into the lesson and reference layout, together with the test that finds each figure by section
role: executor
model: sonnet
tdd: required
acceptance:
  - cmd: python3 -m unittest tests.test_primepi_readme tests.test_check_project_readmes tests.test_project_readmes
    exit_code: 0
  - cmd: python3 scripts/check_project_readmes.py
    exit_code: 0
  - cmd: make lint
    exit_code: 0
  - cmd: test -f primepi/REFERENCE.md
    exit_code: 0
max_retries: 3
files_touched: [primepi/README.md, primepi/REFERENCE.md, primepi/CLAUDE.md, tests/test_primepi_readme.py, scripts/check_project_readmes.py, scripts/pre-push, tests/scripts/pre_push.bats, .github/workflows/scripts.yml]
depends_on: []
requirements: [R20, R21]
```

- [ ] Count the statements that `tests/test_primepi_readme.py` checks on master and note the number.
- [ ] Let `Statement` name its file (`README.md` or `REFERENCE.md`), change the headings to the new places, and see the test fail.
- [ ] Move the text by the table above. Change wording only where a sentence points to a place that moved. Take `primepi` out of `OLD_LAYOUT`.
- [ ] Put a plain "What you need" paragraph and one "Try it first" question before the first table of `## Ways to solve it`; task 2 rewrites both.
- [ ] Add `primepi/REFERENCE.md` to the pattern of `RUN_PRIMEPI_README_CHECK` and to the workflow path beside `primepi/README.md`, with a bats test that fails without it.
- [ ] Compare the number of statements: it must not be lower.

### Task 2: The story and the path

```yaml-task
id: 2
description: Rewrite the opening of primepi's lesson and the path through its four methods (documentation, the figures stay under the test of task 1)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 -m unittest tests.test_primepi_readme tests.test_project_readmes
    exit_code: 0
  - cmd: grep -q "50,847,478" primepi/README.md
    exit_code: 0
max_retries: 3
files_touched: [primepi/README.md, primepi/REFERENCE.md, docs/superpowers/evidence/readme-review/primepi.md, docs/adr/0066-teaching-readmes.md]
depends_on: [1]
requirements: [R20]
```

- [ ] Open with Meissel's count of 1885 (50,847,478, too small by 56), Lehmer's of 1959 (too large by 1) and Bohman's (too small by 941), from Lagarias, Miller and Odlyzko 1985, and ask how one can know that a count is right.
- [ ] Come back to that question where the four methods agree.
- [ ] Give each method its mathematics in its own section, after a question to the reader.
- [ ] Write the review report with the table of old statements, in the form of `readme-review/fib.md`.
- [ ] Add the rule of R19 to ADR-0066.

## Non-goal check

N1 to N4: CLEAR (a fresh reviewer, 2026-12-31). No change to the plan was needed.
