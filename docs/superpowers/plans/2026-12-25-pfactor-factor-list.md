# pfactor Factor List Implementation Plan

> **Status: DONE** — merged in math#352 (f3da75e).

spec: docs/superpowers/specs/2026-12-25-pfactor-factor-list-design.md

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** both `pfactor` programs print every factor of each number under its factorization line.

**Architecture:** one new pure function per language beside the existing divisor builder turns a `Factorization` into the line; the per-number block calls it for every number. `--facts` loses its divisors line and its n ≤ 1000000 bound.

**Tech Stack:** Python 3 + gmpy2, Rust + rug; no new dependency.

## Global Constraints

- Activate the venv in the same command: `. /home/bruce/git-repos/personal/math/.venv/bin/activate && <command>`. Rust commands export `CARGO_HOME=/home/bruce/git-repos/personal/math/.cache/cargo-home`.
- Read `~/.claude/standards/rust.md` before any `.rs` edit and `~/.claude/standards/python.md` before any `.py` edit.
- The three possible lines, exactly: `  factors: <a>, <b>, …`, `  factors: <count> in all, too many to list` (count above 1000), `  factors omitted: factorization incomplete`.
- Order per number: factorization line, factors line, tree, trace, facts, in the one flushed write there is today.
- N3: no change to the factoring engine. Do not edit Python's `format_line`, `parse_number`, `_backtrack`, `_batches` or `trial_divide`, `mutants-equivalent.toml` or `.cargo/mutants.toml`: declared equivalents sit there.
- New code may not compute inside `format!` in Rust: `mutation-gate-items` lists an operator hidden in a format macro.
- Executors edit files and run their own gates; they run no `git` command that changes state. The orchestrator commits, and runs the root suite once after Task 4.
- The Python suite stays under 30 s under `taskset -c 0,1`.

## Session-level verification (V1)

Build the release binary and run both programs on 1, 97, 360, 1000000016000000063, 735134400, 100!, 100003^900, the square of the product of all primes below 100000, and 10000000000000000019000000000000000005889 with `--max-level 15`. Expected: byte-identical stdout, equal exit codes (3 for the last, 0 for the rest), and the literal lines of R1 and R2.

---

### Task 1: Shared corpus

```yaml-task
id: 1
description: Expected output of every corpus entry gains the factors line, from a script that shares no code with either program (test data, so TDD does not apply)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: '[ "$(grep -c "divisors:" pfactor/pfactor-rs/tests/corpus.txt)" -eq 0 ]'
    exit_code: 0
  - cmd: 'grep -qF "  factors: 1, 2, 3, 4, 5, 6, 8, 9, 10" pfactor/pfactor-rs/tests/corpus.txt'
    exit_code: 0
  - cmd: 'grep -qF "factors: 1344 in all, too many to list" pfactor/pfactor-rs/tests/corpus.txt'
    exit_code: 0
max_retries: 3
files_touched: [pfactor/pfactor-rs/tests/corpus.txt, pfactor/test_pfactor.py]
depends_on: []
requirements: [R1, R2, R3, R4]
```

- [ ] A scratch script parses each expected stdout, adds the right line after every `N = …` line and drops every `divisors:` line. It builds the factors by trying every combination of exponents read from the printed factorization, not with either program's code.
- [ ] Add the entries `735134400` and `1000000016000000063` (45 in all) and write the same text to `corpus.txt` and to `CORPUS`; the entry-count test in `test_pfactor.py` becomes 45.

### Task 2: Rust

```yaml-task
id: 2
description: pfactor-rs prints the factors line for every number and facts loses its divisors line
role: executor
model: sonnet
tdd: required
acceptance:
  - cmd: make -C pfactor/pfactor-rs test
    exit_code: 0
  - cmd: '! grep -rnE "MAX_LISTED_N|divisors: " pfactor/pfactor-rs/src'
    exit_code: 0
max_retries: 3
files_touched: [pfactor/pfactor-rs/src/teach.rs, pfactor/pfactor-rs/src/lib.rs, pfactor/pfactor-rs/tests/cli.rs, pfactor/pfactor-rs/tests/sigint.rs]
depends_on: [1]
requirements: [R1, R2, R3, R4, R5, R6]
parallel_group: programs
```

**Interfaces:** Produces `teach::factors(f: &Factorization) -> String` (one line with its newline) and `const MAX_LISTED_FACTORS: u32 = 1000`.

