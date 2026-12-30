# primepi LMO Implementation Plan

> **Status: DONE** (math#398, merged 2026-12-30)

spec: docs/superpowers/specs/2026-12-30-primepi-lmo-design.md

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development to implement this plan task-by-task.

**Goal:** `lmo` is the fourth counting method of `primepi` and its default, in Python and Rust, up to 10^13 and 10^19.

**Architecture:** Python gets `lmo` in `primepi.py`: one full sieve up to x/y, the leaves of each prime in order of rising u. Rust gets a module `src/lmo.rs`: segments of odd numbers, chunks of segments that run at the same time and report how often the counts before their start are asked for, and one place that adds those counts in order.

**Tech Stack:** Python standard library; Rust edition 2024 with rayon and clap, both already used.

## Global Constraints

- y = min(max(1, ⌊d/2⌋) · ⌊∛x⌋, ⌊√x⌋), d the decimal digits of x, whole-number arithmetic. `sieved to` is ⌊x/y⌋, and 0 for x = 0.
- Steps: ordinary leaves (n ≤ y, μ(n) ≠ 0), special leaves with u ≥ p, primes q with y < q ≤ √x. Leaves known to be 1 are counted in bulk and are no steps. Pins at 10^2, 10^6, 10^8, 10^10, 10^12: 6; 1,331; 18,918; 287,820; 4,641,171.
- Largest N: Python 13, Rust 19 with `--yes` from 19. The limits of the other modes do not change.
- Method files: the 19-wide columns become 23 wide. The comparison file keeps 19, with `lmo` after `meissel`.
- No new dependency, no unsafe code, no threads in Python, no published counts in the programs, no option for y or for segments, no change to how `legendre`, `table` and `meissel` count.
- Names that the tests on master import or read stay (`METHODS`, `LIMITS`, `sieved_to`, `EXPECTED_*`, the fixture file names): the mutation gate runs master's tests on the new program.
- Mutants: prefer code in which every operator changes a result. A comparison that only saves time makes a mutant no test can kill; use a range, `min`, `max` or a slice there. No function named `new` may hold arithmetic that matters: cargo-mutants skips it.
- Plain short English in comments, tests and messages. Comments say why.

## Verification

`make test` at the root and in both project folders; `make coverage` and `make mutants` in both; the 56 file pairs of V3; the runs of V1 and V2 on `workstation`; fresh readers for V5. Edge cases: x = 0 to 3, y = ⌊√x⌋, u on the edge of a segment and of a chunk, N = 19 in 64 bits, a closed output and Ctrl-C during `lmo`.

Two throwaway drafts, checked against a sieve and timed (10^18 in 13 s, 10^16 in 0.64 s, both on 32 threads), stand in the session scratchpad: `lmo-build/lmo.rs` and `lmo-build/lmo_draft.py`.

---

### Task 1: Python

```yaml-task
id: 1
description: Add lmo to primepi.py as the fourth method and the default, with the wider method files and the exact x/ln x, tests first
role: executor
model: sonnet
tdd: required
acceptance:
  - cmd: 'cd primepi && ruff check . && ruff format --check primepi.py test_primepi.py && python3 -m unittest test_primepi'
    exit_code: 0
  - cmd: 'cd primepi && pyright'
    exit_code: 0
  - cmd: 'cd primepi && python3 -c "import primepi as p; assert [p.lmo(10**k) for k in (2,6,8,10)] == [(25,6),(78498,1331),(5761455,18918),(455052511,287820)]"'
    exit_code: 0
max_retries: 3
files_touched: [primepi/primepi.py, primepi/test_primepi.py]
depends_on: []
parallel_group: core
requirements: [R1, R2, R3, R4, R5, R6, R7, R8, R10, R14, R16]
```

**Produces:** `cut(x)`, `lmo(x) -> (pi, steps)`, `METHODS["lmo"]` last, `LIMITS["lmo"] = (13, LARGE_RUN_THRESHOLD)` and `LIMITS["table"] = (12, None)`, `sieved_to("lmo", x)`, `EXPECTED_LMO` beside the other expected texts.

- Tests: `lmo` joins every test that runs over the methods (each x to 10,000, next to squares and cubes of primes, the property test). New: count and steps against a second way in the test for every x from 0 to 3,000, which lists every leaf from the definition and counts each φ with a plain sieve; the pins of steps; 10^10; `x/ln x` at k = 18 and 19 on the function alone (24,127,471,216,847,324 and 228,576,043,106,974,646) and unchanged up to 17; the default file name; the disagreement message with four methods; limits and messages.
- `x/ln x` = (10^(k+18) + d // 2) // d with d = k · 2,302,585,092,994,045,684. `error` stays in binary64.
- The help text and the module's first lines name four methods; `--compare` says "all four".

### Task 2: The Rust count

```yaml-task
id: 2
description: Add src/lmo.rs with the segmented parallel count and its tests, tests first; the enum and the command line are task 3
role: executor
model: sonnet
tdd: required
acceptance:
  - cmd: 'cd primepi/primepi-rs && cargo fmt --check && cargo clippy --all-targets -- -D warnings'
    exit_code: 0
  - cmd: 'cd primepi/primepi-rs && cargo nextest run --lib'
    exit_code: 0
  - cmd: 'cd primepi/primepi-rs && cargo nextest run --lib lmo'
    exit_code: 0
max_retries: 3
files_touched: [primepi/primepi-rs/src/lmo.rs, primepi/primepi-rs/src/lib.rs]
depends_on: []
parallel_group: core
requirements: [R2, R3, R4, R5, R9, R15]
```

**Produces:** `pub fn lmo(x: u64) -> (u64, u64)` and `pub fn cut(x: u64) -> u64`, exported by `lib.rs`; an internal function with the words of a segment and the segments of a chunk as arguments.

- Tests: every x to 10,000 and next to squares and cubes of primes against a sieve; count and steps against a second way for x from 0 to 3,000 (from the definition, as in task 1); the pins; the property test with the other methods; segments of one word (128 numbers) and chunks of one segment give the tuned result for x from 0 to 3,000 and from 1,000,000 to 1,003,000; pools of 1 and 4 threads both give 37,607,912,018 and 4,641,171 at 10^12, where the run has at least four chunks; more than one thread of such a pool is used; the ordinary leaves at 10^19 (y = 21,544,340) sum to 47,726,993,300,396 in `i128`.
- A test takes at most 75 s in a debug build; aim below 10 s and give the slowest time in the report.

### Task 3: The Rust command line

```yaml-task
id: 3
description: Make lmo a method, the default and the fourth column in the Rust program, with fixtures, contract tests, benchmark and description, tests first
role: executor
model: sonnet
tdd: required
acceptance:
  - cmd: 'cd primepi/primepi-rs && make test'
    exit_code: 0
  - cmd: 'cd primepi/primepi-rs && cargo bench --no-run'
    exit_code: 0
  - cmd: python3 -m unittest tests.test_primepi_fixtures_sync
    exit_code: 0
max_retries: 3
files_touched:
  - primepi/primepi-rs/src/lib.rs
  - primepi/primepi-rs/src/main.rs
  - primepi/primepi-rs/tests/cli.rs
  - primepi/primepi-rs/tests/fixtures/lmo.txt
  - primepi/primepi-rs/tests/fixtures/table.txt
  - primepi/primepi-rs/tests/fixtures/legendre.txt
  - primepi/primepi-rs/tests/fixtures/meissel.txt
  - primepi/primepi-rs/tests/fixtures/compare.txt
  - primepi/primepi-rs/benches/primepi.rs
  - primepi/primepi-rs/Cargo.toml
  - tests/test_primepi_fixtures_sync.py
depends_on: [1, 2]
requirements: [R1, R6, R7, R8, R9, R10, R14, R16]
```

**Consumes:** `lmo` and `cut` (task 2), the expected texts of `primepi/test_primepi.py` (task 1), byte for byte.

- `Method::Lmo` last; `largest` 19; `--yes` from `LARGE_RUN_THRESHOLD = Some(19)`; `table` keeps 16 as a value of its own, and a test shows that `--method table 16` is refused without `--yes`. All existing fixtures of the methods change to the new width.
- Up to N = 19: `10u64.pow(19)` fits. `x/ln x` in `u128`.
- `--compare` runs `lmo` on one thread; the test that shows it covers four methods.

### Task 4: Root tests and gates

```yaml-task
id: 4
description: Bring the root shell and Python tests and the gate lists in line with the new default and the fifth fixture
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'bats --jobs 8 tests/scripts/primepi.bats < /dev/null'
    exit_code: 0
    stdout_match: 'ok 1 '
  - cmd: make lint
    exit_code: 0
max_retries: 3
files_touched: [tests/scripts/primepi.bats, scripts/pre-push, tests/scripts/pre_push.bats]
depends_on: [3]
requirements: [R6]
```

TDD does not apply: these are tests of behaviour that tasks 1 and 3 built. `scripts/pre-push` runs the README test on changes of `lib.rs`; it changes only if that list has to name `lmo.rs`. The orchestrator runs the root `make test` once after this task (README tests stay red until task 5).

### Task 5: README and its test

```yaml-task
id: 5
description: Teach lmo in primepi/README.md, bring every table and passage to four methods, and extend the root README test first
role: executor
model: sonnet
tdd: required
acceptance:
  - cmd: python3 -m unittest tests.test_primepi_readme tests.test_project_readmes
    exit_code: 0
  - cmd: '! command grep -nE "LMO, is planned|planned method|three methods" primepi/README.md'
    exit_code: 0
max_retries: 3
files_touched: [primepi/README.md, tests/test_primepi_readme.py]
depends_on: [4]
requirements: [R11, R12, R13, R14]
```

**Consumes:** a sheet of figures that the orchestrator measures after task 4 (V1, V2, steps, `sieved to`, threads, memory). No figure is made up and no cause is given that was not measured or derived.

- Order of the new section `### lmo: ...` after `meissel`: why cutting at y leaves two kinds of leaves; why their sum is φ(x, a); why at most two primes above y are left, and P2; the three ways to answer a special leaf (settled is the rule of `meissel`); why x/y is far enough; what the factor f trades.
- By hand: x = 100 with 17, 16, 33, 6, 3, 9, 25; and the leaves (5, 7), (5, 11), (11, 13) of x = 1000 with 9, 6, 1 and which way answers each. The root test computes all of them.
- `### Precision`: `x/ln x` in whole numbers, largest x 10^19. Memory: in Python about that of `table` up to N = 12 and growing faster after it; in Rust much less.

### Task 6: ADR and documents

```yaml-task
id: 6
description: Record the new default and column width in an ADR and update the documents that name three methods (docs only, no behaviour)
role: executor
model: sonnet
tdd: not-applicable
acceptance:
  - cmd: 'test "$(wc -c < CLAUDE.md)" -le 30000'
    exit_code: 0
  - cmd: 'command grep -qE "lmo" primepi/CLAUDE.md && command grep -qE "lmo" primepi/primepi-rs/CLAUDE.md && command grep -qE "0065" docs/adr/README.md docs/adr/0064-primepi-methods-and-default.md'
    exit_code: 0
  - cmd: make lint
    exit_code: 0
max_retries: 3
files_touched:
  - docs/adr/0065-primepi-lmo-default.md
  - docs/adr/0064-primepi-methods-and-default.md
  - docs/adr/README.md
  - README.md
  - primepi/CLAUDE.md
  - primepi/primepi-rs/CLAUDE.md
  - docs/superpowers/README.md
depends_on: [5]
requirements: [R17]
```

The ADR gives the memory of `lmo` in each language against that of `table`. ADR-0064 keeps its text and names 0065 as its successor on the default.

## Non-goal check

N1 to N6: CLEAR (independent reviewer, 2026-12-30). No change needed.
