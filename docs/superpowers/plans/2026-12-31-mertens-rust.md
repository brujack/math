# mertens in Rust Implementation Plan

spec: docs/superpowers/specs/2026-12-31-mertens-design.md
scope: PR2

> **Status: DONE** — merged as math#406 on 2027-01-01.

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `mertens/mertens-rs` gives the same files as `mertens/mertens.py`, for M(10^k) up to 10^19 and the walk up to 10^13, on all cores and with little memory.

**Architecture:** `sieve.rs` makes the scores of a piece, `fast.rs` adds up M(x) from pieces without a table, `walk.rs` finds the extremes, `lib.rs` holds the constants and the shared point, `main.rs` is the command line. Work is handed to rayon in batches, and the results of a batch are joined in order.

**Tech Stack:** Rust edition 2024, `clap`, `rayon`; `proptest`, `tempfile`, `criterion` in the tests, as in `primepi-rs`.

## Global Constraints

- The spec is the authority. `mertens/mertens.py` is the reference: the same files byte for byte, the same messages. Read `~/.claude/standards/rust.md` and `~/.claude/standards/tdd.md` before writing.
- Work only in `.worktrees/mertens-rs`, with the main checkout's venv for Python tools.
- `x` is `u64`, up to 10^19. A signed 64-bit number does not hold it. Sums that carry weights, and the count of how often B is asked for, are `i128`.
- No logarithm and no floating point decides a score, u or a comparison. No published value in the program. No new dependency, no unsafe code. No option for a method or a single x, no change to `primepi`.
- Every choice that changes only the speed is a function or constant with a test of its value (R6): u; the q at which S(y) changes from k to q; where a piece ends; its sieving primes; its number of tasks; all i or pairs; whether a piece of the walk needs a second look; `PIECE`; `BATCH`.
- `cargo-mutants` must miss nothing and nothing is excluded. No loop runs further than it must.
- No `eprint!` or `eprintln!`. Name a value before it goes into `format_args!` or `writeln!`.
- Never write a rendered file by hand: add the crate to `CRATES` in `scripts/render_crate_files.py` and run it with `--write`.
- The root suites are red from Task 1 until Task 6. Only Task 6 and the orchestrator run them.
- Exact-path staging, the two trailer lines the orchestrator gives, never a way round a hook.

## Verification of the whole

`mertens 12` and `mertens 8 --walk` write the same bytes as the Python program. `mertens 19 --yes` equals OEIS A084237 in all 19 rows. `mertens 13 --walk --yes` shows 0.570591 at n = 7,766,842,813 in row 10, and its totals equal A084237. The same files with `RAYON_NUM_THREADS=1`.

---

### Task 1: The crate and the scores

```yaml-task
id: 1
description: Render the crate's build files and write the scores of any piece from signed products
role: executor
model: sonnet
tdd: required
requirements: [R4, R5, R14]
acceptance:
  - cmd: make -C mertens/mertens-rs lint
    exit_code: 0
  - cmd: cd mertens/mertens-rs && cargo nextest run --lib
    exit_code: 0
max_retries: 3
files_touched:
  - scripts/render_crate_files.py
  - .github/workflows/mertens-rs.yml
  - .github/workflows/release-mertens-rs.yml
  - mertens/mertens-rs/Makefile
  - mertens/mertens-rs/install_deps.sh
  - mertens/mertens-rs/rustfmt.toml
  - mertens/mertens-rs/.config/nextest.toml
  - mertens/mertens-rs/Cargo.toml
  - mertens/mertens-rs/Cargo.lock
  - mertens/mertens-rs/benches/mertens.rs
  - mertens/mertens-rs/src/lib.rs
  - mertens/mertens-rs/src/main.rs
  - mertens/mertens-rs/src/sieve.rs
depends_on: []
```

**Interfaces — produces** (`sieve.rs`): `pub fn primes_up_to(limit: u64) -> Vec<u64>`; `pub fn sieving_primes(primes: &[u64], hi: u64) -> &[u64]`, those with p² ≤ hi; `pub fn mobius(lo: u64, hi: u64) -> Vec<i8>`, both ends included, lo ≥ 1; `pub(crate) fn scores_into(lo: u64, len: usize, primes: &[u64], products: &mut Vec<i64>, scores: &mut Vec<i8>)`, which reuses its buffers.

