# Teaching READMEs of pi, e and factorial: Implementation Plan

spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
scope: pi-e-factorial

> **Status: DONE** (math#401, merged 2026-12-31).

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development to implement this plan task-by-task.

**Goal:** three lessons with their references, each with its own story and its own measured comparison.

**Architecture:** Three small measuring programs come first, side by side. Then each README is split and retold; the orchestrator writes the opening, the bridges and the comparison, and a builder assembles and moves the rest. The checker's set changes last.

**Tech Stack:** Markdown, Python 3.14 (standard library), `ruff`, `pyright`.

## Global Constraints

- No change to what a program does, no new dependency, no new way in a program (N1 to N4).
- The model of a measuring program is `docs/superpowers/evidence/readme-ways/fib.py`; the models of a finished pair are `fib/` and `primepi/`.
- Theorems 1 to 3 of `e` and the theorem of `factorial` keep their names and numbers: the repository math-proofs cites them.
- Every story, date and quotation has a source that was opened. The operator reads the opening of `pi` before any push, because it tells the operator's own beginning.
- Each lesson names its true level of mathematics.

## How the whole is verified

The checker exits 0 with the three projects out of `OLD_LAYOUT`; every measuring program passes its own checks on a quiet machine; all tests of the root pass; for each lesson one reviewer recomputes the claims, and a student and an editor read it.

## The ways

| Project | Ways | Opening |
| --- | --- | --- |
| pi | Leibniz's series; Machin's formula; Chudnovsky's series term by term; the same with binary splitting | the first program, and its 0.00 seconds |
| e | (1 + 1/n)^n; the series term by term; the series with binary splitting | the bank that adds interest more and more often |
| factorial | multiply in order; balanced products; prime swing | a pack of 52 cards |

---

### Task 1: Measure the ways of pi

```yaml-task
id: 1
description: Write the measuring program of pi (Leibniz, Machin, Chudnovsky term by term and with binary splitting); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/pi.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/pi.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/pi.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/pi.py]
depends_on: []
parallel_group: measure
requirements: [R23]
```

### Task 2: Measure the ways of e

```yaml-task
id: 2
description: Write the measuring program of e (the limit, the series term by term and with binary splitting); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/e.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/e.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/e.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/e.py]
depends_on: []
parallel_group: measure
requirements: [R23]
```

### Task 3: Measure the ways of factorial

```yaml-task
id: 3
description: Write the measuring program of factorial (multiplying in order, balanced products and prime swing); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/factorial.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/factorial.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/factorial.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/factorial.py]
depends_on: []
parallel_group: measure
requirements: [R23]
```

### Task 4: The lesson and the reference of pi

```yaml-task
id: 4
description: Split and retell the README of pi (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f pi/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/pi.md
    exit_code: 0
max_retries: 3
files_touched: [pi/README.md, pi/REFERENCE.md, pi/CLAUDE.md, docs/superpowers/evidence/readme-review/pi.md]
depends_on: [1]
parallel_group: lessons
requirements: [R22]
```

### Task 5: The lesson and the reference of e

```yaml-task
id: 5
description: Split and retell the README of e (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f e/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/e.md
    exit_code: 0
max_retries: 3
files_touched: [e/README.md, e/REFERENCE.md, e/CLAUDE.md, docs/superpowers/evidence/readme-review/e.md]
depends_on: [2]
parallel_group: lessons
requirements: [R22]
```

### Task 6: The lesson and the reference of factorial

```yaml-task
id: 6
description: Split and retell the README of factorial (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f factorial/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/factorial.md
    exit_code: 0
max_retries: 3
files_touched: [factorial/README.md, factorial/REFERENCE.md, factorial/CLAUDE.md, docs/superpowers/evidence/readme-review/factorial.md]
depends_on: [3]
parallel_group: lessons
requirements: [R22]
```

### Task 7: The checker holds the three to the new layout

```yaml-task
id: 7
description: Take pi, e and factorial out of the set of old layouts (one line of data, the rules have their tests)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 scripts/check_project_readmes.py
    exit_code: 0
  - cmd: python3 -m unittest tests.test_check_project_readmes tests.test_project_readmes
    exit_code: 0
max_retries: 3
files_touched: [scripts/check_project_readmes.py]
depends_on: [4, 5, 6]
requirements: [R22]
```

## Non-goal check

N1 to N4: CLEAR (a fresh reviewer, 2026-12-31). No change to the plan was needed.
