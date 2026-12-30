# primepi, Rust program (PR2) Implementation Plan

> **Status: DONE** (math#397, merged 2026-12-30)

spec: docs/superpowers/specs/2026-12-29-primepi-design.md
scope: PR2

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `primepi` in Rust writes the same files as `primepi.py`, reaches 10^16, and uses all cores for a run of one method. The README then compares the three methods in both languages.

**Architecture:** `src/lib.rs` holds the three counting functions, the block ranges of the table and the limits. `src/main.rs` holds the rows, the text and the command line, in the shape of `factorial/factorial-rs`. rayon runs the cells of `table` and the top terms of the two recursions. `--compare` runs in a pool of one thread.

**Tech Stack:** Rust edition 2024, rayon, clap, tempfile, proptest and criterion (all already used by sibling crates).

## Global Constraints

- The spec is the authority: `docs/superpowers/specs/2026-12-29-primepi-design.md`. `primepi/primepi.py` is the reference: the same counts, steps and bytes.
- Whole-number arithmetic (`u64`) for counts, steps and roots, for x up to 10^16. `u64::isqrt` for square roots. The cube root is corrected after a floating-point guess.
- The program holds no published count (R15). They are in tests and documentation only.
- No new dependency (N4), no unsafe code (`unsafe_code = "forbid"`). No LMO, no threads in `--compare` or in a sieve (N1). No option for a single x (N2).
- Largest N: table 16, legendre 13, meissel 13, `--compare` 13. `SMOKE_SIZE = 6`. `--yes` limits, expected from the probes and set by V1: table 16, `--compare` 13, none for the others.
- Never write a rendered file by hand: add the crate to `CRATES` in `scripts/render_crate_files.py` and run `python3 scripts/render_crate_files.py --write`.
- No `eprint!` or `eprintln!`. Name a value before it goes into `format_args!` or `writeln!`: `scripts/mutation-gate-items.sh` rejects an expression inside a macro.
- Read `~/.claude/standards/rust.md` before writing Rust and `~/.claude/standards/tdd.md` before writing tests.
- Work in the worktree, with `. /home/bruce/git-repos/personal/math/.venv/bin/activate` in the same command. Exact-path staging. Commit messages end with the two attribution trailers of the session.
- `make test` at the root takes about six minutes and runs only in Task 6 and by the orchestrator. The root suites are red from Task 1 until Task 6, because the crate is not registered yet. This is expected.

## Verification of the whole

- `primepi 6 --method meissel --show` prints the block of the spec's "The file" and the two lines of "The screen".
- `primepi 8 --compare` ends with `pi(10^8) = 5,761,455 (steps: legendre 2,194,699, table 614,552, meissel 108,184)`.
- `primepi 16` exits 1 naming `--yes` and writes no file.
- Edge cases: N = 1, the largest N of each method and one above it, `--smoke` with each other option, a closed stdout, a full disk, end of input at the prompt, `RAYON_NUM_THREADS=1`.
- The orchestrator does V1, V2, V4 and V6 on `workstation`, one run at a time, between Task 4 and Task 5, and V5 with a fresh reader after Task 5.

---

### Task 1: The three counting functions, on one thread

```yaml-task
id: 1
description: Render the crate and write legendre, table and meissel with their tests
role: executor
model: sonnet
tdd: required
requirements: [R4, R5, R6, R7, R8]
acceptance:
  - cmd: cd primepi/primepi-rs && cargo fmt --check && cargo clippy --all-targets -- -D warnings
    exit_code: 0
  - cmd: cd primepi/primepi-rs && cargo nextest run --lib
    exit_code: 0
max_retries: 3
files_touched:
  - scripts/render_crate_files.py
  - primepi/primepi-rs/Cargo.toml
  - primepi/primepi-rs/Cargo.lock
  - primepi/primepi-rs/Makefile
  - primepi/primepi-rs/install_deps.sh
  - primepi/primepi-rs/rustfmt.toml
  - primepi/primepi-rs/.config/nextest.toml
  - primepi/primepi-rs/src/lib.rs
  - primepi/primepi-rs/src/main.rs
  - primepi/primepi-rs/benches/primepi.rs
  - .github/workflows/primepi-rs.yml
  - .github/workflows/release-primepi-rs.yml
depends_on: []
```

**Interfaces, produced for later tasks:** `pub fn legendre(x: u64) -> (u64, u64)`, `pub fn table(x: u64) -> (u64, u64)`, `pub fn meissel(x: u64) -> (u64, u64)` (count, steps); `pub fn sieved_to(method: Method, x: u64) -> u64`; `pub enum Method { Legendre, Table, Meissel }`; `pub const SMOKE_SIZE: u64 = 6;` and `pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(16);`, one line each, before the test module.

- [ ] Add `primepi` to `CRATES` and render. Copy `factorial-rs/Cargo.toml`, version `0.2.0`, without `rug`. `src/main.rs` holds an empty `fn main() {}` for now. `benches/primepi.rs` measures each method at 10^8.
- [ ] One behaviour at a time, a failing test first. x = 0, 1, 2, 3 and 4, then the example of 100, then the sieve comparison.
- [ ] `legendre` and `meissel` share the recursion and differ in the lookup rule. `primes`, `pi` and `look_up` are the fields of a struct `Recursion`, so that no function has more than four arguments. `i` counts from 0, so it is also the number of primes before `p`:

```rust
/// phi(z, i) and its steps, for the term of the prime p, where p <= z.
fn term(&self, z: u64, i: usize, p: u64) -> (u64, u64) {
    if self.look_up && z < p * p {
        // Survivors of the first i primes: 1 and the primes from p to z.
        return (u64::from(self.pi[z as usize]) + 1 - i as u64, 1);
    }
    self.phi(z, i)
}

fn phi(&self, y: u64, b: usize) -> (u64, u64) {
    let (mut rest, mut steps) = (y, 1);
    for (i, &p) in self.primes[..b].iter().enumerate() {
        let z = y / p;
        if z < p {
            // This term and every later one is 1.
            rest -= (b - i) as u64;
            break;
        }
        let (count, more) = self.term(z, i, p);
        rest -= count;
        steps += more;
    }
    (rest, steps)
}
```

- [ ] `pi` is a `Vec<u32>`: meissel keeps one count for every number sieved, 464 million of them at N = 13.
- [ ] `table` as in `primepi.py`, with `small` and `large` as `Vec<u64>`.
- [ ] Tests: each method equals a sieve count for every x from 0 to 10,000 and at p² and p³ ± 1 for p up to 97; proptest on random x up to 10^6; steps at 10^6, 10^7 and 10^8 (R7); table and meissel at 10^10 give 455,052,511; `sieved_to` for each method at 0, 1, 8, 100 and 10^6; the constants.
- [ ] Commit `feat(primepi-rs): count primes by three methods`.

### Task 2: Threads

```yaml-task
id: 2
description: Split the table's passes into blocks and run them and the top terms of the recursions with rayon
role: executor
model: sonnet
tdd: required
requirements: [R23]
acceptance:
  - cmd: cd primepi/primepi-rs && cargo fmt --check && cargo clippy --all-targets -- -D warnings
    exit_code: 0
  - cmd: cd primepi/primepi-rs && cargo nextest run --lib
    exit_code: 0
  - cmd: '! grep -rn "unsafe" primepi/primepi-rs/src'
    exit_code: 0
max_retries: 3
files_touched:
  - primepi/primepi-rs/Cargo.toml
  - primepi/primepi-rs/Cargo.lock
  - primepi/primepi-rs/src/lib.rs
depends_on: [1]
```

**The table.** In the pass for p, cell k reads cell k·p, or a small cell, whose turn comes later. So the cells from a to a·p − 1 read only from a·p on. The small cells go from the top: cell v reads ⌊v/p⌋, so a block ends where its lowest cell is above every cell it reads.

```rust
/// Cells that one thread updates at a time.
const PIECE: usize = 4096;

/// The blocks of large[1..end], in order: from a up to a * p.
fn large_blocks(p: usize, end: usize) -> Vec<Range<usize>> {
    let mut blocks = Vec::new();
    let mut a = 1;
    while a < end {
        let b = end.min(a * p);
        blocks.push(a..b);
        a = b;
    }
    blocks
}

/// The blocks of small[start..end], from the top down.
fn small_blocks(p: usize, start: usize, end: usize) -> Vec<Range<usize>> {
    let mut blocks = Vec::new();
    let mut hi = end;
    while hi > start {
        let lo = start.max((hi - 1) / p + 1);
        blocks.push(lo..hi);
        hi = lo;
    }
    blocks
}
```

- [ ] Pin both functions first: `large_blocks(2, 8)` is `[1..2, 2..4, 4..8]`, `(3, 6)` is `[1..3, 3..6]`, `(5, 1)` is empty; `small_blocks(2, 4, 11)` is `[6..11, 4..6]`, `(2, 4, 5)` is `[4..5]`, `(3, 9, 9)` and `(3, 9, 5)` are empty. A second test checks on many (p, end) that the blocks cover the cells once and that no cell reads its own block.
- [ ] Update a block: `split_at_mut(block.end)` for the large cells (the reads are behind the split) and `split_at_mut(block.start)` for the small ones (the reads are before it), then `par_chunks_mut(PIECE)`. Always hand the block to rayon: no comparison decides whether to use threads.
- [ ] The recursions: the terms at the top are independent. `x` minus the sum of `term(x / p, i, p)` over all primes up to √x, with `par_iter().enumerate()`. No term ends the sum early there, because x / p ≥ p.
- [ ] Same result for 1 and 4 threads: run each method at 10^10 (legendre at 10^8) with `pool.install` in a pool of 1 and of 4, and require the same count and steps. At 10^10 the longest block of the table has 50,000 cells, which is more than 12 pieces. Assert that it has at least four, so that a larger `PIECE` cannot empty the test.
- [ ] More than one thread: each method gets an inner function with an extra argument `seen: &(impl Fn() + Sync)`, called once for each piece or top term; the public function passes `&|| ()`. The test's `seen` records the thread and waits, with a `Condvar` and a limit of 20 s, until a second thread has come. Require at least two threads in a pool of 4. Break it once by replacing `par_iter` with `iter`, see it fail, and report that.
- [ ] Commit `feat(primepi-rs): use all cores`.

### Task 3: Rows, files and the command line

```yaml-task
id: 3
description: Write the method file and the comparison file and the command line around them
role: executor
model: sonnet
tdd: required
requirements: [R1, R2, R3, R10, R11, R12, R13, R14, R15]
acceptance:
  - cmd: cd primepi/primepi-rs && cargo fmt --check && cargo clippy --all-targets -- -D warnings
    exit_code: 0
  - cmd: cd primepi/primepi-rs && cargo nextest run
    exit_code: 0
max_retries: 3
files_touched:
  - primepi/primepi-rs/Cargo.toml
  - primepi/primepi-rs/Cargo.lock
  - primepi/primepi-rs/src/lib.rs
  - primepi/primepi-rs/src/main.rs
depends_on: [2]
```

- [ ] `enum Mode { One(Method), Compare }` with `largest(mode) -> u64` and `yes_from(mode) -> Option<u64>`: table 16 and `LARGE_RUN_THRESHOLD`, legendre 13 and none, meissel 13 and none, compare 13 and `Some(13)`. Pin all eight values. `needs_yes(mode, n)` decides without counting, and is tested at each limit and one below it.
- [ ] The text: `x` left-aligned in 5, `error` right-aligned in 9, `sieved to` in 15, every other column in 19, two spaces between. The estimate is `x as f64 / (k as f64 * 2.302585092994046)`, shown without decimals; at 10^16 it is `271,434,051,189,532`. The error is `{:+.2}%`.
- [ ] `run` and `try_run` as in `factorial-rs/src/main.rs`: save first, then show; `status` drops a lost progress line; `cannot_write` names the file. `Elapsed: <s> s` is the last line on stderr.
- [ ] Clap: `size: Option<i64>` with `allow_negative_numbers`; `--method` as a value enum; `--compare` conflicts with `--method`; `--smoke` conflicts with the size, `--method` and `--compare`.
- [ ] Messages exactly as in the spec: the range (R11), `Error: <n> is a large run; pass --yes to proceed.`, the prompt `Enter SIZE (N, counts the primes up to 10^N, 1-<max>): `, and `internal error: the methods disagree at 10^<k>: legendre <a>, table <b>, meissel <c>` with commas in the counts and exit 3.
- [ ] `compare_rows` takes the three methods as an argument, so that a test can pass one that returns a wrong count. No file is written then.
- [ ] `fn pool_for(compare: bool, err) -> ThreadPool`: all cores, or the current thread alone for `--compare`. It falls back to the current thread when the system refuses the threads, as `pool_or_serial` in factorial-rs. `main` runs `run` inside it. Tests: `pool_for(true)` has one thread, and a comparison run in it records one thread id; `pool_for(false)` has as many as rayon's default.
- [ ] A test of a refusal gives `run` a writer that accepts only the refusal, so that a broken refusal stops at once. Prove it once by breaking the refusal at N = 13 with `--compare`, not at 16.
- [ ] Commit `feat(primepi-rs): write the tables and add the command line`.

### Task 4: The binary, the fixtures and the contract

```yaml-task
id: 4
description: Test the real binary, compare its files with the Python ones byte for byte, and pass the CLI contract
role: executor
model: sonnet
tdd: required
requirements: [R14, R16, R17]
acceptance:
  - cmd: make -C primepi/primepi-rs test
    exit_code: 0
  - cmd: python3 -m unittest tests.test_primepi_fixtures_sync
    exit_code: 0
  - cmd: bats tests/scripts/primepi.bats
    exit_code: 0
max_retries: 3
files_touched:
  - primepi/primepi-rs/src/main.rs
  - primepi/primepi-rs/tests/cli.rs
  - primepi/primepi-rs/tests/fixtures/table.txt
  - primepi/primepi-rs/tests/fixtures/legendre.txt
  - primepi/primepi-rs/tests/fixtures/meissel.txt
  - primepi/primepi-rs/tests/fixtures/compare.txt
  - tests/test_primepi_fixtures_sync.py
  - tests/scripts/primepi.bats
  - .github/workflows/scripts.yml
depends_on: [3]
```

- [ ] `tests/cli.rs`: the four files at N = 6 equal the fixtures; the refusals at 16 and at 13 with `--compare` (read stderr first and kill the program at any other line); `--smoke`; a full stdout and a full stderr (`/dev/full`, `#[cfg(target_os = "linux")]`), the second at a size that prints progress; exit 2 for an unknown method; `RAYON_NUM_THREADS=1` gives the same file.
- [ ] The fixtures come from the Python texts in `primepi/test_primepi.py`, not from the Rust program.
- [ ] `tests/test_primepi_fixtures_sync.py` as `tests/test_pfactor_corpus_sync.py`: it fails when a fixture and the Python text differ. Show that by changing one byte. Add the fixtures and `primepi/test_primepi.py` to the paths of `scripts.yml`.
- [ ] `tests/scripts/primepi.bats`: the Rust cases, exact exit codes, skipped when the binary is absent or older than its source.
- [ ] Commit `test(primepi-rs): check the binary and its files`.

### Orchestrator, between Task 4 and Task 5: measure

- [ ] V1 on `workstation`, one run at a time, load below 1.3: each method in Rust from N = 8 to its largest, three runs each, on 1 and on all threads; each method at its largest N on 1, 4, 8, 16 and 32 threads; `--compare` from 10 to 13; Python as in the README. Keep the raw `/usr/bin/time -v` output.
- [ ] Try `PIECE` at 1,024, 4,096, 16,384 and 65,536 for table at N = 12 to 15. Take the fastest; on a tie keep 4,096. If a block of fewer than `PIECE` cells costs time, amend the spec's text about always using rayon and split with a function of its own that has pinned values.
- [ ] Set each `--yes` limit from the measured times. If one differs from the expected value, change the constant, its test and the texts.
- [ ] V2: each method at its largest N equals OEIS A006880. V4: the Python and Rust files are equal for every N that both allow without `--yes`.

### Task 5: The README compares both languages

```yaml-task
id: 5
description: Put the Rust figures and the threads into the README, commit the raw measurements, and correct three texts
role: executor
model: sonnet
tdd: required
requirements: [R18, R19, R20, R21]
acceptance:
  - cmd: python3 -m unittest tests.test_primepi_readme tests.test_project_readmes
    exit_code: 0
  - cmd: python3 scripts/check_project_readmes.py primepi
    exit_code: 0
  - cmd: test -s docs/superpowers/evidence/readme-performance/primepi.txt
    exit_code: 0
max_retries: 3
files_touched:
  - primepi/README.md
  - primepi/CLAUDE.md
  - primepi/primepi-rs/CLAUDE.md
  - docs/adr/0064-primepi-methods-and-default.md
  - tests/test_primepi_readme.py
  - docs/superpowers/evidence/readme-performance/primepi.txt
depends_on: [4, 6]
```

- [ ] Input: the orchestrator's measurements, as a file named in the dispatch. Do not measure or estimate a figure.
- [ ] The README says for each language which method is fastest at which size. The order is not the same: the Python program has meissel ahead up to N = 10, and the probes had the Rust table ahead from 10 up. Give the measured reason (the sieve and the time per step, on one thread) or say that it was not measured.
- [ ] A table of its own shows what threads change: the time on 1 thread and on all cores, and the times on 4, 8 and 16. Every time names its number of threads.
- [ ] "Which one to choose" gives a size and a reason for each method, now with the reach of Rust: 16, 13 and 13.
- [ ] Extend the README test, red first: the largest N of each language, and every step count that the new text gives and that takes under a second to compute. Pin the others from the V2 runs.
- [ ] Commit the raw output with the header lines of the other files in that folder (ADR-0054, Decision 4), and name it in the caption of the times.
- [ ] Correct three texts: ADR-0064 and the docstring of `tests/test_primepi_readme.py` say "or the step counts that the prose rounds or repeats" and must say "or the other step counts"; `primepi/CLAUDE.md` says that the mutation folder holds only the module and its test, and it also holds `cosmic-ray.toml` and `mutants-equivalent.toml`.
- [ ] Commit `docs(primepi): compare the methods in both languages`.

### Task 6: Register the crate

```yaml-task
id: 6
description: Add the crate wherever the repository lists its crates and turn the root suites green
role: executor
model: sonnet
tdd: required
requirements: [R9, R22]
acceptance:
  - cmd: make lint
    exit_code: 0
  - cmd: make test-hooks
    exit_code: 0
  - cmd: make test-python
    exit_code: 0
  - cmd: python3 scripts/claude_md_budget.py HEAD
    exit_code: 0
max_retries: 3
files_touched:
  - .github/workflows/benchmarks.yml
  - .github/workflows/release-sbom-monitor-schedule.yml
  - .github/workflows/scripts.yml
  - scripts/pre-commit
  - scripts/pre-push
  - scripts/cargo-deny-all.sh
  - scripts/check_project_readmes.py
  - tests/scripts/pre_push.bats
  - tests/scripts/crate_build_target.bats
  - tests/test_crate_uniformity.py
  - tests/test_linux_only_rust.py
  - tests/test_mutants_exclusions.py
  - tests/test_release_workflows.py
  - tests/test_rust_ci_jobs.py
  - tests/test_rust_smoke_sizes.py
  - primepi/primepi-rs/CLAUDE.md
  - primepi/primepi-rs/Cargo.toml
  - primepi/primepi-rs/Cargo.lock
  - primepi/primepi-rs/src/main.rs
  - primepi/README.md
  - README.md
  - CLAUDE.md
  - AGENTS.md
depends_on: [4]
```

- [ ] This task runs before Task 5, while the measurements run. In `primepi/README.md` it adds only what a root test asks for, such as the badges of the crate. No figure and no comparison.
- [ ] `scripts/pre-push`: a push that changes only the fixtures or `primepi/test_primepi.py` runs the root suite, as for the pfactor corpus. A test in `pre_push.bats` shows it.
- [ ] List the places with `git grep -lE 'pfactor-rs|pfactor/pfactor'` and `git grep -lw zeta`, both without `docs/` and the project's own folder. Commit the crate before running the suites: several tests read `git ls-files`. A test file outside the list that holds a crate count is in scope; name it in the report.
- [ ] The root README: the project tables, the counts written as words, and the "Rust CLI contract" section with the limits of `primepi` (16, and 13 with `--compare`).
- [ ] Root `CLAUDE.md` has 29,996 of 30,000 bytes. "`primepi/` Python" becomes "`primepi/` Python+Rust" (5 bytes more). Pay for it by shortening "Guidance for Claude when working in this repository." to "Guidance for Claude in this repository.", which loses no rule.
- [ ] Run `make test-hooks` and `make test-python` side by side, so that the failures of one do not hide the other's.
- [ ] Commit `chore(primepi-rs): register the crate`.

### Orchestrator, after Task 6

- [ ] `make -C primepi/primepi-rs mutants`: no mutant missed (V3). A true equivalent goes into `.cargo/mutants.toml` with its reason; the operator then merges the PR.
- [ ] `cargo tarpaulin --fail-under 90` in the crate.
- [ ] V5 with a reader who has seen neither the spec nor the code. V6: check each reason in the README against its measurement.
- [ ] Phase 3: `finishing-a-development-branch`.
- [ ] After the merge: mark this plan Done, and start the LMO spec.

## Non-goal check

One reviewer read this plan and the four non-goals only, 2026-12-30: N1 to N4 CLEAR. LMO is named in the last step as a later spec, and no step builds it. The named crates were checked against the sibling manifests: `rayon`, `clap`, `tempfile`, `proptest` and `criterion` are all in `descartes-rs/Cargo.toml`.