- [ ] `scores_into`: products start at 1; for each sieving prime multiply the multiples by −p and set the multiples of p² to 0; then the score is 0, the sign, or the opposite sign when |product| < n.
- [ ] Tests: n to 10,000 against trial division, in one piece and in pieces of unequal length; `sieving_primes` at p² − 1, p², p² + 1; lo = hi = 1; a piece that starts at p² and at 2p²; a piece near 10^13 against trial division for 200 numbers.
- [ ] Commit `feat(mertens-rs): score a piece of numbers exactly`.

---

### Task 2: The fast way

```yaml-task
id: 2
description: Add up M(x) from pieces without a table, by all i up to the square root and by pairs above it
role: executor
model: sonnet
tdd: required
requirements: [R4, R6, R14, R17]
acceptance:
  - cmd: make -C mertens/mertens-rs lint
    exit_code: 0
  - cmd: cd mertens/mertens-rs && cargo nextest run --lib
    exit_code: 0
max_retries: 3
files_touched:
  - mertens/mertens-rs/src/fast.rs
  - mertens/mertens-rs/src/lib.rs
  - mertens/mertens-rs/benches/mertens.rs
depends_on: [1]
```

**Interfaces — produces** (`fast.rs`): `pub fn mertens(x: u64) -> i64`; `sieve_limit(x) -> u64` = ⌊(x²)^(1/3)⌋ in `u128`; `struct PieceSum { scores: i64, inside: i128, asked: i128 }` with an `Add`; `piece_end(lo, piece, u) -> u64`; `tasks(lo, root) -> u64`, `TASKS` = 64 for lo ≤ ⌊√x⌋ and 1 above; `goes_by_pairs(lo, root) -> bool`, only for lo > ⌊√x⌋; `PIECE` = 2^17; `BATCH`, pieces in a batch.

- [ ] Read the spec's "The fast way" and "Without a table (Rust)". Build from the text. M(x) = Σ μ(i) − Σ over the pieces of (inside + B · asked), B being the sum of the scores of the pieces before.
- [ ] By i: for y = ⌊x/i⌋ and r = ⌊√y⌋, terms with ⌊y/k⌋ in lo..hi and k from 2 to r one by one, then q in lo..hi up to ⌊y/(r+1)⌋ with their weights. Task t takes every `TASKS`-th i.
- [ ] By pairs: T = ⌊x/lo⌋, below = ⌊x/(hi+1)⌋, r = min(⌊√T⌋, ⌊x/(u+1)⌋). For i = 1..r the k from max(2, ⌊below/i⌋ + 1) to ⌊T/i⌋; for k = 2..⌊T/(r+1)⌋ the i from max(r + 1, ⌊below/k⌋ + 1) to min(⌊T/k⌋, ⌊x/(u+1)⌋). A score of 0 is skipped.
- [ ] An inner `mertens_with(x, u, piece, batch, tasks)` carries the settings, so that tests can use pieces of 1, 7 and 100 numbers, batches of 1 and 3, 1, 5 and 64 tasks, and u from ⌊√x⌋ to x.
- [ ] Tests: every x to 10,000 against the added scores; x to 1,000 with those settings; squares and cubes ± 1; proptest to 10^6; A084237 from 10^1 to 10^10; the pinned values of each choice; at x = 10^19 the three numbers of the first piece for i = 1 only (its count is 9,999,923,706,636,759,669), and for all i one piece near √x and one further above it, each with a sum and a count that are not 0, against values that the builder computes with Python's whole numbers and names in the test; a pool of 1 and of 4 threads; more than one thread is used.
- [ ] Commit `feat(mertens-rs): add up the scores without a table`.

---

### Task 3: The walk

```yaml-task
id: 3
description: Find the highest and lowest point of a range on all cores, looking twice only at pieces that may matter
role: executor
model: sonnet
tdd: required
requirements: [R3, R4, R6, R14, R17]
acceptance:
  - cmd: make -C mertens/mertens-rs lint
    exit_code: 0
  - cmd: cd mertens/mertens-rs && cargo nextest run --lib
    exit_code: 0
max_retries: 3
files_touched:
  - mertens/mertens-rs/src/walk.rs
  - mertens/mertens-rs/src/lib.rs
depends_on: [2]
```

**Interfaces — produces** (`walk.rs`): `pub struct Point { pub n: u64, pub total: i64 }`; `pub fn higher(a: Point, b: Point) -> bool` in `i128`; `may_hold_higher`, the bound below; `pub fn walk(lo: u64, hi: u64, before: i64) -> (i64, Point, Point)`.

