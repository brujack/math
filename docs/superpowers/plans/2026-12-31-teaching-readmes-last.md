# Teaching READMEs of triangle, descartes, clique and zeta: Implementation Plan

spec: docs/superpowers/specs/2026-12-30-teaching-readmes-design.md
scope: last

> **Status: DONE** (math#404, merged 2026-12-31).

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development to implement this plan task-by-task.

**Goal:** four lessons with their references, each with its own story and its own measured comparison.

**Architecture:** Four small measuring programs come first, side by side. Then each README is split and retold; the orchestrator writes the opening, the bridges and the comparison, and a builder assembles and moves the rest. The checker loses the old layout last.

**Tech Stack:** Markdown, Python 3.14 (standard library), `ruff`, `pyright`.

## Global Constraints

- No change to what a program does, no new dependency, no new way in a program (N1 to N4).
- The model of a measuring program is `docs/superpowers/evidence/readme-ways/fib.py`; the models of a finished pair are `fib/`, `primepi/` and `e/`.
- Named theorems keep their names and numbers: the repository math-proofs may cite them.
- Every story, date and quotation has a source that was opened; a legend is called one or left out.
- The checker loses the old layout only after the four lessons stand; its remaining tests stay as strict as before.
- Each lesson names its true level of mathematics. Long proofs are folded, after an example and the statement.
- The branch stands on `docs/teaching-readmes-sums`. Nothing is pushed before that one is merged and the operator has agreed.

## How the whole is verified

The checker exits 0 for all 17 projects and no longer knows an old layout; every measuring program passes its own checks on a quiet machine; all tests of the root pass; for each lesson one reviewer recomputes the claims, and a student and an editor read it.

## The ways

| Project | Ways | Opening |
| --- | --- | --- |
| triangle | law of cosines; half-angle formulas in Kahan's form | the mountain measured from more than a hundred miles away |
| descartes | solve the theorem for every three touching circles and remove the doubles; walk the tree of reflections | a princess, a philosopher and three circles |
| clique | every group; Bron-Kerbosch; branch and bound with colours | tiles that became a game with dice |
| zeta | Euler-Maclaurin; Riemann-Siegel | Turing's night at the computer in Manchester |

---

### Task 1: Measure the ways of triangle

```yaml-task
id: 1
description: Write the measuring program of triangle (the law of cosines, and the half-angle formulas in Kahan's form); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/triangle.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/triangle.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/triangle.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/triangle.py]
depends_on: []
parallel_group: measure
requirements: [R29]
```

### Task 2: Measure the ways of descartes

```yaml-task
id: 2
description: Write the measuring program of descartes (solving the theorem for every three touching circles, and walking the tree of reflections); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/descartes.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/descartes.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/descartes.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/descartes.py]
depends_on: []
parallel_group: measure
requirements: [R29]
```

### Task 3: Measure the ways of clique

```yaml-task
id: 3
description: Write the measuring program of clique (every group, Bron-Kerbosch, and branch and bound with colours); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/clique.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/clique.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/clique.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/clique.py]
depends_on: []
parallel_group: measure
requirements: [R29]
```

### Task 4: Measure the ways of zeta

```yaml-task
id: 4
description: Write the measuring program of zeta (Euler-Maclaurin, and Riemann-Siegel); it checks itself and has no tests, by the spec
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: python3 docs/superpowers/evidence/readme-ways/zeta.py --quick
    exit_code: 0
  - cmd: ruff check docs/superpowers/evidence/readme-ways/zeta.py
    exit_code: 0
  - cmd: pyright docs/superpowers/evidence/readme-ways/zeta.py
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-ways/zeta.py]
depends_on: []
parallel_group: measure
requirements: [R29]
```

### Task 5: The lesson and the reference of triangle

```yaml-task
id: 5
description: Split and retell the README of triangle (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f triangle/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/triangle.md
    exit_code: 0
max_retries: 3
files_touched: [triangle/README.md, triangle/REFERENCE.md, triangle/CLAUDE.md, docs/superpowers/evidence/readme-review/triangle.md]
depends_on: [1]
parallel_group: lessons
requirements: [R28]
```

### Task 6: The lesson and the reference of descartes

```yaml-task
id: 6
description: Split and retell the README of descartes (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f descartes/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/descartes.md
    exit_code: 0
max_retries: 3
files_touched: [descartes/README.md, descartes/REFERENCE.md, descartes/CLAUDE.md, descartes/descartes-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/descartes.md]
depends_on: [2]
parallel_group: lessons
requirements: [R28]
```

### Task 7: The lesson and the reference of clique

```yaml-task
id: 7
description: Split and retell the README of clique (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f clique/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/clique.md
    exit_code: 0
max_retries: 3
files_touched: [clique/README.md, clique/REFERENCE.md, clique/CLAUDE.md, clique/clique-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/clique.md]
depends_on: [3]
parallel_group: lessons
requirements: [R28]
```

### Task 8: The lesson and the reference of zeta

```yaml-task
id: 8
description: Split and retell the README of zeta (documentation; the orchestrator writes the opening, the bridges and the comparison)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: test -f zeta/REFERENCE.md
    exit_code: 0
  - cmd: test -f docs/superpowers/evidence/readme-review/zeta.md
    exit_code: 0
max_retries: 3
files_touched: [zeta/README.md, zeta/REFERENCE.md, zeta/CLAUDE.md, zeta/zeta-rs/CLAUDE.md, docs/superpowers/evidence/readme-review/zeta.md]
depends_on: [4]
parallel_group: lessons
requirements: [R28]
```

### Task 9: The checker forgets the old layout

```yaml-task
id: 9
description: Delete the set of old layouts, the old headings and all code and tests that serve only them; the rules of the new layout keep every test
role: executor
model: sonnet
tdd: required
acceptance:
  - cmd: python3 scripts/check_project_readmes.py
    exit_code: 0
  - cmd: python3 -m unittest tests.test_check_project_readmes tests.test_project_readmes
    exit_code: 0
  - cmd: make lint
    exit_code: 0
max_retries: 3
files_touched: [scripts/check_project_readmes.py, tests/test_check_project_readmes.py, tests/test_project_readmes.py, docs/adr/0066-teaching-readmes.md]
depends_on: [5, 6, 7, 8]
requirements: [R30]
```

## Non-goal check

N1 to N4: CLEAR (a fresh reviewer, 2026-12-31). No change to the plan was needed.