- [ ] Tests first in `teach.rs`, each with the literal line: 1, 97, 360, 2^10, 30^9 (exactly 1000 factors: first and last factor and the comma count), 2^1000 (1001 factors, refused), a count past 2^64, the 3^9592 count (a hand-built `Factorization` of 9,592 primes, exponent 2), an unfactored cofactor, and 100003^900 (expected text built from powers of 100003).
- [ ] `factors`: incomplete note; count as an `Integer` product of exponent + 1; refuse above the limit before calling `divisors`; otherwise the joined list.
- [ ] `lib.rs:block` pushes `teach::factors(f)` straight after the factorization line. `facts` ends at the class line; `MAX_LISTED_N` goes.
- [ ] `lib.rs` help: the description reads `` Prints `N = p1^e1 × …` and the list of factors for each positive integer argument ``, `--facts` reads `Print τ, σ, φ and the class`. The doc comment of `CONTRACT_EXPECT` says it is the first line of a `--smoke` run.
- [ ] Update every test that pins the stdout of a run. A test of `facts` for n ≤ 1000000 loses its divisors text; the two tests about the 1000000 bound are removed.

### Task 3: Python

```yaml-task
id: 3
description: pfactor.py prints the factors line for every number and facts loses its divisors line
role: executor
model: sonnet
tdd: required
acceptance:
  - cmd: make -C pfactor test
    exit_code: 0
  - cmd: cd pfactor && pyright
    exit_code: 0
  - cmd: '! grep -nE "DIVISOR_LIMIT|divisors: " pfactor/pfactor.py'
    exit_code: 0
max_retries: 3
files_touched: [pfactor/pfactor.py, pfactor/test_pfactor.py]
depends_on: [1]
requirements: [R1, R2, R3, R4, R5, R6]
parallel_group: programs
```

**Interfaces:** Produces `factors_text(f: Factorization) -> str` (one line with its newline) and `MAX_LISTED_FACTORS = 1000`.

- [ ] Tests first, the same ten cases as Task 2 with literal lines. For 100003^900 and the 3^9592 count the expected text comes from `mpz` powers computed in the test. Hand-build the `Factorization` records.
- [ ] `factors_text`: incomplete note; count as an `mpz` product of exponent + 1; refuse above the limit before calling `_divisors`; otherwise join `str(mpz(d))`, because `str()` of an `int` fails past 4300 digits, and so does an `int` count.
- [ ] `_factor_all` writes it straight after `format_line(f)`. `facts_text` ends at the class line; `DIVISOR_LIMIT` goes.
- [ ] Help: the parser description starts `` Prints `N = p1^e1 × …` and the list of factors for each positive integer argument. `` and `--facts` reads `Print τ, σ, φ and the class`.
- [ ] Update every test that pins the stdout of a run (`FACTORED_360`, `--smoke`, the corpus helpers), and remove the two about the 1000000 bound.

### Task 4: Documents

```yaml-task
id: 4
description: Documents describe the new line and the older spec is amended (docs only, so TDD does not apply)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: grep -q 'too many to list' pfactor/README.md
    exit_code: 0
  - cmd: '! grep -qE "φ and the divisors|n ≤ 1000000, the divisors" README.md pfactor/README.md'
    exit_code: 0
  - cmd: python3 ~/.claude/scripts/spec_contract.py docs/superpowers/specs/2026-12-21-factor-design.md
    exit_code: 0
  - cmd: python3 -m unittest tests.test_project_readmes tests.test_pfactor_corpus_sync
    exit_code: 0
max_retries: 3
files_touched: [README.md, pfactor/README.md, pfactor/CLAUDE.md, pfactor/pfactor-rs/CLAUDE.md, docs/superpowers/specs/2026-12-21-factor-design.md, docs/superpowers/README.md]
depends_on: [2, 3]
requirements: [R7]
```

- [ ] Every example output in `pfactor/README.md` is regenerated by running the program, not typed.
- [ ] The older spec gets four lines under `## Amendments`, for its R1, R2, R4 and R20, each naming the new spec.

## Non-goal check

One fresh Opus reviewer, 2026-12-25: N1 CLEAR (the limit is a constant, no task adds a flag), N2 CLEAR (one line added after the factorization line; only `--facts` and help change besides), N3 CLEAR (no step edits the engine). No conflicts, so nothing to resolve.