- [ ] In a batch each piece is sieved on its own and gives its sum and the highest and lowest of its running totals, all without B. The B of each piece follows in order. Only a piece that can hold a record is gone through number by number. The bound is exact: with T the highest total of the piece, every ratio in it is at most T/√lo for T ≥ 0 and at most T/√hi for T < 0. The same holds mirrored for the lowest. (Changed on 2026-12-31: comparing the totals alone sent 8 to 16% of the pieces to the second look.) It starts from the best points known before the batch. Join in order of n with `higher`, so that the smaller n wins a tie.
- [ ] `higher` needs total² · n below 2^127: |total| ≤ 10^12 and n ≤ 10^13 are inside. State it in the doc comment.
- [ ] Tests: as in `mertens/test_mertens.py` for `higher` (with the pair that rounding hides), `may_hold_higher`, the stretches to 10^6, random ranges and random `before` against a slow walk with `i128` cross products written apart, ties, lo = hi, pieces of 1, 2 and 7 and batches of 1 and 3, pools of 1 and 4, more than one thread used.
- [ ] Commit `feat(mertens-rs): walk between the fences on all cores`.

---

### Task 4: Files and the command line

```yaml-task
id: 4
description: The two files and the CLI contract, with the bytes and messages of the Python program
role: executor
model: sonnet
tdd: required
requirements: [R1, R2, R7, R9, R10, R11, R12, R13]
acceptance:
  - cmd: make -C mertens/mertens-rs lint
    exit_code: 0
  - cmd: cd mertens/mertens-rs && cargo nextest run
    exit_code: 0
max_retries: 3
files_touched:
  - mertens/mertens-rs/src/main.rs
  - mertens/mertens-rs/src/lib.rs
  - mertens/mertens-rs/src/lines.rs
depends_on: [3]
```

- [ ] Constants in `lib.rs`: `SMOKE_SIZE: u64 = 6`, `LARGE_RUN_THRESHOLD: Option<u64> = Some(17)`, the walk's limit `Some(12)`, the largest N 19 and 13. The orchestrator measures the two limits after this task.
- [ ] Copy the shape of `primepi/primepi-rs/src/main.rs`: `run`, `try_run`, `prompt_size`, the lost progress line, saving before showing, `pool_or_serial` letter for letter. Leave out all that serves `--method`.
- [ ] Tests for every message of R10, R11 and R12 through `run`; the texts of both files at N = 6; the disagreement (exit 3, no file) with a wrong fast value; the literal 1 with scores that are all 0; `None` from each limit's absent case is not reachable, so do not write it.
- [ ] Commit `feat(mertens-rs): add the command line`.

---

### Task 5: The binary, the fixtures and the contract

```yaml-task
id: 5
description: Test the real binary, hold its two files as fixtures equal to the Python texts, and pass the contract
role: executor
model: sonnet
tdd: required
requirements: [R12, R16]
acceptance:
  - cmd: make -C mertens/mertens-rs test
    exit_code: 0
  - cmd: python3 -m unittest tests.test_mertens_fixtures_sync
    exit_code: 0
  - cmd: bats tests/scripts/mertens.bats
    exit_code: 0
max_retries: 3
files_touched:
  - mertens/mertens-rs/src/main.rs
  - mertens/mertens-rs/tests/cli.rs
  - mertens/mertens-rs/tests/fixtures/default.txt
  - mertens/mertens-rs/tests/fixtures/walk.txt
  - tests/test_mertens_fixtures_sync.py
  - tests/scripts/mertens.bats
  - .github/workflows/scripts.yml
depends_on: [4]
```

- [ ] As Task 4 of `2026-12-30-primepi-rust.md`: the files at N = 6, both refusals (read stderr first, stop the program at any other line), `--smoke`, `/dev/full` for stdout and stderr on Linux, `RAYON_NUM_THREADS=1`, a run that may start no thread falls back with the message of ADR-0060.
- [ ] The fixtures come from the texts in `mertens/test_mertens.py`. `tests/test_mertens_fixtures_sync.py` copies `tests/test_primepi_fixtures_sync.py`; show that it fails when one byte changes. Add its paths to `scripts.yml`.
- [ ] `mertens.bats`: the Rust cases, exact exit codes, skipped when the binary is absent or older than its source.
- [ ] Commit `test(mertens-rs): check the binary and its files`.

---

### Task 6: Register the crate

