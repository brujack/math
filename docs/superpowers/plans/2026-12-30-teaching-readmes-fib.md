# Teaching READMEs, trial with fib: Implementation Plan

spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
scope: trial

> **Status: DONE** (math#399, merged 2026-12-30). The standard changed during the work: see R13 to R18 in the spec.

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development to implement this plan task-by-task.

**Goal:** the checker knows the new README standard, and `fib/README.md` is the first README that follows it.

**Architecture:** `scripts/check_project_readmes.py` gets a second layout beside the present one. A set names the projects that still have the old layout. Every check that reads a section asks one helper for it, which finds `##` and `###` sections alike. A small program under `docs/superpowers/evidence/readme-ways/` measures the ways for `fib`.

**Tech Stack:** Python standard library.

## Global Constraints

- The seven `##` headings and the `###` headings under them are exactly those of R1 and R2.
- A check that finds no section to read fails. It never passes on nothing.
- No program changes. No new dependency. No README is generated.
- The named statements of `fib/README.md` keep their names: Closed form (Binet's formula), Identity, Consequence (rounding), Count of numbers written, Output size.
- The pull request stays a draft until the operator approves the README.
- Plain short English. Comments say why.

## Verification

`python3 scripts/check_project_readmes.py` exits 0 on the tree; the root Python tests pass; `readme-ways/fib.py` exits 0 and its figures are those of the README; a claim check, two readers and the list of old statements are in `readme-review/fib.md`.

---

### Task 1: The checker

```yaml-task
id: 1
description: Teach check_project_readmes.py the new layout, the set of old projects, the set with one sensible way, and anchors, tests first
role: executor
model: sonnet
tdd: required
acceptance:
  - cmd: python3 -m unittest tests.test_check_project_readmes tests.test_project_readmes
    exit_code: 0
  - cmd: python3 scripts/check_project_readmes.py
    exit_code: 0
  - cmd: ruff check scripts/check_project_readmes.py tests/test_check_project_readmes.py && ruff format --check scripts/check_project_readmes.py tests/test_check_project_readmes.py && pyright scripts/check_project_readmes.py tests/test_check_project_readmes.py
    exit_code: 0
max_retries: 3
files_touched: [scripts/check_project_readmes.py, tests/test_check_project_readmes.py]
depends_on: []
parallel_group: base
requirements: [R1, R2, R3, R4, R5, R6]
```

**Produces:** `OLD_LAYOUT` (all 17 projects until task 3 takes `fib` out), `ONE_WAY` (empty until `sq` is rewritten), the anchor check.

- `OLD_LAYOUT` projects are checked exactly as today, plus anchors. All others against the new layout.
- One function gives the text of a section at any level. A `###` section ends at the next `##` or `###` heading outside a fenced block.
- Anchors follow GitHub's rule: lower case, punctuation dropped (letters, digits, spaces, hyphens and underscores stay, in any script), spaces to hyphens, `-1`, `-2` for repeats, backticks and link targets dropped. `#top` is allowed. Anchors into other Markdown files of the repository are checked too.
- Tests with a minimal README of the new layout that passes, and one test for each rule that breaks only that rule. Mutation by hand: remove each new rule in turn and see a test fail.

### Task 2: Measure the ways

```yaml-task
id: 2
description: Write the program that measures the ways to get Fibonacci numbers and commit its output (evidence, no tests of its own by the spec)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/fib.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/fib.py && ruff format --check docs/superpowers/evidence/readme-ways/fib.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/fib.py, docs/superpowers/evidence/readme-ways/fib.txt]
depends_on: []
parallel_group: base
requirements: [R8]
```

TDD does not apply: the program is evidence and checks itself, as R8 says. `--quick` runs the checks and only the sizes that take under a second. The full run is done by the orchestrator on `claude` at a load below 4.0, and gives the committed `fib.txt`.

- Ways for one F(n): recursion (n = 20, 25, 30, 35), adding up and fast doubling (n = 10^3 to 10^6, fast doubling also 10^7), closed formula (first wrong n).
- Ways for all numbers: adding up, and fast doubling for each n from the start, at X = 3 and X = 4 written to a file, and at X = 3 as integers only.
- Median of three runs; once where a run takes over a minute. Peak memory where it differs.

### Task 3: The README of fib

```yaml-task
id: 3
description: Write fib/README.md in the new layout and take fib out of the set of old projects (a document, held by the checker of task 1)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 -m unittest tests.test_check_project_readmes tests.test_project_readmes
    exit_code: 0
  - cmd: python3 scripts/check_project_readmes.py fib
    exit_code: 0
max_retries: 3
files_touched: [fib/README.md, scripts/check_project_readmes.py, docs/superpowers/evidence/readme-review/fib.md]
depends_on: [1, 2]
requirements: [R4, R7, R9]
```

TDD does not apply to prose. The checker of task 1 is red for `fib` as soon as it leaves the set, and green when the README is done. The orchestrator drafts the teaching sections; the builder brings in the rest of the old README and lists its statements in the review report as kept, corrected or dropped.

### Task 4: ADR

```yaml-task
id: 4
description: Record the new README standard in ADR-0066 and name it in ADR-0054 (docs only)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'command grep -q "0066" docs/adr/README.md && command grep -q "0066" docs/adr/0054-project-readmes-follow-one-tested-standard.md'
    exit_code: 0
  - cmd: python3 -m unittest tests.test_project_readmes
    exit_code: 0
max_retries: 3
files_touched: [docs/adr/0066-teaching-readmes.md, docs/adr/0054-project-readmes-follow-one-tested-standard.md, docs/adr/README.md]
depends_on: [1]
requirements: [R10]
```

## Non-goal check

N1 to N4: CLEAR (independent reviewer, 2026-12-30). No change needed.
