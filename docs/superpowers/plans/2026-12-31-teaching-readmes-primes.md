# Teaching READMEs of prime, twin-primes, goldbach and pfactor: Implementation Plan

spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
scope: primes

> **Status: DONE** (math#402, merged 2026-12-31).

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development to implement this plan task-by-task.

**Goal:** four lessons with their references, each with its own story and its own measured comparison.

**Architecture:** Four small measuring programs come first, side by side. Then each README is split and retold; the orchestrator writes the opening, the bridges and the comparison, and a builder assembles and moves the rest. The checker's set changes last.

**Tech Stack:** Markdown, Python 3.14 (standard library), `ruff`, `pyright`.

## Global Constraints

- No change to what a program does, no new dependency, no new way in a program (N1 to N4).
- The model of a measuring program is `docs/superpowers/evidence/readme-ways/fib.py`; the models of a finished pair are `fib/`, `primepi/` and `e/`.
- Named theorems keep their names and numbers: the repository math-proofs may cite them.
- Every story, date and quotation has a source that was opened; a legend is called one or left out.
- Each lesson names its true level of mathematics. Long proofs are folded, after an example and the statement.
- The branch stands on `docs/teaching-readmes-pi-e-factorial`. Nothing is pushed before that one is merged and the operator has agreed.

## How the whole is verified

The checker exits 0 with the four projects out of `OLD_LAYOUT`; every measuring program passes its own checks on a quiet machine; all tests of the root pass; for each lesson one reviewer recomputes the claims, and a student and an editor read it.

## The ways

| Project | Ways | Opening |
| --- | --- | --- |
| prime | trial division; the sieve; the sieve in segments | a table of factors made by hand over many years |
| twin-primes | test each pair by division; sieve and scan | the sum of twin primes that showed the error of the Pentium |
| goldbach | test each pair by division; look both numbers up in a sieve | Goldbach's two guesses, of which one is false |
| pfactor | trial division; Pollard's rho; elliptic curves; all three in turn | Cole's factors of 2^67 - 1 |

---

### Task 1: Measure the ways of prime

```yaml-task
id: 1
description: Write the measuring program of prime (trial division, the sieve, and the sieve in segments); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/prime.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/prime.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/prime.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/prime.py]
depends_on: []
parallel_group: measure
requirements: [R25]
```

### Task 2: Measure the ways of twin-primes

```yaml-task
id: 2
description: Write the measuring program of twin-primes (testing each pair by division, and sieving and scanning); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/twin_primes.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/twin_primes.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/twin_primes.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/twin_primes.py]
depends_on: []
parallel_group: measure
requirements: [R25]
```

### Task 3: Measure the ways of goldbach

```yaml-task
id: 3
description: Write the measuring program of goldbach (testing each pair by division, and looking both numbers up in a sieve); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/goldbach.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/goldbach.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/goldbach.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/goldbach.py]
depends_on: []
parallel_group: measure
requirements: [R25]
```

### Task 4: Measure the ways of pfactor

```yaml-task
id: 4
description: Write the measuring program of pfactor (trial division, Pollard's rho, elliptic curves, and all three in turn); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/pfactor.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/pfactor.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/pfactor.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/pfactor.py]
depends_on: []
parallel_group: measure
requirements: [R25]
```

### Task 5: The lesson and the reference of prime

```yaml-task
id: 5
description: Split and retell the README of prime (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f prime/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/prime.md
    exit_code: 0
max_retries: 3
files_touched: [prime/README.md, prime/REFERENCE.md, prime/prime-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/prime.md]
depends_on: [1]
parallel_group: lessons
requirements: [R24]
```

### Task 6: The lesson and the reference of twin-primes

```yaml-task
id: 6
description: Split and retell the README of twin-primes (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f twin-primes/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/twin-primes.md
    exit_code: 0
max_retries: 3
files_touched: [twin-primes/README.md, twin-primes/REFERENCE.md, twin-primes/twin-primes-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/twin-primes.md]
depends_on: [2]
parallel_group: lessons
requirements: [R24]
```

### Task 7: The lesson and the reference of goldbach

```yaml-task
id: 7
description: Split and retell the README of goldbach (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f goldbach/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/goldbach.md
    exit_code: 0
max_retries: 3
files_touched: [goldbach/README.md, goldbach/REFERENCE.md, goldbach/goldbach-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/goldbach.md]
depends_on: [3]
parallel_group: lessons
requirements: [R24]
```

### Task 8: The lesson and the reference of pfactor

```yaml-task
id: 8
description: Split and retell the README of pfactor (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f pfactor/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/pfactor.md
    exit_code: 0
max_retries: 3
files_touched: [pfactor/README.md, pfactor/REFERENCE.md, pfactor/CLAUDE.md, pfactor/pfactor-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/pfactor.md]
depends_on: [4]
parallel_group: lessons
requirements: [R24]
```

### Task 9: The checker holds the four to the new layout

```yaml-task
id: 9
description: Take prime, twin-primes, goldbach and pfactor out of the set of old layouts (one line of data, the rules have their tests)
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
requirements: [R24]
```

## Non-goal check

N1 to N4: CLEAR (a fresh reviewer, 2026-12-31). No change to the plan was needed.