```yaml-task
id: 6
description: Add the crate wherever the repository lists its crates and turn the root suites green
role: executor
model: sonnet
tdd: required
requirements: [R19]
acceptance:
  - cmd: make lint
    exit_code: 0
  - cmd: make test-hooks
    exit_code: 0
  - cmd: make test-python
    exit_code: 0
  - cmd: '[ "$(wc -c < CLAUDE.md)" -le 30000 ]'
    exit_code: 0
max_retries: 3
files_touched:
  - .github/workflows/benchmarks.yml
  - .github/workflows/release-sbom-monitor-schedule.yml
  - scripts/pre-commit
  - scripts/pre-push
  - scripts/cargo-deny-all.sh
  - scripts/check_project_readmes.py
  - tests/scripts/pre_push.bats
  - tests/scripts/crate_build_target.bats
  - tests/test_crate_uniformity.py
  - tests/test_release_workflows.py
  - tests/test_rust_ci_jobs.py
  - tests/test_rust_smoke_sizes.py
  - mertens/mertens-rs/CLAUDE.md
  - mertens/CLAUDE.md
  - mertens/README.md
  - README.md
  - CLAUDE.md
  - AGENTS.md
depends_on: [5]
```

- [ ] The places: `git grep -lE 'primepi-rs|primepi/primepi'` and `git grep -lw zeta`, without `docs/` and the project's own folder, and what math#397 changed. Commit the crate first. A test file outside the list that holds a crate count is in scope; name it in the report.
- [ ] `scripts/pre-push`: a push that changes only the fixtures or `mertens/test_mertens.py` runs the root suite, as for primepi. A test in `pre_push.bats` shows it.
- [ ] In `mertens/README.md` only what a root test asks for, such as the badges.
- [ ] Root `CLAUDE.md` has 29,974 of 30,000 bytes. "`mertens/` Python" becomes "`mertens/` Python+Rust", 5 bytes more.
- [ ] Commit `chore(mertens-rs): register the crate`.

---

### Task 7: The lesson and the manual with both programs

```yaml-task
id: 7
description: Put the Rust program, its figures and the full walk into README and REFERENCE (documentation; the orchestrator writes the running text)
role: executor
model: sonnet
tdd: not-applicable
requirements: [R18, R20]
acceptance:
  - cmd: python3 scripts/check_project_readmes.py mertens
    exit_code: 0
  - cmd: python3 -m unittest tests.test_project_readmes
    exit_code: 0
max_retries: 3
files_touched:
  - mertens/README.md
  - mertens/REFERENCE.md
  - mertens/CLAUDE.md
  - docs/adr/0067-mertens-one-sum-and-a-sieve-in-pieces.md
  - docs/superpowers/evidence/readme-review/mertens.md
  - docs/superpowers/evidence/readme-performance/mertens.txt
depends_on: [6]
```

- [ ] Insert the orchestrator's text and figures; check each against the raw output. `REFERENCE.md` gets the proof of the pieces and of the pairs, the limits, the exit codes and the Rust column of "From math to code".
- [ ] ADR-0067: the measured figures of the finished program beside those of the throwaway one.
- [ ] Commit `docs(mertens): walk on to ten million million`.

---

## Orchestrator steps

1. Create `.worktrees/mertens-rs` on `feat/mertens-rust` from `origin/master`. Two reviewers after each of the tasks 1 to 5, as in the Python plan.
2. After Task 5, while Task 6 runs nothing heavy: measure on `claude`, load below 4, one run at a time. `BATCH` at 64, 512 and 4,096 for both modes; the default at 14 to 17 and the walk at 10 to 12, with peak memory, on all threads and at one size on 1, 4, 12, 24 and 48. Set the two `--yes` limits (V1).
3. Compare the files of both languages for every N that both allow without `--yes` (V5).
4. Then the long runs, once each on an idle `claude`, with the finished program: 18, then 19 (V2), then the walk at 13 (V3). The operator approved them on 2026-12-31. If 18 takes more than 45 minutes, stop and look for the reason before 19. A wrong value or a run that does not finish lowers the largest N in R9.
5. After Task 6: both root suites, `make mutants` in shards, coverage (V4).
6. After Task 7: a fresh student, an editor and a checker read what changed.
7. Phase 3, then ask the operator before the push. Whether the pull request merges itself depends on `scripts/mutation-gate-items.sh`.

## Non-goal check

Fresh reviewer, 2026-12-31: N1 CLEAR, N2 CLEAR, N3 CLEAR, N4 CLEAR. The crates it names were compared with `primepi/primepi-rs/Cargo.toml` afterwards.
