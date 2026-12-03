# Project README Standard Implementation Plan

> **Status: DONE** (math#293, merged 2026-12-03 as 937b744)

spec: docs/superpowers/specs/2026-12-02-project-readme-standard-design.md

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Every one of math's 15 project READMEs follows the approved nine-section standard, explains its mathematics and maps it to the code, carries measured performance, and a test keeps it that way.

**Architecture:** A small stdlib checker (`scripts/check_project_readmes.py`) holds every structural check and is unit-tested on fixtures; each README task gates on `check_project_readmes.py <project>`. A one-off `measure.sh` produces committed evidence before any README is written. The tree-level test `tests/test_project_readmes.py` wraps the checker and is the branch's last commit (spec Execution shape, F1.9).

**Tech Stack:** Python 3 stdlib (`ast`, `re`, `unittest`), bash, GNU `time`, `systemd-run --user`, bats.

## Global Constraints

- Every project README's `##` headings are exactly, in order: `## What it computes`, `## Quick start`, `## The mathematics`, `## Algorithm`, `## Usage`, `## Performance`, `## Correctness`, `## Build and test`, `## References`; `###` is free; an empty section holds `Not applicable: <reason>`.
- No change to any program's code, flags, output or exit codes (N1). Sub-project `CLAUDE.md` changes only at the README-layout lines N2 names.
- Measurements: one at a time, `${HOME}/.cache/math-readme-measure/<project>/`, `systemd-run --user --scope --unit=<name> -p MemoryMax=64G -p MemorySwapMax=0 timeout 600`, load below 4.0 at start; no zeta run past 10 minutes (N4).
- Evidence records PID and `comm` only, never a command line.
- `tests/test_project_readmes.py` is committed last; earlier pushes must not contain it.
- The root suite runs longer than the 600 s tool cap (unittest 308 s locally, CI `scripts` job 7m40s): no task gate runs `make test`; the orchestrator runs it once after Task 36 and once before push.

## Verification (session level)

- `python3 -m unittest tests.test_project_readmes` → `OK`, and `python3 scripts/check_project_readmes.py` (all projects plus root) → exit 0.
- Same test against `origin/master`'s READMEs (copy the test and checker into a scratch clone at `origin/master`) → fails naming `e/README.md` missing and heading mismatches (V4 red).
- Seeded defects, each making the test fail: delete a README; swap two `##` headings; break a relative link; rename a cited symbol; blank a math-to-code cell; cite `descartes-rs/src/lib.rs:walk` (V4).
- `make test` green; PR CI green.
- `docs/superpowers/evidence/readme-review/<project>.md` exists for all 15 with every finding resolved (V5).

---

## README task template (Tasks 4–18)

Read first: the spec's components 1–3 and 5, `<p>/README.md` today, `<p>/CLAUDE.md` (and `<p>/<p>-rs/CLAUDE.md`), the program source, and the project's evidence file. Keep accurate existing material; move it under the nine headings (`###` under any `##`).

- H1, then badges (CI then coverage per implementation, same URLs as the root README), one-paragraph summary, link `../README.md`.
- `## Quick start`: ≤3 commands per implementation; run each from a scratch dir and paste real output; `...` for trimmed and run-varying lines (timings).
- `## The mathematics`: define every symbol before use; state each theorem/identity with a proof sketch or cited proof; one hand-checkable worked example; what is proven vs conjectured, each with a citation; the `### Precision` subsection named in the task.
- `## Algorithm`: method, time and memory complexity, why Python and Rust differ; `### From math to code` table with columns `Step | Mathematics | Python | Rust` (drop a column the project lacks), one row per formula/identity/step of `## The mathematics`, each cell one `` `path:symbol` `` (path relative to the project dir) or `—`; then prose on every departure from the textbook form.
- `## Usage`: every argument, flag, exit code, output file, matching the program's own usage text and the root README's Python CLI contract.
- `## Performance`: table from the evidence file only; caption names `claude` (Threadripper 3960X), date, load at start, command template; memory column is anon peak; stop reasons verbatim (`> 10 min`, `> 64 GB`, `skipped: projected …`, `unmeasured (5 voided runs)`); practical limits stated.
- `## Correctness`: known values compared against (OEIS/literature, cited), the tests, links to the root README's Coverage and Mutation sections — never a copied figure.
- `## Build and test`: `install_deps.sh`, targets beyond the root Quick Reference (link it).
- `## References`: each entry with OEIS A-number, DOI, arXiv id or ISBN.
- Any observed behaviour that contradicts the usage text or the CLI contract: document it as observed and list it under **R10 defects** in your report (Task 36 files the Backlog rows). Do not change code (N1).
- Never commit `tests/test_project_readmes.py`; never edit another project's files.

## V5 review template (Tasks 19–33)

Reviewer did not write the README. Read `<p>/README.md` beside the code and write `docs/superpowers/evidence/readme-review/<p>.md`:
- each formula and statement in `## The mathematics` checked correct; every formula/identity/step has a math-to-code row; each row names the item that computes that step;
- re-run every `## Quick start` command and compare to the excerpt (V1);
- open each citation in `## The mathematics` and `## Correctness` and confirm it supports the claim (V3);
- list findings as `F<n>: <section> — <problem> — <evidence>`; last line `Verdict: PASS` or `Verdict: FINDINGS`.
The orchestrator re-dispatches the README task with the findings and re-runs this review until `Verdict: PASS`.


### Task 1: Checker library and its unit tests

```yaml-task
id: 1
description: scripts/check_project_readmes.py implementing every R8 check, unit-tested on synthetic fixtures
model: sonnet
tdd: required
acceptance:
  - cmd: 'python3 -m unittest tests.test_check_project_readmes -v'
    exit_code: 0
  - cmd: 'ruff check scripts/check_project_readmes.py tests/test_check_project_readmes.py'
    exit_code: 0
  - cmd: 'ruff format --check scripts/check_project_readmes.py tests/test_check_project_readmes.py'
    exit_code: 0
  - cmd: 'pyright scripts/check_project_readmes.py tests/test_check_project_readmes.py'
    exit_code: 0
  - cmd: 'bash -c "python3 scripts/check_project_readmes.py e; test $? -eq 1"'
    exit_code: 0
  - cmd: 'bash -c "python3 scripts/check_project_readmes.py pi; test $? -eq 1"'
    exit_code: 0
max_retries: 3
files_touched: [scripts/check_project_readmes.py, tests/test_check_project_readmes.py]
depends_on: []
requirements: [R8]
```

**Files:** create `scripts/check_project_readmes.py`, `tests/test_check_project_readmes.py`.

**Interfaces — Produces:**
- `PROJECTS: tuple[str, ...]` — the 15 directories, literal.
- `derived_projects(root: Path) -> set[str]` — stems of `.github/workflows/*-py.yml` / `*-rs.yml`, excluding `release-*`, suffix removed.
- `check_project(root: Path, project: str) -> list[str]` — every per-project failure message (empty = pass).
- `check_root(root: Path) -> list[str]` — project-set equality, root link set, root links resolving.
- CLI: `check_project_readmes.py [project ...]` prints one failure per line and exits 1 on any, 0 on none; no argument checks the root and all 15. Unknown project → exit 2.

**Checks (spec R8 verbatim, one function each, each with a passing and a failing fixture test):**
1. README exists. 2. `##` headings outside fences equal the nine (Global Constraints). 3. Relative links in the README (and `descartes/descartes-rs/README.md`) resolve inside the repo; only the root README's `../../issues…`/`../../pulls…` links are skipped; any other link leaving the repo fails; table-cell links included. 4. Project README links `../README.md`. 5. Before the first `##`: a CI badge image `https://github.com/brujack/math/actions/workflows/<p>-<py|rs>.yml/badge.svg?event=pull_request` and a coverage badge image `https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/brujack/math/coverage-data/<p>/<python|rust>.json` for each implementation the project's workflows show. 6. `## Performance` has a line containing `claude`. 7. Every entry under `## References` has an OEIS id (`A\d{6}`), DOI (`10.\d{4,}/`), arXiv id or ISBN. 8. `### Precision` under `## The mathematics` for pi, e, zeta, fib, factorial, triangle, descartes. 9. `### From math to code` table: each `Python`/`Rust` cell is `—` or exactly one `` `path:symbol` ``; blank fails; each such column has ≥1 span; path exists under the project dir. 10. `.py` symbol: found by `ast` as module/class-level `def`/`async def`/`class` or module-level assignment target. 11. `.rs` symbol: a line matching `^\s*(pub(\([^)]*\))?\s+)?(const\s+|async\s+|unsafe\s+)*(fn|struct|enum|trait|type|const|static)\s+<sym>\b` outside `#[cfg(test)]` modules and not under a contiguous `#[cfg(test)]` attribute; `Type::method` must be a `fn method` inside the brace-delimited body of an `impl` whose self type is `Type` (`impl Type`, `impl<…> Type<…>`, `impl Trait for Type`).

**Test cases must include** (real-tree shapes, as fixture text): `fn bs` vs a renamed `fn bs_par` (must fail); `fn walk` under `#[cfg(test)]` (fail); a helper `fn contains` inside `mod tests` cited as `Interval::contains` (fail); `Interval::add` in `impl Interval` (pass); `IntervalError::sqrt` where `sqrt` is in `impl Interval` (fail); a docstring line `Seed: x = 1` cited as `Seed` (fail); module constant `_CHU_A = 13591409` (pass); a blank cell (fail); a root link `../../issues?q=x` (skipped) and `../../README.md` in a project README (fail). Keep every function under ruff C901 complexity (maintainability gate).

**Steps:** - [ ] write failing tests per check - [ ] implement minimal - [ ] gates green - [ ] commit (`caveman:caveman-commit`).

### Task 2: Measurement procedure

```yaml-task
id: 2
description: Write docs/superpowers/evidence/readme-performance/measure.sh, the one-off serial ladder with watcher and evidence capture (docs evidence, not a harness, so tdd not-applicable; proved by dry runs)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'bash -n docs/superpowers/evidence/readme-performance/measure.sh'
    exit_code: 0
  - cmd: 'shellcheck --severity=warning docs/superpowers/evidence/readme-performance/measure.sh'
    exit_code: 0
  - cmd: 'bash docs/superpowers/evidence/readme-performance/measure.sh --dry-run sq'
    exit_code: 0
    stdout_match: 'sq.*N=1'
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-performance/measure.sh]
depends_on: [1]
requirements: [R16]
```

**Behaviour (spec component 5, verbatim rules):**
- `measure.sh [--dry-run] <project>...` (no project = all 15, in the order of `PROJECTS`). `--dry-run` prints the planned ladder per implementation and runs nothing.
- Per implementation, a ladder table at the top of the script, each row citing where its bound comes from (argparse `choices`/`metavar`, Rust range check `file:line`). Exponent CLIs: every valid N upward. Count CLIs (pi, e digits; factorial n): 10, 100, 1000, …. clique: `--random 10`, `100`, `1000`, `4096`. triangle and `descartes --solve`: a named fixed input set.
- Each run: wait until 1-min load < 4.0; fresh `${HOME}/.cache/math-readme-measure/<project>/`; `systemd-run --user --scope --unit=mrm-<project>-<impl>-<size>-<n> -p MemoryMax=64G -p MemorySwapMax=0 timeout 600 /usr/bin/time -v <command>`; a background sampler reads `anon` from the scope's `memory.stat` (path from `/proc/<pid>/cgroup`) each second and keeps the max; a watcher every 10 s lists processes whose `ps -o sid=` differs from its own and whose `comm` is `cargo`, `cargo-nextest`, `cargo-mutants`, `bats` or `pytest`, or that are `python3` with `-m unittest|pytest|cosmic_ray` in their args → void (record PID and comm only).
- Voids: repeat; after 3 consecutive wait 600 s; after 5 the ladder stops with `unmeasured (5 voided runs)`.
- Stop the ladder at: exit 124 (`> 10 min`); exit 137 with journal `Failed with result 'oom-kill'` for the unit (`> 64 GB`); max valid size; projected output (last growth factor) > 50 GB (`skipped: projected <size>`). Runs < 60 s repeat 3×, median reported.
- zeta: stop at the 10-minute cut-off; never run above it (N4).
- Append per run to `docs/superpowers/evidence/readme-performance/<project>.txt`: date, load at start, command, exit, `time -v` output, anon peak, output bytes, watcher result. Delete the output after recording.
- Rust: `make -C <p>/<p>-rs <p>` before the ladder, never during a run. Python: the main checkout's `.venv` must be active.

### Task 3: Run the measurements and commit the evidence

```yaml-task
id: 3
description: Orchestrator runs measure.sh for all 15 detached; this task verifies and commits the 15 evidence files (evidence data, tdd not-applicable)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'bash -c "for p in amicable clique collatz descartes e factorial fib goldbach perfect-numbers pi prime sq triangle twin-primes zeta; do test -s docs/superpowers/evidence/readme-performance/$p.txt || exit 1; done"'
    exit_code: 0
  - cmd: 'bash -c "! grep -rlE \"python3 -m|bats --|cargo [a-z]+ \" docs/superpowers/evidence/readme-performance/*.txt"'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-performance/]
depends_on: [2]
requirements: [R16]
```

**Orchestrator step before dispatch (not a subagent):** build every crate (`make -C <p>/<p>-rs <p>` for the 14), then run detached so it survives tool timeouts and runs alone:
`systemd-run --user --unit=math-readme-measure --working-directory=<worktree> bash -c '. <main>/.venv/bin/activate && bash docs/superpowers/evidence/readme-performance/measure.sh'`.
No other task runs while it is active (`systemctl --user is-active math-readme-measure`). Expected 8–10 h.

**This task:** after it exits, check each evidence file has a row per ladder size with an outcome, that no command line of another process appears (second gate), and commit the 15 files. Report per project: sizes measured, the stop reason, any `unmeasured` rows.

### Task 4: README: amicable

```yaml-task
id: 4
description: Rewrite amicable/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py amicable'
    exit_code: 0
max_retries: 3
files_touched: [amicable/README.md]
depends_on: [1, 3]
parallel_group: readme-a
requirements: [R1, R2, R3, R4, R6, R11]
```

**Project:** `amicable` (py+rs). 
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/amicable.txt`.

### Task 5: README: clique

```yaml-task
id: 5
description: Rewrite clique/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py clique'
    exit_code: 0
max_retries: 3
files_touched: [clique/README.md]
depends_on: [1, 3]
parallel_group: readme-a
requirements: [R1, R2, R3, R4, R6, R11]
```

**Project:** `clique` (rs). 
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/clique.txt`.

### Task 6: README: collatz

```yaml-task
id: 6
description: Rewrite collatz/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py collatz'
    exit_code: 0
max_retries: 3
files_touched: [collatz/README.md]
depends_on: [1, 3]
parallel_group: readme-a
requirements: [R1, R2, R3, R4, R6, R11]
```

**Project:** `collatz` (py+rs). 
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/collatz.txt`.

### Task 7: README: descartes

```yaml-task
id: 7
description: Rewrite descartes/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py descartes'
    exit_code: 0
max_retries: 3
files_touched: [descartes/README.md, descartes/descartes-rs/README.md]
depends_on: [1, 3]
parallel_group: readme-a
requirements: [R1, R2, R3, R4, R6, R11, R7, R12]
```

**Project:** `descartes` (py+rs). `### Precision`: IEEE 754 binary64 and the printed precision. Merge `descartes-rs/README.md` into `descartes/README.md`; reduce the nested file to an H1 and one sentence linking `../README.md` (R7).
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/descartes.txt`.

### Task 8: README: e

```yaml-task
id: 8
description: Rewrite e/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py e'
    exit_code: 0
max_retries: 3
files_touched: [e/README.md, e/CLAUDE.md]
depends_on: [1, 3]
parallel_group: readme-a
requirements: [R1, R2, R3, R4, R6, R11, R12]
```

**Project:** `e` (py+rs). `### Precision`: working precision, guard digits, truncation-error bound. Update the two README-layout lines of `e/CLAUDE.md` (N2: Makefile bullet list, Testing coverage table) to point at the new sections; change nothing else in that file.
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/e.txt`.

### Task 9: README: factorial

```yaml-task
id: 9
description: Rewrite factorial/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py factorial'
    exit_code: 0
max_retries: 3
files_touched: [factorial/README.md]
depends_on: [1, 3]
parallel_group: readme-b
requirements: [R1, R2, R3, R4, R6, R11, R12]
```

**Project:** `factorial` (py+rs). `### Precision`: exact integer arithmetic, no rounding error.
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/factorial.txt`.

### Task 10: README: fib

```yaml-task
id: 10
description: Rewrite fib/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py fib'
    exit_code: 0
max_retries: 3
files_touched: [fib/README.md]
depends_on: [1, 3]
parallel_group: readme-b
requirements: [R1, R2, R3, R4, R6, R11, R12]
```

**Project:** `fib` (py+rs). `### Precision`: exact integer arithmetic, no rounding error.
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/fib.txt`.

### Task 11: README: goldbach

```yaml-task
id: 11
description: Rewrite goldbach/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py goldbach'
    exit_code: 0
max_retries: 3
files_touched: [goldbach/README.md]
depends_on: [1, 3]
parallel_group: readme-b
requirements: [R1, R2, R3, R4, R6, R11]
```

**Project:** `goldbach` (rs). 
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/goldbach.txt`.

### Task 12: README: perfect-numbers

```yaml-task
id: 12
description: Rewrite perfect-numbers/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py perfect-numbers'
    exit_code: 0
max_retries: 3
files_touched: [perfect-numbers/README.md]
depends_on: [1, 3]
parallel_group: readme-b
requirements: [R1, R2, R3, R4, R6, R11]
```

**Project:** `perfect-numbers` (py+rs). 
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/perfect-numbers.txt`.

### Task 13: README: pi

```yaml-task
id: 13
description: Rewrite pi/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py pi'
    exit_code: 0
max_retries: 3
files_touched: [pi/README.md, pi/CLAUDE.md]
depends_on: [1, 3]
parallel_group: readme-b
requirements: [R1, R2, R3, R4, R6, R11, R12]
```

**Project:** `pi` (py+rs). `### Precision`: working precision, guard digits, truncation-error bound. Update the two README-layout lines of `pi/CLAUDE.md` (N2: Makefile bullet list, Testing coverage table) to point at the new sections; change nothing else in that file.
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/pi.txt`.

### Task 14: README: prime

```yaml-task
id: 14
description: Rewrite prime/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py prime'
    exit_code: 0
max_retries: 3
files_touched: [prime/README.md, prime/prime-rs/CLAUDE.md]
depends_on: [1, 3]
parallel_group: readme-c
requirements: [R1, R2, R3, R4, R6, R11]
```

**Project:** `prime` (rs).  Update the two README-layout lines of `prime/prime-rs/CLAUDE.md` (N2: Makefile bullet list, Testing coverage table) to point at the new sections; change nothing else in that file.
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/prime.txt`.

### Task 15: README: sq

```yaml-task
id: 15
description: Rewrite sq/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py sq'
    exit_code: 0
max_retries: 3
files_touched: [sq/README.md]
depends_on: [1, 3]
parallel_group: readme-c
requirements: [R1, R2, R3, R4, R6, R11]
```

**Project:** `sq` (py+rs). 
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/sq.txt`.

### Task 16: README: triangle

```yaml-task
id: 16
description: Rewrite triangle/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py triangle'
    exit_code: 0
max_retries: 3
files_touched: [triangle/README.md]
depends_on: [1, 3]
parallel_group: readme-c
requirements: [R1, R2, R3, R4, R6, R11, R12]
```

**Project:** `triangle` (py). `### Precision`: IEEE 754 binary64 and the printed precision.
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/triangle.txt`.

### Task 17: README: twin-primes

```yaml-task
id: 17
description: Rewrite twin-primes/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py twin-primes'
    exit_code: 0
max_retries: 3
files_touched: [twin-primes/README.md]
depends_on: [1, 3]
parallel_group: readme-c
requirements: [R1, R2, R3, R4, R6, R11]
```

**Project:** `twin-primes` (rs). 
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/twin-primes.txt`.

### Task 18: README: zeta

```yaml-task
id: 18
description: Rewrite zeta/README.md to the nine-section standard with math-to-code table and measured performance (docs, tdd not-applicable; gated by the checker)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 scripts/check_project_readmes.py zeta'
    exit_code: 0
max_retries: 3
files_touched: [zeta/README.md, zeta/CLAUDE.md]
depends_on: [1, 3]
parallel_group: readme-c
requirements: [R1, R2, R3, R4, R6, R11, R5, R12]
```

**Project:** `zeta` (rs). `### Precision`: precision schedule (`MIN_PRECISION_CAP` 64 to `MAX_PRECISION_CAP` 512 bits, `zeta-rs/src/config.rs`) and directed rounding of interval enclosures; rows above 10 min cited from the results-page runs with their date. Update `zeta/CLAUDE.md` line 7's README section name to `### Results page` under its new `##`; change nothing else there.
Follow **README task template** below. Evidence: `docs/superpowers/evidence/readme-performance/zeta.txt`.

### Task 19: V5 review: amicable

```yaml-task
id: 19
description: Opus correctness review of amicable/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/amicable.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/amicable.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/amicable.md]
depends_on: [4]
parallel_group: review-a
```

**Project:** `amicable`. Follow **V5 review template** below.

### Task 20: V5 review: clique

```yaml-task
id: 20
description: Opus correctness review of clique/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/clique.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/clique.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/clique.md]
depends_on: [5]
parallel_group: review-a
```

**Project:** `clique`. Follow **V5 review template** below.

### Task 21: V5 review: collatz

```yaml-task
id: 21
description: Opus correctness review of collatz/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/collatz.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/collatz.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/collatz.md]
depends_on: [6]
parallel_group: review-a
```

**Project:** `collatz`. Follow **V5 review template** below.

### Task 22: V5 review: descartes

```yaml-task
id: 22
description: Opus correctness review of descartes/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/descartes.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/descartes.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/descartes.md]
depends_on: [7]
parallel_group: review-a
```

**Project:** `descartes`. Follow **V5 review template** below.

### Task 23: V5 review: e

```yaml-task
id: 23
description: Opus correctness review of e/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/e.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/e.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/e.md]
depends_on: [8]
parallel_group: review-a
```

**Project:** `e`. Follow **V5 review template** below.

### Task 24: V5 review: factorial

```yaml-task
id: 24
description: Opus correctness review of factorial/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/factorial.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/factorial.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/factorial.md]
depends_on: [9]
parallel_group: review-b
```

**Project:** `factorial`. Follow **V5 review template** below.

### Task 25: V5 review: fib

```yaml-task
id: 25
description: Opus correctness review of fib/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/fib.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/fib.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/fib.md]
depends_on: [10]
parallel_group: review-b
```

**Project:** `fib`. Follow **V5 review template** below.

### Task 26: V5 review: goldbach

```yaml-task
id: 26
description: Opus correctness review of goldbach/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/goldbach.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/goldbach.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/goldbach.md]
depends_on: [11]
parallel_group: review-b
```

**Project:** `goldbach`. Follow **V5 review template** below.

### Task 27: V5 review: perfect-numbers

```yaml-task
id: 27
description: Opus correctness review of perfect-numbers/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/perfect-numbers.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/perfect-numbers.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/perfect-numbers.md]
depends_on: [12]
parallel_group: review-b
```

**Project:** `perfect-numbers`. Follow **V5 review template** below.

### Task 28: V5 review: pi

```yaml-task
id: 28
description: Opus correctness review of pi/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/pi.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/pi.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/pi.md]
depends_on: [13]
parallel_group: review-b
```

**Project:** `pi`. Follow **V5 review template** below.

### Task 29: V5 review: prime

```yaml-task
id: 29
description: Opus correctness review of prime/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/prime.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/prime.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/prime.md]
depends_on: [14]
parallel_group: review-c
```

**Project:** `prime`. Follow **V5 review template** below.

### Task 30: V5 review: sq

```yaml-task
id: 30
description: Opus correctness review of sq/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/sq.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/sq.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/sq.md]
depends_on: [15]
parallel_group: review-c
```

**Project:** `sq`. Follow **V5 review template** below.

### Task 31: V5 review: triangle

```yaml-task
id: 31
description: Opus correctness review of triangle/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/triangle.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/triangle.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/triangle.md]
depends_on: [16]
parallel_group: review-c
```

**Project:** `triangle`. Follow **V5 review template** below.

### Task 32: V5 review: twin-primes

```yaml-task
id: 32
description: Opus correctness review of twin-primes/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/twin-primes.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/twin-primes.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/twin-primes.md]
depends_on: [17]
parallel_group: review-c
```

**Project:** `twin-primes`. Follow **V5 review template** below.

### Task 33: V5 review: zeta

```yaml-task
id: 33
description: Opus correctness review of zeta/README.md mathematics, algorithm table, Quick start and citations; record in evidence (review record, tdd not-applicable)
role: reviewer
tdd: not-applicable
acceptance:
  - cmd: 'test -s docs/superpowers/evidence/readme-review/zeta.md'
    exit_code: 0
  - cmd: 'grep -qE "^Verdict: (PASS|FINDINGS)" docs/superpowers/evidence/readme-review/zeta.md'
    exit_code: 0
max_retries: 3
files_touched: [docs/superpowers/evidence/readme-review/zeta.md]
depends_on: [18]
parallel_group: review-c
```

**Project:** `zeta`. Follow **V5 review template** below.

### Task 34: Pre-push README trigger

```yaml-task
id: 34
description: scripts/pre-push runs tests.test_project_readmes on README, module, crate src, docs/ and LICENSE changes; bats cases
model: sonnet
tdd: required
acceptance:
  - cmd: 'bats --jobs 8 tests/scripts/pre_push.bats'
    exit_code: 0
  - cmd: 'grep -q "tests.test_project_readmes" scripts/pre-push'
    exit_code: 0
  - cmd: 'shellcheck --severity=warning scripts/pre-push'
    exit_code: 0
  - cmd: 'make lint-hooks'
    exit_code: 0
max_retries: 3
files_touched: [scripts/pre-push, tests/scripts/pre_push.bats]
depends_on: [1]
requirements: [R13]
```

**Change:** beside `RUN_CLI_CONTRACT` (outside the push-gates markers, N5), set `RUN_README_CHECK=1` when `git diff --no-renames --name-only "${range}"` matches `(^|/)README\.md$`, `^(amicable/amicable|collatz/collatz|descartes/descartes|e/e|factorial/factorial|fib/fib|perfect-numbers/perfect_numbers|pi/pi|sq/sq|triangle/triangle)\.py$`, `^[^/]+/[^/]+-rs/src/`, `^docs/` or `^LICENSE$`; before the early exits run `(cd "${REPO_ROOT}" && python3 -m unittest tests.test_project_readmes) < /dev/null || { printf "pre-push: project README check failed\n" >&2; exit 1; }`. Initialise the flag with the others.

**Bats:** a new stub following `setup_harness_stub`'s pattern for this check; cases for each of the five path classes (check runs) and one non-matching push (does not run); a failing check blocks the push. Existing cases at `ff03fe4` lines 304, 545, 1085, 1388, 1430 stub it and assert the new behaviour; rename cases 881 and 931 so no name calls a `README.md` push unrelated. Re-grep for `MOCK_GIT_DIFF_NAMES=.*README.md` and `docs/` before editing: line numbers may have moved.

### Task 35: CI paths, gitignore, root CLAUDE.md

```yaml-task
id: 35
description: scripts.yml README paths, goldbach gitignore line, root CLAUDE.md DoD line (config, tdd not-applicable; existing path tests run)
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'python3 -m unittest tests.test_crate_uniformity tests.test_actionlint_install'
    exit_code: 0
  - cmd: 'actionlint .github/workflows/scripts.yml'
    exit_code: 0
  - cmd: 'python3 scripts/claude_md_budget.py HEAD'
    exit_code: 0
  - cmd: 'bash -c "git check-ignore -q goldbach/goldbach-rs/goldbach_1e3.txt"'
    exit_code: 0
  - cmd: 'grep -qE "^ +- \"README\.md\"$" .github/workflows/scripts.yml'
    exit_code: 0
  - cmd: 'grep -qE "^ +- \"\*/README\.md\"$" .github/workflows/scripts.yml'
    exit_code: 0
  - cmd: 'grep -qE "^ +- \"\*/\*-rs/README\.md\"$" .github/workflows/scripts.yml'
    exit_code: 0
  - cmd: 'bash -c "! grep -qE \"^ +- .\\*/\\*\\.py.$\" .github/workflows/scripts.yml"'
    exit_code: 0
max_retries: 3
files_touched: [.github/workflows/scripts.yml, .gitignore, CLAUDE.md]
depends_on: []
requirements: [R9, R14, R15]
```

- `scripts.yml` `on.pull_request.paths`: add `README.md`, `*/README.md`, `*/*-rs/README.md`; do not add `*/*.py`.
- `.gitignore`: add `goldbach_1e*.txt` beside the other generated-output patterns.
- Root `CLAUDE.md`: replace the line `- [ ] Root `README.md` CLI and Coverage tables updated if a new CLI was added` with `- [ ] New CLI: root `README.md` tables, `<cli>/README.md` (`tests/test_project_readmes.py`)`; result ≤ 30000 bytes (`wc -c`, expected 29998); the budget gate reads the committed file, so it runs after the orchestrator's commit.

### Task 36: Tree test, Backlog rows, plan index (last commit)

```yaml-task
id: 36
description: tests/test_project_readmes.py wrapping the checker over the real tree; Backlog rows for R10 defects; plan index Done
model: sonnet
tdd: required
acceptance:
  - cmd: 'python3 -m unittest tests.test_project_readmes -v'
    exit_code: 0
  - cmd: 'python3 scripts/check_project_readmes.py'
    exit_code: 0
  - cmd: 'ruff check tests/test_project_readmes.py'
    exit_code: 0
  - cmd: 'pyright tests/test_project_readmes.py'
    exit_code: 0
max_retries: 3
files_touched: [tests/test_project_readmes.py, docs/superpowers/README.md]
depends_on: [34, 35, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33]
requirements: [R8, R10]
```

- `tests/test_project_readmes.py`: one `unittest` class; `test_project_set` (literal equals derived), `test_root` (`check_root` empty), and one subTest per project (`check_project` empty, messages in the failure).
- V4: before committing, copy the test and checker into a scratch clone at `origin/master` and run it: record the failure lines (expects `e/README.md` missing and heading mismatches) in the task report; then in the branch seed each defect from the Verification section, run, record the failure, revert.
- Backlog: one row per R10 defect the README tasks reported, in `docs/superpowers/README.md` (priority group per its key). Plan index row: `Done (math#<PR>)` after merge; set `In Progress (PR)` now.
- This is the branch's last commit.

## Orchestrator sequence

1. Task 1, then Task 2 → push branch (no test file in it yet).
2. Build all crates; start the detached measurement (Task 3 note); wait for `inactive`; Task 3.
3. Waves `readme-a`, `readme-b`, `readme-c` (Tasks 4–18), each followed by its `review-*` wave (Tasks 19–33); loop findings until every review reads `Verdict: PASS`. Push after each wave.
4. Tasks 34 and 35 (any time after Task 1; not during the measurement run).
5. Task 36 last; then `make test` (orchestrator, uncontended) and push; open the PR as draft; Phase 3.
6. Tell the ai-config session the test has landed so `math-new-cli` can name it.

## Non-goal check

Fresh reviewer, 2026-12-02, against N1–N6 from `spec_contract.py`: `{"N1": CLEAR, "N2": CLEAR, "N3": CLEAR, "N4": CLEAR, "N5": CLEAR, "N6": CLEAR}`. Points checked: Task 34 edits a git hook, not a program (N1); only the README-layout lines of four sub-project `CLAUDE.md` files change, root `CLAUDE.md` is not a sub-project file (N2); `measure.sh` lives under `docs/superpowers/evidence/` and the detached unit is an orchestrator command (N3); `timeout 600` and Task 2's zeta rule (N4); Task 34 stays outside the push-gates markers (N5); the checker covers structure, links and code references only (N6). No resolution needed.
