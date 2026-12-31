# Teaching READMEs of perfect-numbers, amicable, collatz and sq: Implementation Plan

spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
scope: sums

> **Status: DONE** (math#403, merged 2026-12-31).

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development to implement this plan task-by-task.

**Goal:** four lessons with their references, each with its own story and its own measured comparison.

**Architecture:** Four small measuring programs come first, side by side. Then each README is split and retold; the orchestrator writes the opening, the bridges and the comparison, and a builder assembles and moves the rest. The checker's set changes last.

**Tech Stack:** Markdown, Python 3.14 (standard library), `ruff`, `pyright`.

## Global Constraints

- No change to what a program does, no new dependency, no new way in a program (N1 to N4).
- The model of a measuring program is `docs/superpowers/evidence/readme-ways/fib.py`; the models of a finished pair are `fib/`, `primepi/` and `e/`.
- Named theorems keep their names and numbers: the repository math-proofs may cite them.
- Every story, date and quotation has a source that was opened; a legend is called one or left out.
- `sq` stays the project with one sensible way (R3): its measured comparison supports that sentence, and the lesson shows how adding makes squares without a table of ways.
- Each lesson names its true level of mathematics. Long proofs are folded, after an example and the statement.
- The branch stands on `docs/teaching-readmes-primes`. Nothing is pushed before that one is merged and the operator has agreed.

## How the whole is verified

The checker exits 0 with the four projects out of `OLD_LAYOUT`; every measuring program passes its own checks on a quiet machine; all tests of the root pass; for each lesson one reviewer recomputes the claims, and a student and an editor read it.

## The ways

| Project | Ways | Opening |
| --- | --- | --- |
| perfect-numbers | add up the divisors of every number; Euclid's rule with division; Euclid's rule with the Lucas-Lehmer test | the postmark that announced a prime |
| amicable | the divisors of each number; one table of sums for all; Thabit's rule, which misses pairs | the pair that Fermat, Descartes and Euler had missed |
| collatz | walk every number down to 1; stop at a number that is already known | a month at Yale without a result |
| sq | ask every number whether it is a square; multiply each root by itself; add odd numbers | Babbage's machine that could only add |

---

### Task 1: Measure the ways of perfect-numbers

```yaml-task
id: 1
description: Write the measuring program of perfect-numbers (adding up all divisors, Euclid's rule with division, and with the Lucas-Lehmer test); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/perfect_numbers.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/perfect_numbers.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/perfect_numbers.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/perfect_numbers.py]
depends_on: []
parallel_group: measure
requirements: [R27]
```

### Task 2: Measure the ways of amicable

```yaml-task
id: 2
description: Write the measuring program of amicable (the divisors of each number, one table of sums, and Thabit's rule); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/amicable.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/amicable.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/amicable.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/amicable.py]
depends_on: []
parallel_group: measure
requirements: [R27]
```

### Task 3: Measure the ways of collatz

```yaml-task
id: 3
description: Write the measuring program of collatz (walking every number down to 1, and stopping at a known number); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/collatz.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/collatz.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/collatz.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/collatz.py]
depends_on: []
parallel_group: measure
requirements: [R27]
```

### Task 4: Measure the ways of sq

```yaml-task
id: 4
description: Write the measuring program of sq (asking every number, multiplying each root, and adding odd numbers); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/sq.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/sq.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/sq.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/sq.py]
depends_on: []
parallel_group: measure
requirements: [R27]
```

### Task 5: The lesson and the reference of perfect-numbers

```yaml-task
id: 5
description: Split and retell the README of perfect-numbers (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f perfect-numbers/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/perfect-numbers.md
    exit_code: 0
max_retries: 3
files_touched: [perfect-numbers/README.md, perfect-numbers/REFERENCE.md, perfect-numbers/CLAUDE.md, perfect-numbers/perfect-numbers-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/perfect-numbers.md]
depends_on: [1]
parallel_group: lessons
requirements: [R26]
```

### Task 6: The lesson and the reference of amicable

```yaml-task
id: 6
description: Split and retell the README of amicable (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f amicable/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/amicable.md
    exit_code: 0
max_retries: 3
files_touched: [amicable/README.md, amicable/REFERENCE.md, amicable/CLAUDE.md, amicable/amicable-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/amicable.md]
depends_on: [2]
parallel_group: lessons
requirements: [R26]
```

### Task 7: The lesson and the reference of collatz

```yaml-task
id: 7
description: Split and retell the README of collatz (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f collatz/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/collatz.md
    exit_code: 0
max_retries: 3
files_touched: [collatz/README.md, collatz/REFERENCE.md, collatz/CLAUDE.md, collatz/collatz-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/collatz.md]
depends_on: [3]
parallel_group: lessons
requirements: [R26]
```

### Task 8: The lesson and the reference of sq

```yaml-task
id: 8
description: Split and retell the README of sq (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f sq/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/sq.md
    exit_code: 0
max_retries: 3
files_touched: [sq/README.md, sq/REFERENCE.md, sq/CLAUDE.md, sq/sq-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/sq.md]
depends_on: [4]
parallel_group: lessons
requirements: [R26]
```

### Task 9: The checker holds the four to the new layout

```yaml-task
id: 9
description: Take perfect-numbers, amicable, collatz and sq out of the set of old layouts (one line of data, the rules have their tests)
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
depends_on: [5, 6, 7, 8]
requirements: [R26]
```

## Non-goal check

N1 to N4: CLEAR (a fresh reviewer, 2026-12-31). No change to the plan was needed.
