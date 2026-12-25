# Uniform Rust CLI Contract and Cargo.toml Shape for the 11 Crates

- **Date:** 2026-10-25
- **Status:** Approved
- **Approved:** 2026-10-26
- **Related:**
  - ADR-0030 (one CLI contract for the Python programs);
  - ADR-0032 (per-project files rendered from templates);
  - spec `2026-10-25-uniform-project-cli-and-python-files-design.md`, which deferred the Rust half;
  - Backlog row "Uniform CLI contract for the 11 Rust binaries".

## Problem

The operator rule (2026-10-24) is that all 11 projects are treated the same, all of the time.
The 8 Python programs now share one CLI contract, checked by `scripts/cli_contract.py`
(math#171). The 11 Rust binaries do not, and their `Cargo.toml` files are hand-maintained.

Measured on master `d79192c` by reading every `src/main.rs`, `src/lib.rs` and `Cargo.toml`:

- **Interactive prompts remain.** 9 of the 11 binaries still have `read_line` calls:
  pi 12, e 12, fib 14, sq 13, prime 12, factorial 10, perfect-numbers 3, goldbach 1, collatz 1;
  twin-primes and amicable have 0. A run with no argument waits on stdin, the defect ADR-0030
  removed from the Python programs.
- **Argument handling differs.** factorial parses its arguments by hand. The other 10 use
  clap, but their positional argument has four different names (`n`, `exponent`, `digits`, `N`)
  and differing optionality: amicable and twin-primes require it, the other 8 take an `Option`.
- **`Cargo.toml` differs where it should not.**
  - sq has no `[profile.release]`, so its release build lacks the `lto = "thin"` and
    `codegen-units = 1` the other 10 use.
  - factorial has no `clap` dependency.
  - The profile lines are formatted three ways.

  The `[dependencies]` tables differ legitimately (`rug`, `rayon`, `clap` features).
- **Local tests run one crate at a time, or not at all.**
  - `scripts/pre-push` runs `make -C <dir> test` for each changed sub-project in turn.
  - With more than 6 changed sub-projects it skips every local suite ("too many for macOS
    process isolation") and leaves the push to CI. P2, which changes all 11 crates, would push
    with no local test run.
  - No root target tests all 11 crates. Within a crate, cargo and nextest already use every core.
- **Two binaries deadlocked; fixed separately.** pi-rs, prime-rs and e-rs held `stderr.lock()` in
  `main()` while a progress thread called `eprint!`, so any run whose compute outlasted the first
  200 ms tick hung (`pi 5000000`, `prime 9`). math#175 fixed it before this spec's work began. The
  other 8 crates still lock stderr in `main()` but spawn no printing thread.
- **Fixed separately while this spec was in review.**
  - math#176: progress threads slept 200 ms before checking whether work was done, so pi's and
    e's 256-case property test took 51 s.
  - math#177: CI compiled nextest, tarpaulin and machete from source in every job, about 490 s
    of an 884 s test job. Tools are now prebuilt, coverage runs as a parallel job, and bats runs
    in parallel.
- **No test is bounded in time.** `.config/nextest.toml` (rendered from
  `scripts/crate_templates/nextest.toml`) sets no `slow-timeout`. The 51 s test passed for five
  months, and a mutation that deleted a progress thread's shutdown signal hung every affected
  test until it was killed. In CI that would wait for GitHub's 360-minute job timeout.
- **Two crates have no crate `CLAUDE.md`.** pi-rs and prime-rs are documented in
  `pi/CLAUDE.md` and `prime/CLAUDE.md`; the other 9 crates have `<crate>-rs/CLAUDE.md`.

The deferred Backlog row said the contract "needs a consumer first, such as a contract-smoke step
in CI". This spec supplies that consumer: the rendered Rust Makefile's `test` target, which every
`<crate>-rs.yml` CI job runs.

## Design

### Contract

The contract is ADR-0030's, applied unchanged to every Rust binary.

- `<bin> SIZE [--show] [--yes]` runs at SIZE and never reads stdin.
- `<bin> --smoke` runs at `SMOKE_SIZE`.
- With `LARGE_RUN_THRESHOLD` set, a SIZE at or above it without `--yes` exits 1 with a message
  naming `--yes`, before writing any file. With `--yes`, or below the threshold, the run proceeds.
- With no arguments and a stdin that is not a terminal (`std::io::IsTerminal`), the binary prints
  clap's usage and exits 2.
- With no arguments and a terminal stdin, it asks once for SIZE.
  - On EOF it prints an empty line, then
    `Error: no input; pass SIZE as an argument (e.g. <bin> <SMOKE_SIZE>).`, and exits 1.
  - An answer that fails validation exits 1 with the same validation message as the argument path.
- `--show` prints the result lines before the summary. Without it, no result line reaches stdout.
- SIZE keeps its current meaning in every crate:
  - digits for pi and e;
  - n for factorial;
  - the exponent N of 10^N for the other 8.

  Existing range checks stay.

Each crate's `src/lib.rs` declares two constants, and a test in that crate pins both:

```rust
pub const SMOKE_SIZE: u64 = 10_000;
pub const LARGE_RUN_THRESHOLD: Option<u64> = Some(100_000_001);
```

The type is `u64` in every crate; each `main.rs` converts it to its own SIZE type.

**In-process shape.** Each crate's CLI logic lives in one function, called by a thin `main()`:

```rust
pub fn run(
    cli: Cli,
    stdin_is_tty: bool,
    input: impl BufRead,
    out: impl Write,
    err: impl Write,
    dir: &Path,
) -> i32
```

All 11 crates' current `run` already takes `err` and an output directory (amicable takes the output
path), so tests stay hermetic: files go to a temp dir and stderr is a buffer.

`main()` parses `Cli` and passes:
- `std::io::stdin().is_terminal()` and the locked stdin;
- unlocked `std::io::stdout()` and `std::io::stderr()`, which lock per write;
- the current directory.

It then exits with the returned code. Holding a lock across `run` is the math#175 deadlock wherever
a thread prints. It stays excluded from coverage (`tarpaulin_include`), as `main()`
is in all 11 crates today. Unit tests call `run` directly for every contract path, including the
terminal prompt and its EOF, which the subprocess harness cannot reach.

This keeps coverage measurable. CI runs `cargo tarpaulin` without `--follow-exec`, so tests that
spawn the binary add no coverage. Today the 9 prompting crates get their `main.rs` coverage from
in-process `io::Cursor` tests, which R14 removes.

**SMOKE_SIZE values:**

| Crates | SMOKE_SIZE |
| ------ | ---------- |
| amicable, collatz | 5 |
| e, pi | 10000 |
| factorial | 1000 |
| fib | 3 |
| perfect-numbers | 6 |
| sq | 1 |
| prime, goldbach, twin-primes | 3 |

The first 8 equal their Python twins (ADR-0030). The Rust-only crates have no benchmark recipe to
borrow from, and 3 is valid in all three ranges.

**LARGE_RUN_THRESHOLD** is set per binary from a measurement on `claude`, taken after that binary's
rewrite in its own P2 task, so the measured code is the code that ships.
- **Definition:** the smallest SIZE whose release-build run takes more than 60 s wall-clock or
  8 GiB maximum resident memory, or `None` when the crate's own range check rejects every SIZE
  that large.
- **Probe:** each run uses `timeout 61` and `/usr/bin/time -v`, which reports wall-clock, maximum
  resident set size and CPU time. There is no `ulimit -v`: it caps virtual size, and the rayon crates
  reserve several GiB of address space at small sizes (`pi 100000` measured at 3.38 GB virtual on
  48 threads).
- **Evidence for a timed-out probe:** the probe must show CPU time near 61 s × the thread count it
  used, so a hang cannot pass as a slow run.

The task records SIZE, wall-clock, max RSS and CPU time as an amendment and pins the value in R4's
test.

### One harness

`scripts/cli_contract.py` gains a Rust mode, `cli_contract.py --rust <crate-dir>`:

- **Constants.** It reads `SMOKE_SIZE` and `LARGE_RUN_THRESHOLD` from `<crate-dir>/src/lib.rs`
  with a strict pattern for the two declarations above. A missing, duplicated or unparsable
  declaration raises `ContractConfigError`, which exits 2.
- **Program.** It runs `<target-dir>/debug/<crate>`, with `<target-dir>` taken from
  `cargo metadata --format-version 1 --no-deps` so an exported `CARGO_TARGET_DIR` is honoured.
  The rendered `test` target runs `cargo build` immediately before the harness, so the binary is
  always built from the tree under test. Freshness must not depend on cargo building binaries only
  for integration tests. A missing binary exits 2 and names `cargo build`.
- **Cases.** The six-case matrix, its checks, the open-stdin pipe, the process-group kill and the
  concurrency are unchanged. Only the argv prefix differs between the two modes.

The Python mode's interface (`cli_contract.py <module.py>`) is unchanged.

**The consumer.** `scripts/crate_templates/Makefile`'s `test` target runs `../../scripts/rust-check.sh
test`, then `cargo build`, then `python3 ../../scripts/cli_contract.py --rust .`. It is
rendered into all 11 crate Makefiles, so every `<crate>-rs.yml` CI job runs it. 

The pre-push hook's `RUN_CLI_CONTRACT` arm runs on pushes that touch `scripts/cli_contract.py`.
It adds `tests/test_cli_contract_harness.py`, which covers both modes with fixture programs, and
still runs the harness over the 8 Python CLIs. It does not run the 11 binaries:
- a push that touches only the harness has built nothing;
- in a fresh worktree there is no binary to run;
- in an old worktree the binary is stale.

The 11 binaries are checked where they are built fresh: each crate's `make test` in CI.

### `Cargo.toml` shape

`tests/test_crate_uniformity.py` parses all 11 `Cargo.toml` files with `tomllib` and requires:

- the same `[package]` keys and values in all 11, apart from `name` and `description`;
- `name` equal to the crate directory without `-rs`;
- identical `[profile.release]`, `[lints.rust]`, `[lints.clippy]` and `[dev-dependencies]` tables;
- exactly one `[[bin]]`, named after the directory;
- a `clap` entry in `[dependencies]` with the same version and `features` in all 11.

Other `[dependencies]` entries may differ.

The fixes:

- sq gains the shared `[profile.release]`;
- factorial gains clap (its CLI rewrite is in P2);
- the profile formatting converges.

### Parallel local tests

**Pre-push.** `scripts/pre-push` runs the changed sub-projects' `make test` concurrently:
- `xargs -P "${PRE_PUSH_JOBS:-8}"`, each run with `< /dev/null`;
- each sub-project's output goes to its own log file in a temp directory;
- each job writes its own exit status to a status file, and the hook reads those files rather than
  xargs's exit code. xargs reports 123, 124 or 125 for different child failures, and stops
  starting new jobs on 255.
- a sub-project with no status file counts as `FAIL` (a killed or crashed job);
- the hook prints one `ok`/`FAIL` line per sub-project and each failing log in full, then exits 1
  if any failed.

The hook's `set -e` must not abort before the logs print.

The job count is fixed rather than `$(nproc)`, because the suites already fan out inside
themselves through `ProcessPoolExecutor` and rayon. The default is 8: every development machine is
workstation-class (`claude` has 48 threads, the Studio 20).

**The "more than 6 changed: skip" rule is removed, on a measurement.** It existed for a macOS
`resource_tracker` hang (`aba0ac2`). On the Mac Studio (macOS 27.0.1, Python 3.14.8), on a clean
clone of master `7ebf29b`, the 8 Python suites ran 4 at a time:
- no suite hung (exit 124 never occurred), and the whole run took 9 s;
- 0 `resource_tracker` processes remained afterwards;
- the only failures were pi and e. They failed run alone too, and were a separate spawn-precision
  bug, fixed in math#174.

On `claude`, all 11 crates' `make test` ran 4 at a time from a cold `CARGO_HOME` in 99 s.

Concurrent cargo runs share the per-checkout `CARGO_HOME`; cargo's own package-cache lock
serialises the downloads, which is the intended behaviour, not a deadlock.

**Root target.** A root `make test-rust` runs all 11 crates' `make test` the same way, with
`JOBS` defaulting to 8.

The CI layout is unchanged: each crate already runs as its own concurrent workflow.

### Bounded tests

The rendered `.config/nextest.toml` sets a `slow-timeout` with `terminate-after` on the default
profile, so the `ci` profile inherits it. A test that hangs, or runs far past the slowest test
today, then fails by name instead of passing slowly or hanging the job.

The bound is `slow-timeout = { period = "15s", terminate-after = 3 }`, which kills a test at 45 s.
It was sized from JUnit timings on master `815dae0`, and from the `test-metrics-<crate>-rs`
artifacts of every green CI run after math#176:

| Run | e | pi | prime | Others |
| --- | --- | --- | --- | --- |
| `claude` | 6.07 s | 4.12 s | 0.72 s | ≤ 0.13 s |
| CI, `ubuntu-latest` (4 vCPU, max over green runs) | 9.18 s | 6.69 s | 1.68 s | — |
| 8 crates running concurrently | 6.58 s | 4.68 s | 1.10 s | — |

The slowest test in each of e, pi and prime is math#175's deadlock regression test. CI is the
slowest machine, and 45 s is 4.9× its slowest test (9.18 s). The P1 task measures the Mac Studio before committing, and records it as an amendment.
If any machine's slowest test exceeds 15 s, the bound grows to keep 3× headroom. P2 re-measures
CI after the R16 rewrites.

`retries = 2` in the `ci` profile does not soften the bound, because a hung test hangs on every
retry. cargo-mutants runs `cargo test`, not nextest, so the bound never applies to mutation runs;
their timeouts stay with `--timeout-multiplier`.

nextest's bound does not reach the parallel `Coverage <crate>` job, because tarpaulin runs the
tests itself. So the rendered `ci.yml` gives that job `timeout-minutes: 30`, about 7× its slowest
run today (pi-rs 224 s, e-rs 245 s on math#177). A hang there then fails within 30 minutes instead
of waiting 360.

### Crate CLAUDE.md

pi-rs and prime-rs get `<crate>-rs/CLAUDE.md`, matching the other 9 crates:

- pi's Rust sections move out of `pi/CLAUDE.md`;
- `prime/CLAUDE.md` moves to `prime/prime-rs/CLAUDE.md`, leaving a pointer.

A test requires `<crate>-rs/CLAUDE.md` in all 11 crates.

## Delivery

| PR | Contents |
| -- | -------- |
| **P1** | The `Cargo.toml` shape test and the fixes it requires: sq's profile, factorial's clap entry, formatting. The crate `CLAUDE.md` test and the two moves. Concurrent pre-push sub-project tests and the root `make test-rust` target. The nextest `slow-timeout` bound and the coverage job's time limit. |
| **P2** | Threshold measurements; harness Rust mode and its tests; the 11 CLI rewrites, each with its constants test; the Makefile template line rendered to 11; the pre-push arm; ADR-0033. |

P2 lands all 11 crates in one PR, so no window has some binaries on the contract and others off.
Its CLI rewrites are independent per-crate tasks that can run in parallel.

## Non-goal rationale

- **No Cargo workspace.** A root workspace would put the shared profile and lints in one place,
  but it replaces 11 `Cargo.lock` files with one and changes every Rust workflow, release
  workflow, `cargo-mutants` run and the Renovate config. The test-enforced shape gets uniformity
  without that churn.
- **`.cargo/mutants.toml` stays per-crate.** It exists in 4 crates and holds per-crate
  equivalent-mutant exclusions: data, not configuration.

### Mutation exclusions

Each `exclude_re` in the 4 `.cargo/mutants.toml` files pins a `src/<file>.rs:<line>:<col>`
position, and R4 and R14 move those lines. A stale pattern fails silently:
- the excluded mutant comes back as "missed";
- survivors are green in `mutation-classify.sh`, so no issue is filed.

P2 re-anchors every pattern after the rewrites and checks them with `cargo mutants --list`.

The rendered `mutants` recipe (`scripts/crate_templates/Makefile`) then checks the patterns before
every mutation run. It lists all mutants with `cargo mutants --list --no-config` (the configured listing already drops excluded mutants, so checking against it would always fail), verifies each `exclude_re` matches at least one, and
fails naming any stale pattern. Every mutation run therefore fails loudly instead of silently
re-admitting equivalents: the monthly workflow, `mutation-pr` and local `make mutants`.

A root test only placed on the push path would run where the drift does not happen. A `lib.rs`
edit runs only the crate suite, and `scripts.yml` does not install cargo-mutants.

## Requirements

- **R1.** `[P1]` `tests/test_crate_uniformity.py` fails when any of the 11 `Cargo.toml` files differs from the others in `[package]` keys and values (other than `name` and `description`), `[profile.release]`, `[lints.rust]`, `[lints.clippy]`, `[dev-dependencies]` or the `clap` dependency entry, or lacks exactly one `[[bin]]` named after its directory.
- **R2.** `[P1]` All 11 `Cargo.toml` files pass R1's test, including sq (gains the shared `[profile.release]`) and factorial (gains the shared `clap` entry).
- **R3.** `[P1]` Every crate has `<crate>-rs/CLAUDE.md`, a test requires it for all 11, and the Rust sections of `pi/CLAUDE.md` and the content of `prime/CLAUDE.md` move into `pi/pi-rs/CLAUDE.md` and `prime/prime-rs/CLAUDE.md`.
- **R4.** `[P2]` Every crate's `src/lib.rs` declares `pub const SMOKE_SIZE: u64` and `pub const LARGE_RUN_THRESHOLD: Option<u64>`, with the SMOKE_SIZE values in the Design table and the LARGE_RUN_THRESHOLD values recorded by R5, and a test in each crate pins both.
- **R5.** `[P2]` After each binary's rewrite, its LARGE_RUN_THRESHOLD is measured on `claude` as the smallest SIZE whose release run exceeds 60 s wall-clock or 8 GiB maximum resident memory, each probe under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, a timed-out probe counting only when its CPU time shows it was computing, or `None` when the crate's range check rejects every such SIZE; each value is recorded as an amendment to this spec with SIZE, wall-clock, max RSS and CPU time.
- **R6.** `[P2]` Every binary accepts `SIZE [--show] [--yes]` and `--smoke`, never reads stdin when SIZE or `--smoke` is given, and refuses a SIZE at or above a non-`None` LARGE_RUN_THRESHOLD without `--yes` by exiting 1 before writing any file, with a message naming `--yes`.
- **R7.** `[P2]` With no arguments, every binary exits 2 with clap's usage when stdin is not a terminal; when it is a terminal, an EOF at the single prompt prints an empty line, then `Error: no input; pass SIZE as an argument (e.g. <bin> <SMOKE_SIZE>).`, and exits 1.
- **R8.** `[P2]` Without `--show` no result line reaches stdout; with `--show` the result lines print before the summary.
- **R9.** `[P2]` factorial parses its arguments with clap.
- **R10.** `[P2]` `scripts/cli_contract.py --rust <crate-dir>` reads both constants from `<crate-dir>/src/lib.rs`, resolves the target directory with `cargo metadata`, exits 2 on a missing, duplicated or unparsable declaration or a missing `<target-dir>/debug/<crate>`, and runs the same six-case matrix as the Python mode against that binary; the Python mode's interface is unchanged.
- **R11.** `[P2]` `tests/test_cli_contract_harness.py` covers the Rust mode with fixture binaries or scripts for a conforming program and for each failing case, plus each `ContractConfigError` path.
- **R12.** `[P2]` `scripts/crate_templates/Makefile`'s `test` target runs `rust-check.sh test`, then `cargo build`, then `python3 ../../scripts/cli_contract.py --rust .`, rendered to all 11 crate Makefiles, and a test requires `tests/cli.rs` in all 11 crates.
- **R13.** `[P2]` The pre-push `RUN_CLI_CONTRACT` arm also runs `tests/test_cli_contract_harness.py`, runs no Rust binary, and `tests/scripts/pre_push.bats` covers both facts.
- **R14.** `[P2]` The `read_line`-based prompt paths other than R7's single prompt are removed from all 11 binaries, together with the tests that drove them through `io::Cursor`; their behaviour is covered by tests of the new paths.
- **R15.** `[P2]` ADR-0033 records the Rust contract as an extension of ADR-0030, and root `CLAUDE.md`, each crate's `CLAUDE.md` and the root `README.md` CLI table describe the new usage.
- **R16.** `[P2]` Every crate's CLI logic is a `pub fn run(cli, stdin_is_tty: bool, input: impl BufRead, out: impl Write, err: impl Write, dir: &Path) -> i32` called by a coverage-excluded `main()` that passes unlocked stdout and stderr, with in-process unit tests of every R6-R8 path, including the terminal prompt and its EOF, writing only into a temp dir.
- **R17.** `[P2]` After the rewrites, every `exclude_re` in the 4 `.cargo/mutants.toml` files is re-anchored, and the rendered `mutants` recipe first verifies that each pattern matches at least one mutant listed by `cargo mutants --list --no-config`, failing with the stale pattern named; `tests/scripts/makefile.bats` covers a stale and a matching pattern.
- **R18.** `[P1]` `scripts/pre-push` runs the changed sub-projects' `make test` concurrently with `xargs -P "${PRE_PUSH_JOBS:-8}"`, stdin from `/dev/null`, one log and one status file per sub-project; a missing status file counts as FAIL; it prints one `ok`/`FAIL` line per sub-project and each failing log before exiting 1 if any failed, and no longer skips when more than 6 sub-projects changed; `tests/scripts/pre_push.bats` covers a pass, a single failure among several, a job killed before writing its status, and the 7-or-more case asserting all 7 `make` calls ran.
- **R19.** `[P1]` A root `make test-rust` target runs all 11 crates' `make test` concurrently with `JOBS` defaulting to 8, exits non-zero if any fails, and `tests/scripts/makefile.bats` covers it.
- **R20.** `[P1]` `scripts/crate_templates/nextest.toml` sets `slow-timeout = { period = "15s", terminate-after = 3 }` on the default profile, rendered to all 11 crates (widened only to keep 3× headroom over the slowest test measured on `claude`, the Mac Studio and 4-CPU CI, recorded as an amendment), the rendered `ci.yml` coverage job sets `timeout-minutes: 30`, and a test fails if either bound is removed.
- **R21.** `[P2]` The `math-new-cli` skill (ai-config `.claude/skills/math-new-cli/SKILL.md`) describes adding a project under this contract: rendered files from `scripts/crate_templates/`, the `run(cli, stdin_is_tty, input, out, err, dir)` shape, the two constants, and every list that hardcodes the project count.
- **V1.** `[P2]` Every `<crate>-rs.yml` CI run on P2 is green with the harness step present in its log.
- **V2.** `[P1]` `cargo tarpaulin` coverage stays at or above 90% for every crate on Linux CI after P1.
- **V3.** `[P2]` `cargo tarpaulin` coverage stays at or above 90% for every crate on Linux CI after P2.
- **V4.** `[P2]` After P2, `make test` passes for all 11 crates in a clean clone of master on `claude`.
- **V5.** `[P1]` After P1, `make test` passes for all 8 Python projects and all 11 crates on the Mac Studio (login shell, clean copy of the merged tree).
- **V6.** `[P2]` After P2, `make test` passes for all 8 Python projects and all 11 crates on the Mac Studio (login shell, clean copy of the merged tree).
- **N1.** No output file is renamed.
- **N2.** No binary changes what SIZE means.
- **N3.** No Cargo workspace is introduced.
- **N4.** No `.cargo/mutants.toml` file or `exclude_re` exclusion is added or removed.
- **N5.** No coverage floor is lowered.
- **N6.** No Python program file (`<project>/<module>.py`) changes.
- **N7.** No CI workflow job, step order or runner changes other than these, which are the spec's only CI-visible changes: the rendered Makefile's `test` and `mutants` recipes (R12, R17), the rendered `.config/nextest.toml` bound and the coverage job's `timeout-minutes` (R20).


## Amendments

- N7 -> No CI workflow job, step order or runner changes other than these, which are the spec's only CI-visible changes: the rendered Makefile's `test` and `mutants` recipes (R12, R17), the rendered `.config/nextest.toml` bound and the coverage job's `timeout-minutes` (R20), `scripts/cli_contract.py` added to the rendered `ci.yml` `paths:` so a harness change runs the 11 crate workflows, and `*/*-rs/Cargo.toml` and `*/*-rs/CLAUDE.md` added to `scripts.yml` `paths:` so the R1 and R3 tests run when those files change. — the plan's non-goal check found these three trigger paths CI-visible but unlisted; each exists so a new test or the harness actually runs where its subject changes
- R12 -> `scripts/crate_templates/Makefile`'s `test` target runs `rust-check.sh test`, then `rust-check.sh build` (a new mode running `cargo build` under the wrapper's `CARGO_HOME`), then `python3 ../../scripts/cli_contract.py --rust .`, rendered to all 11 crate Makefiles, and a test requires `tests/cli.rs` in all 11 crates. — a bare `cargo build` bypasses `rust-check.sh`'s `CARGO_HOME`, and alternating the two homes rebuilt the crate on every call (pi-rs, 4.7-8.0 s, measured by the planner)
- finding R4 (2026-10-26, reviewer both): NOT-BUILT — No src/lib.rs in the diff declares SMOKE_SIZE or LARGE_RUN_THRESHOLD, and no test pins them.
- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R5 (2026-10-26, reviewer both): NOT-BUILT — No binary rewrite or recorded LARGE_RUN_THRESHOLD measurement (SIZE, wall-clock, max RSS, CPU time) appears in the diff.
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-10-26, reviewer both): NOT-BUILT — No binary gains SIZE [--show] [--yes] / --smoke handling or a --yes refusal; factorial's Cli has only an optional positional n.
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-10-26, reviewer both): NOT-BUILT — No no-argument exit-2 / terminal-EOF 'Error: no input; pass SIZE as an argument' path appears in any binary.
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-10-26, reviewer both): NOT-BUILT — No --show gating of result lines appears in any binary.
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R10 (2026-10-26, reviewer both): NOT-BUILT — scripts/cli_contract.py is not in the diff; no --rust mode exists.
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R11 (2026-10-26, reviewer A): NOT-BUILT — tests/test_cli_contract_harness.py is not in the diff; no Rust-mode fixtures or ContractConfigError tests.
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R12 (2026-10-26, reviewer both): NOT-BUILT — scripts/crate_templates/Makefile, rust-check.sh build mode and a tests/cli.rs requirement test are absent from the diff.
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-10-26, reviewer both): NOT-BUILT — The pre-push RUN_CLI_CONTRACT arm only has comment edits; it does not run tests/test_cli_contract_harness.py and pre_push.bats adds no test for it.
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R14 (2026-10-26, reviewer both): NOT-BUILT — No read_line prompt paths or io::Cursor tests are removed from any binary.
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-10-26, reviewer both): NOT-BUILT — No ADR-0033 is in the diff, and the CLAUDE.md/README edits describe make test-rust and the pre-push runner, not the new SIZE/--show/--yes/--smoke usage.
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-10-26, reviewer both): NOT-BUILT — No crate gets pub fn run(cli, stdin_is_tty, input, out, err, dir) -> i32; factorial's run keeps its private generic io::Result<i32> signature.
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R17 (2026-10-26, reviewer both): NOT-BUILT — No .cargo/mutants.toml re-anchoring, no mutants-recipe stale-pattern check, and no makefile.bats coverage of it appear.
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R21 (2026-10-26, reviewer both): NOT-BUILT — The ai-config math-new-cli SKILL.md is not in the diff.
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R4 -> The `src/lib.rs` of every crate whose program takes a SIZE (all but clique and pfactor, see R22) declares `pub const SMOKE_SIZE: u64` and `pub const LARGE_RUN_THRESHOLD: Option<u64>`, with the SMOKE_SIZE values in the Design table, descartes 2 and zeta 2 and the LARGE_RUN_THRESHOLD values recorded by R5, and a test in each crate pins both. — operator decision 2026-12-23: all 15 crates join the contract; clique, descartes, pfactor and zeta were added after this spec
- R6 -> Every binary that takes a SIZE accepts `SIZE [--show] [--yes]` and `--smoke`, never reads stdin when SIZE or `--smoke` is given, and refuses a SIZE at or above a non-`None` LARGE_RUN_THRESHOLD without `--yes` by exiting 1 before writing any file, with a message naming `--yes`. — operator decision 2026-12-23: all 15 crates join the contract; clique, descartes, pfactor and zeta were added after this spec
- R10 -> `scripts/cli_contract.py --rust <crate-dir>` reads the crate's contract constants from `<crate-dir>/src/lib.rs`, either the size kind (R4) or the closed-form kind (R22), resolves the target directory with `cargo metadata`, exits 2 when both kinds, neither or half of one is declared, on a duplicated or unparsable declaration or on a missing `<target-dir>/debug/<crate>`, and runs the same matrix as the Python mode for that kind against that binary; the Python mode's interface is unchanged. — operator decision 2026-12-23: all 15 crates join the contract; clique, descartes, pfactor and zeta were added after this spec
- R11 -> `tests/test_cli_contract_harness.py` covers the Rust mode with fixture binaries or scripts for a conforming program of each kind and for each failing case, plus each `ContractConfigError` path. — operator decision 2026-12-23: all 15 crates join the contract; clique, descartes, pfactor and zeta were added after this spec
- R12 -> `scripts/crate_templates/Makefile`'s `test` target runs `rust-check.sh test`, then `rust-check.sh build` (a new mode running `cargo build` under the wrapper's `CARGO_HOME`), then `python3 ../../scripts/cli_contract.py --rust .`, rendered to every crate Makefile, and a test requires `tests/cli.rs` in every crate. — operator decision 2026-12-23: all 15 crates join the contract; clique, descartes, pfactor and zeta were added after this spec
- R14 -> The `read_line`-based prompt paths other than R7's single prompt are removed from every binary, together with the tests that drove them through `io::Cursor`; their behaviour is covered by tests of the new paths. — operator decision 2026-12-23: all 15 crates join the contract; clique, descartes, pfactor and zeta were added after this spec
- R15 -> ADR-0058 records the Rust contract as an extension of ADR-0030, and root `CLAUDE.md`, each crate's `CLAUDE.md` and the root `README.md` CLI table describe the new usage. — 0033 was taken by the Python mutation ADR; 0058 is the next free number
- R17 -> After the rewrites, every `exclude_re` in every `.cargo/mutants.toml` file is re-anchored, and the rendered `mutants` recipe first verifies that each pattern matches at least one mutant listed by `cargo mutants --list --no-config`, failing with the stale pattern named; `tests/scripts/makefile.bats` covers a stale and a matching pattern. — 11 crates now carry a `.cargo/mutants.toml`, not 4
- V4 -> After P2, `make test` passes for every crate in a clean clone of master on `claude`. — operator decision 2026-12-23: all 15 crates join the contract; clique, descartes, pfactor and zeta were added after this spec
- V6 -> After P2, `make test` passes for every Python project and every crate on the Mac Studio (login shell, clean copy of the merged tree). — operator decision 2026-12-23: all 15 crates join the contract; clique, descartes, pfactor and zeta were added after this spec
- adds R22: The `src/lib.rs` of clique and pfactor declares `pub const CONTRACT_ARGS: &[&str]` (non-empty) and `pub const CONTRACT_EXPECT: &str` (non-empty) instead of the R4 pair, `--smoke` runs exactly CONTRACT_ARGS, both runs exit 0, print CONTRACT_EXPECT as a whole token and write no file, no arguments exits 2 without reading stdin, and a test in each crate pins both constants. — operator decision 2026-12-23: all 15 crates join the contract; clique, descartes, pfactor and zeta were added after this spec
- R10 -> `scripts/cli_contract.py --rust <crate-dir>` reads the crate's contract constants from `<crate-dir>/src/lib.rs`, either the size kind (R4) or the closed-form kind (R22), then runs `cargo build --message-format=json-render-diagnostics` in the crate and tests the executable that build reports for the bin target named after the crate directory, exits 2 when both kinds, neither or half of one is declared, on a duplicated or unparsable declaration, when the build fails or reports no such executable, or when the program cannot be started, and runs the same matrix as the Python mode for that kind against that binary; the Python mode's interface is unchanged. — Task 6 review: `cargo metadata` does not name the built binary, so with a build target set the harness passed on a stale `target/debug` binary right after a successful build; cargo's own build report names the file it built
- R12 -> `scripts/crate_templates/Makefile`'s `test` target runs `rust-check.sh test`, then `rust-check.sh contract` (a new mode running `python3 ../../scripts/cli_contract.py --rust .` under the wrapper's `CARGO_HOME` and offline setting), rendered to every crate Makefile, and a test requires `tests/cli.rs` in every crate. — the harness now builds the binary itself (R10), so a separate build step would only build twice
- R13 -> A push that changes `scripts/cli_contract.py` runs `tests/test_cli_contract_harness.py` once, through the root `make test` that any `scripts/` push already runs, and runs no Rust binary, and `tests/scripts/pre_push.bats` covers both facts. — the approved text added a second run of the same tests to the `RUN_CLI_CONTRACT` arm; the hook already ran root `make test` for that path when the spec was written
- R17 -> Each crate rewrite re-anchors that crate's own `.cargo/mutants.toml` `exclude_re` entries in the same PR, and `tests/test_mutants_exclusions.py`, run by `make test-python` and by pre-push on a crate `src/` or `mutants.toml` change, fails on an entry that matches no mutant listed by `cargo mutants --list`. — operator decision 2026-12-23: that test was added after this spec and already does what the planned pre-flight in the `mutants` recipe would do
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- finding R11 (2026-12-24, reviewer A): DIFFERS — Both conforming kinds and the ContractConfigError paths are covered, but the failing Rust-mode stubs are asserted only against size cases 1 and 5 and closed-form cases 1 and 2; no Rust-mode test shows size cases 2 to 4 failing, so not every failing case is covered.
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- finding R13 (2026-12-24, reviewer A): DIFFERS — The bats test shows one root make test and no --rust call, but that root run includes the new TestRealCargo tests in tests/test_cli_contract_harness.py, which build a crate with the real cargo and run its Rust binary, so such a push does run a Rust binary; the bats test uses a mocked make and cannot see this.
- R13 -> A push that changes `scripts/cli_contract.py` runs `tests/test_cli_contract_harness.py` once, through the root `make test` that any `scripts/` push already runs, and builds or runs none of the repository's crates, and `tests/scripts/pre_push.bats` covers both facts. — the harness's own tests build a small throwaway crate with the real cargo, which is how the stale-binary case is tested; the point of the requirement is that a push does not build the 15 crates
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — The diff only shows the TestCargoTomlShape docstring as an unchanged context line; it adds no Cargo.toml key comparison or [[bin]] check.
- R1 reviewed: already on master: built by P1 (math#180)
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — No Cargo.toml file (sq profile, factorial clap entry or any other) is in the diff.
- R2 reviewed: already on master: built by P1 (math#180)
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — No crate-level CLAUDE.md, moved pi/prime content or test requiring those files is in the diff; only root CLAUDE.md changes.
- R3 reviewed: already on master: built by P1 (math#180)
- finding R4 (2026-12-24, reviewer both): NOT-BUILT — No crate src/lib.rs is in the diff, so no SMOKE_SIZE or LARGE_RUN_THRESHOLD declaration or pinning test; the constants appear only in harness test fixtures.
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R5 (2026-12-24, reviewer both): NOT-BUILT — No measured threshold with SIZE, wall-clock, RSS and CPU time is recorded; the spec only gains a note that measurement happens in each crate's own PR.
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer both): NOT-BUILT — No crate binary source is in the diff, so no SIZE/--show/--yes/--smoke parsing or refusal is added.
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): NOT-BUILT — No crate binary source is in the diff, so neither the no-argument exit 2 nor the terminal prompt EOF message is added.
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): NOT-BUILT — No crate binary source is in the diff, so no --show output handling is added.
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — No factorial source or Cargo.toml change is in the diff.
- R9 reviewed: already on master: built by P1 (math#180)
- finding R12 (2026-12-24, reviewer both): DIFFERS — rust-check.sh gains the contract mode and a test requires tests/cli.rs in every crate, but scripts/crate_templates/Makefile and the rendered crate Makefiles are not in the diff, so the test target does not run rust-check.sh contract.
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- finding R14 (2026-12-24, reviewer both): NOT-BUILT — No crate source is in the diff, so no read_line prompt path or io::Cursor test is removed.
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): NOT-BUILT — No ADR-0058 file, crate CLAUDE.md or README.md CLI table change is in the diff, and the root CLAUDE.md edits only touch the nextest wording and the rust-check test command, not the new CLI usage.
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): NOT-BUILT — No crate source is in the diff, so no pub fn run(cli, stdin_is_tty, input, out, err, dir) or in-process tests of it.
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — No crate rewrite, .cargo/mutants.toml re-anchoring or tests/test_mutants_exclusions.py change is in the diff.
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — scripts/pre-push is not in the diff and the one added bats test does not cover concurrency, status files or the 7-or-more case; an existing seven-suite test appears only as a context line.
- R18 reviewed: already on master: built by P1 (math#180)
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — No root Makefile test-rust target or makefile.bats change is in the diff.
- R19 reviewed: already on master: built by P1 (math#180)
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — No nextest.toml template, rendered nextest config, coverage job timeout or test of those bounds is in the diff.
- R20 reviewed: already on master: built by P1 (math#180)
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — The ai-config math-new-cli SKILL.md is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — No clique or pfactor source is in the diff; CONTRACT_ARGS and CONTRACT_EXPECT appear only in the harness and its test fixtures.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for a change to tests/test_crate_uniformity.py comparing Cargo.toml sections; that file is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — No Cargo.toml is in the diff, including sq's [profile.release] and factorial's clap entry.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Only the existing amicable-rs/CLAUDE.md is edited; no test requiring the file in every crate and no move of the pi or prime content is in the diff.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — Scope: only amicable declares SMOKE_SIZE = 5 and LARGE_RUN_THRESHOLD = None (amicable/amicable-rs/src/lib.rs:13-14) with a test pinning both; no other SIZE crate does in the diff, and the Design table is not in my inputs, so the value 5 could not be checked against it.
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R5 (2026-12-24, reviewer both): DIFFERS — Scope: the spec amendment records None for amicable only, with SIZE, wall-clock, max RSS and CPU time for SIZE 5 to 8 and the required probe method; no other binary's measurement is recorded in the diff.
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- finding R6 (2026-12-24, reviewer both): DIFFERS — Scope: only amicable is changed; there, SIZE [--show] [--yes] and --smoke are accepted, stdin is read only in the no-SIZE terminal branch, and refuse_large_run precedes the file write, names --yes and leads to exit 1.
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): DIFFERS — Scope: only amicable is changed; there, no arguments without a terminal prints clap's usage and returns 2, and EOF at the prompt prints a newline, then the required message with 'amicable 5', and returns 1.
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): DIFFERS — Scope: only amicable is changed; there, pairs reach stdout only with --show and before the summary, but --smoke --show prints no result lines because --smoke forces show off.
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — No factorial source is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — scripts/cli_contract.py is not in the diff; no --rust mode was found.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — tests/test_cli_contract_harness.py is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — No Makefile template, rendered Makefile, rust-check.sh contract mode or test requiring tests/cli.rs in every crate is in the diff; only amicable's existing tests/cli.rs is edited.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Neither scripts/pre-push nor tests/scripts/pre_push.bats is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): NOT-BUILT — No read_line prompt path or io::Cursor-driven prompt test is removed from any binary in the diff; amicable had none and only gains R7's single prompt.
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — Scope: amicable-rs/CLAUDE.md and the amicable bullet in the root README.md describe the new usage, but ADR-0058, root CLAUDE.md, the README CLI table and every other crate's CLAUDE.md are not changed in the diff.
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — Scope: only amicable gets run(cli, stdin_is_tty, input, out, err, dir) -> i32 with a coverage-excluded main passing unlocked stdout and stderr; its tests write only to temp dirs, but the large-run refusal is tested only through the refuse_large_run helper, not through run.
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — No .cargo/mutants.toml re-anchoring, tests/test_mutants_exclusions.py change or pre-push change is in the diff, although amicable's src/main.rs and src/lib.rs are changed.
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — No scripts/pre-push or tests/scripts/pre_push.bats change is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — No root Makefile test-rust target or tests/scripts/makefile.bats change is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — No nextest.toml template, rendered nextest config, coverage timeout-minutes or test of those bounds is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — No math-new-cli SKILL.md is in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — No clique or pfactor source is in the diff; CONTRACT_ARGS and CONTRACT_EXPECT are not declared.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- N4 -> No `.cargo/mutants.toml` file or `exclude_re` exclusion is added or removed, except that an exclusion whose mutant is shown to be killable is removed, or narrowed to leave that mutant out, together with the test that kills it. — review of the perfect-numbers PR showed that the two `max_p` exclusions in its `main.rs` were not equivalent: at N=4 both mutants print extra lines. A third exclusion, `verify_perfect` in `lib.rs`, also hid the killable `false` mutant and now names only `true`. Both changes make the gate stricter, which is what N4 protects
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- N4 -> No `.cargo/mutants.toml` file or `exclude_re` exclusion is added or removed, except that an exclusion whose mutant is shown to be killable is removed, or narrowed to leave that mutant out, together with the test that kills it, and an exclusion is removed when a rewrite of its expression leaves no such mutant. — e's `WRITE_MIN_CHUNK` became the literal 4_194_304, so its three excluded mutants no longer exist, and `tests/test_mutants_exclusions.py` rejects a pattern that matches nothing
- R16 -> Every crate's CLI logic is a `pub fn run(cli, stdin_is_tty: bool, input: impl BufRead, out: impl Write, err: impl Write, dir: &Path) -> i32` called by a coverage-excluded `main()` that passes unlocked stdout and stderr, with in-process unit tests of every R6-R8 path, including the terminal prompt and its EOF, writing only into a temp dir; pfactor's `run` takes `(args, out, err)`, because that program has no prompt and writes no file. — pfactor reads its arguments by its own rule, shared with pfactor.py, and `--smoke` alone factors CONTRACT_ARGS
- N6 -> No Python program file (`<project>/<module>.py`) changes, except a comment or docstring that a crate's change makes false. — `pfactor.py`'s `main` docstring said that the Rust binary has no `--smoke`; no Python behaviour changes
- R5 reviewed: descartes measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 7, 0.79 s, 31 MB, 10.64 s; 8 (the range maximum), 26.02 s, 285 MB, 375.64 s. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 24 to 30 of 48 threads), which can only lengthen a run, and K = 8 took 11.76 s on 2026-12-03 (`descartes/README.md`)
- R16 reviewed: descartes' `run` is `pub fn run(argv, stdin, term, out_dir, stdout, stderr) -> i32`. It takes the raw arguments, so that clap's errors go to the injected streams, and a `Terminal` in place of `stdin_is_tty`, because the drawing also needs the size of the terminal. The rest of R16 holds
- R7 reviewed: descartes asks once, as R7 says. A K outside 1 to 8 exits 2, at the prompt too, where the other crates exit 1: R14 of 2026-11-15-descartes-design.md requires 2 for the argument, as `descartes.py` exits, and the prompt answer gets the same code
- R4 reviewed: correction to the prime answer below, which says that the Design table gives prime the smoke size 6: the table gives 3. math#334 shipped 6; prime-rs now has 3, and `tests/test_rust_smoke_sizes.py` compares the `SMOKE_SIZE` of each crate on the contract with the Python twin's, or with this spec's value for the Rust-only crates
- R5 reviewed: goldbach measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 2.17 s, 2.6 MB, 2.16 s; 6, stopped at 62 s with 12.2 GB of its 34 GB written, 8.1 MB, 61.97 s, over the time limit. On `claude` itself, at load 100 of 48 threads, 5 took 11.17 s, 2.1 MB, 5.22 s, so it is under the limit there. `/usr/bin/time` wrapped `timeout` (62 s for 6), with no `ulimit -v`
- R5 reviewed: twin-primes measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.01 s, 3.1 MB, 1.01 s; 10, 10.40 s, 2.7 MB, 10.32 s; 11, stopped at 61 s with 3.3 GB of its 5.8 GB written, 8.3 MB, 60.98 s, over the time limit. The old binary took 10.56 s at 10 there and 16.33 s on `claude` (2026-12-03, `twin-primes/README.md`), so 10 is under the limit on `claude` too; 11 took 186.67 s there. `/usr/bin/time` wrapped `timeout 61` for 11, with no `ulimit -v`
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R5 reviewed: pi measured 2026-12-24, release build of the rewritten binary: LARGE_RUN_THRESHOLD is `Some(120_000_000)`. `claude` was busy all day, so the runs were made on `workstation` (Ryzen 9 7950X, 32 threads; the operator allows performance tests there while `claude` is busy) and scaled to `claude`. SIZE, wall-clock, max RSS, CPU time on `workstation`: 100000000, 37.95 s and 38.25 s, 1.91 GB, 97.70 s; 110000000, 40.00 s, 2.12 GB, 109.94 s; 120000000, 48.51 s, 2.13 GB, 121.98 s; 130000000, 49.38 s, 2.27 GB, 138.19 s. Scale: the old binary took 48.85 s at 100000000 on a quiet `claude` (2026-12-03, `pi/README.md`) and 37.68 s and 37.47 s on `workstation`, a factor of 1.30, and the new binary is as fast as the old (at 120000000, 48.51 s against 48.66 s). That gives about 52 s at 110000000 and 63 s at 120000000 on `claude`, so 120000000 is over the limit and 110000000, 8% smaller, is under it. `/usr/bin/time` with no `ulimit -v`; no `timeout 61`, because every run ended below it; the load was below 4 before each run
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_crate_uniformity.py checks on Cargo.toml; the file is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes, including sq's release profile and factorial's clap entry; no Cargo.toml is in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for the pi-rs and prime-rs CLAUDE.md moves and a test requiring the file in all 11 crates; only an edit to the existing collatz-rs/CLAUDE.md is present.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz, src/lib.rs declares SMOKE_SIZE = 5 and LARGE_RUN_THRESHOLD = Some(10) and contract_constants_are_pinned asserts both; the Design table value for collatz is not in my inputs, so 5 is not checked against it.
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- finding R5 (2026-12-24, reviewer both): DIFFERS — Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz, the spec amendment records SIZE, wall-clock, max RSS and CPU time and Some(10) (9 took 43.12 s and 3.9 GB, 10 timed out at 39.0 GB with 66.93 s CPU). It says the probes ran under `/usr/bin/time`, not `/usr/bin/time -v`, and gives no wall-clock figure for SIZE 10 beyond the 61 s timeout.
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer both): DIFFERS — Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz the behaviour matches: main.rs Cli takes SIZE, --show, --yes and --smoke, try_run reads input only when neither SIZE nor --smoke is given, and refuse_large_run returns exit 1 with 'pass --yes to proceed' before any file is created.
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): DIFFERS — Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz the behaviour matches: no SIZE without a terminal prints clap's usage and exits 2, and EOF at the prompt prints an empty line, then the exact 'Error: no input; pass SIZE as an argument (e.g. collatz 5).' and exits 1.
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): DIFFERS — Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz the behaviour matches: write_records sends records to io::sink() without --show and to out with it, before the 'Saved' summary.
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for a factorial source change using clap; no factorial file is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for Rust-mode tests in tests/test_cli_contract_harness.py; the file is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for the contract step in scripts/crate_templates/Makefile, rust-check.sh and a test requiring tests/cli.rs in every crate; none is in the diff (only collatz-rs/tests/cli.rs is changed).
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for pre-push behaviour and tests/scripts/pre_push.bats coverage of a cli_contract.py push; neither is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): DIFFERS — Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz the behaviour matches: the re-prompt loop prompt_n and its Cursor-driven tests are removed, and the single prompt_size path has new tests.
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — Only collatz's documentation is updated (collatz-rs/CLAUDE.md, collatz/README.md, the collatz bullet in root README.md); the diff has no ADR-0058, no root CLAUDE.md change and no other crate's CLAUDE.md, and the root README.md edit is to a prose bullet, not a CLI table.
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz, pub fn run has the required parameters and i32 return, and the coverage-excluded main passes unlocked io::stdout() and io::stderr(); its unit tests cover the R6-R8 paths, but a_failed_flush_is_reported passes /dev/full to write_records, which is outside a temp dir.
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — Looked for re-anchored exclude_re entries in collatz-rs/.cargo/mutants.toml and for tests/test_mutants_exclusions.py; neither is in the diff, although collatz's src files shift lines.
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for the concurrent scripts/pre-push and its bats tests; neither is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for a root make test-rust target and its makefile.bats tests; neither is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for the nextest slow-timeout, the coverage timeout-minutes and a test for both; none is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli SKILL.md change; it is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no clique or pfactor source is in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_crate_uniformity.py checks on Cargo.toml; that file is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes, including sq's release profile and factorial's clap entry; no Cargo.toml is in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for the all-crates CLAUDE.md test and the pi and prime CLAUDE.md moves; only edits to fib/fib-rs/CLAUDE.md are present.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer B): DIFFERS — Scope: the requirement covers every crate, and the diff shows only fib. fib conforms in form: SMOKE_SIZE: u64 = 3, LARGE_RUN_THRESHOLD: Option<u64> = Some(5) (the R5 value), both pinned by contract_constants_are_pinned; the Design table is not in my inputs, so the value 3 is not checked against it.
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- finding R5 (2026-12-24, reviewer both): DIFFERS — The fib line at spec line 487 says the deciding SIZE 5 probe ran on master's binary, not the rewritten one. It also records a stop at 64 s and does not state `timeout 61`, `/usr/bin/time -v` or the absence of `ulimit -v`. SIZE, wall-clock, RSS and CPU time are recorded, and the value is Some(5).
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer B): DIFFERS — Scope: the requirement covers every crate, and the diff shows only fib. fib conforms: SIZE/--show/--yes/--smoke accepted, input is read only in prompt_size when neither SIZE nor --smoke is given, and refuse_large_run returns 1 naming --yes before write_numbers creates the file.
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer B): DIFFERS — Scope: the requirement covers every crate, and the diff shows only fib. fib conforms: usage and exit 2 without a terminal; at a terminal one prompt, and EOF prints a newline then 'Error: no input; pass SIZE as an argument (e.g. fib 3).' and exits 1.
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer B): DIFFERS — Scope: the requirement covers every crate, and the diff shows only fib. fib conforms: numbers are copied to stdout only when show is set, before the Found/Saved/Total summary.
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for factorial-rs source using clap; no factorial file is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/cli_contract.py and its --rust mode; the file is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_cli_contract_harness.py; it is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for the crate Makefile template, rust-check.sh contract mode and the tests/cli.rs requirement test; none is in the diff (fib's own tests/cli.rs is updated).
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats changes; neither is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer B): DIFFERS — Scope: the requirement covers every crate, and the diff shows only fib. In fib the re-prompt loop, the Continue? and Display all prompts and their Cursor tests are removed, leaving the single prompt_size prompt, with tests of the new paths.
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): NOT-BUILT — Looked for ADR-0058 and root CLAUDE.md changes; neither is in the diff. The fib part is present: fib/fib-rs/CLAUDE.md, and the root README.md fib section (a bullet, not a table row).
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer B): DIFFERS — Scope: the requirement covers every crate, and the diff shows only fib. fib has the required run signature, a tarpaulin-excluded main passing unlocked stdout and stderr, and in-process tests of the refusal, --show, --smoke, prompt, EOF and no-terminal paths; one test, a_failed_flush_is_reported (line 599), writes to /dev/full rather than a temp dir.
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — Looked for fib's .cargo/mutants.toml and tests/test_mutants_exclusions.py; neither is in the diff, so no re-anchoring is shown and whether fib has entries to re-anchor cannot be seen.
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for a root Makefile test-rust target and makefile.bats coverage; neither is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for nextest.toml, the ci.yml coverage timeout and their test; none is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli SKILL.md; it is not in the diff (the requirement places it in ai-config).
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no source of either crate is in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_crate_uniformity.py checks on Cargo.toml; the file is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes, including sq's release profile and factorial's clap entry; no Cargo.toml is in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for new pi-rs and prime-rs CLAUDE.md files and a test requiring one per crate; only the existing perfect-numbers-rs/CLAUDE.md is edited.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — Scope: the diff does this for perfect-numbers only, not every crate named. perfect-numbers-rs/src/lib.rs declares SMOKE_SIZE: u64 = 6 and LARGE_RUN_THRESHOLD: Option<u64> = None, pinned by contract_constants_are_pinned; that part conforms.
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- finding R5 (2026-12-24, reviewer both): DIFFERS — Scope: the diff does this for perfect-numbers only, not every crate named. The spec amendment records None with SIZE, wall-clock, max RSS and CPU time for 6, 20, 40 and 54, but unlike the collatz line it does not state that the probes ran under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`.
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer both): DIFFERS — Scope: the diff does this for perfect-numbers only, not every crate named. perfect-numbers-rs/src/main.rs has SIZE, --show, --yes and --smoke, reads stdin only when both SIZE and --smoke are absent, and refuses at or above a threshold with exit 1 and a message naming --yes before any file is created; that part conforms.
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): DIFFERS — Scope: the diff does this for perfect-numbers only, not every crate named. try_run returns 2 with clap's rendered usage without a terminal, and prompt_size prints an empty line, the exact EOF message and exits 1 at a terminal; that part conforms.
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): DIFFERS — Without --show, scan still writes each found perfect number to stdout inside its per-exponent line (e.g. `p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)`); --show gates only the bare-number lines, which do print before the summary. Also only perfect-numbers is in the diff.
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for a clap parser in factorial-rs; no factorial source is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for Rust-mode cases in tests/test_cli_contract_harness.py; the file is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for the template Makefile's contract step, a rust-check.sh contract mode and a test requiring tests/cli.rs per crate; none is in the diff.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for changes to scripts/pre-push or tests/scripts/pre_push.bats; neither is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): DIFFERS — Scope: the diff does this for perfect-numbers only, not every crate named. read_line_from, the looping prompt_n_with and their io::Cursor tests are removed, leaving one single-read prompt_size covered by new terminal tests; that part conforms.
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — Partial: perfect-numbers-rs/CLAUDE.md, perfect-numbers/README.md and a root README.md bullet describe the new usage, but ADR-0058, root CLAUDE.md and the other crates' CLAUDE.md are not in the diff, and the README.md change is in a project section bullet, not a CLI table.
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — Scope: the diff does this for perfect-numbers only, not every crate named. run has the required parameters and i32 return, main is coverage-excluded and passes io::stdout() and io::stderr() unlocked, and in-process tests cover the R6-R8 paths in temp dirs; that part conforms.
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- finding R17 (2026-12-24, reviewer both): DIFFERS — Partial: the perfect-numbers mutants.toml entry is re-anchored from main.rs:124 to main.rs:72 in this diff, but tests/test_mutants_exclusions.py and its make test-python and pre-push wiring are not in the diff.
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for concurrent sub-project runs in scripts/pre-push and cases in pre_push.bats; neither is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for a root Makefile test-rust target and makefile.bats coverage; neither is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for slow-timeout in crate_templates/nextest.toml, timeout-minutes in ci.yml and a test of both; none is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli SKILL.md; it is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no source of either crate is in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for Cargo.toml checks in tests/test_crate_uniformity.py; that file is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes, including sq's [profile.release] and factorial's clap entry; no Cargo.toml is in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for the pi and prime CLAUDE.md moves and a test requiring CLAUDE.md in all 11 crates; the diff only edits the existing sq/sq-rs/CLAUDE.md.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — Scope: only sq declares and pins SMOKE_SIZE = 1 and LARGE_RUN_THRESHOLD = None (sq/sq-rs/src/lib.rs:31,33, test contract_constants_are_pinned); no other SIZE crate is in the diff.
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- finding R5 (2026-12-24, reviewer both): DIFFERS — Scope and method: only sq is recorded (spec line 490), and that record names /usr/bin/time with no ulimit -v but does not say the probe ran under `timeout 61`; no other crate's measurement is added.
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer both): DIFFERS — Scope: only sq gains SIZE [--show] [--yes] and --smoke without stdin reads and with the --yes refusal (sq/sq-rs/src/main.rs try_run, refuse_large_run); no other binary changes.
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): DIFFERS — Scope: sq exits 2 with usage off a terminal and prints the specified EOF message with exit 1 (tests no_size_without_a_terminal_exits_2_with_usage, terminal_end_of_input_exits_1); no other binary changes.
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): DIFFERS — Scope: sq prints result lines only with --show and before the summary (sq/sq-rs/src/main.rs:53, test show_adds_exactly_the_saved_file_before_the_summary); no other binary changes.
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for clap parsing in factorial; no factorial file is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for Rust-mode tests in tests/test_cli_contract_harness.py; the file is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for the Makefile template's contract step, the rust-check.sh contract mode and a test requiring tests/cli.rs; none is in the diff, only sq's own tests/cli.rs.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for pre-push behaviour on scripts/cli_contract.py changes and its tests in pre_push.bats; neither is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): DIFFERS — Scope: sq's retrying N prompt and its display-all prompt are removed with their Cursor tests and new paths are tested; no other binary's prompt paths are touched.
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — Scope: root README.md and sq/sq-rs/CLAUDE.md describe the new sq usage, but ADR-0058, root CLAUDE.md and the other crates' CLAUDE.md are not in the diff.
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — Scope: sq has the specified run signature (sq/sq-rs/src/main.rs:132), a coverage-excluded main with unlocked stdout and stderr (line 151) and in-process tests in temp dirs; no other crate is changed.
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — Looked for re-anchored .cargo/mutants.toml entries and tests/test_mutants_exclusions.py; neither is in the diff.
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for concurrent make test runs in scripts/pre-push and their bats tests; neither is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for a root make test-rust target and its makefile.bats test; neither is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for the nextest slow-timeout, the coverage timeout-minutes and their test; none is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli skill update; no SKILL.md is in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no file of either crate is in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for Cargo.toml checks in tests/test_crate_uniformity.py; the file is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes (sq release profile, factorial clap entry); no Cargo.toml is in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for a test requiring <crate>-rs/CLAUDE.md in all 11 crates and for the pi and prime moves; only the existing factorial-rs/CLAUDE.md is edited.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — factorial-rs/src/lib.rs declares SMOKE_SIZE = 1000 and LARGE_RUN_THRESHOLD = Some(37_000_000), pinned by contract_constants_are_pinned; the requirement covers every SIZE crate. The diff touches only factorial-rs, so the all-crates scope is not shown.
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- finding R5 (2026-12-24, reviewer both): DIFFERS — R5 asks for the smallest SIZE whose run exceeds 60 s or 8 GiB; the amendment records 37000000 and itself says the first such SIZE lies between 34000000 and 37000000, so the value is an upper estimate within 10%, a tolerance R5's text does not contain. SIZE, wall-clock, max RSS and CPU time are recorded.
- R5 -> After each binary's rewrite, its LARGE_RUN_THRESHOLD is measured on `claude` as the smallest SIZE whose release run exceeds 60 s wall-clock or 8 GiB maximum resident memory, each probe under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, a timed-out probe counting only when its CPU time shows it was computing, or `None` when the crate's range check rejects every such SIZE; for e, factorial and pi, whose SIZE is a count and not an exponent, it is a SIZE measured over the limit, with a SIZE at most 10% smaller measured under it; each value is recorded as an amendment to this spec with SIZE, wall-clock, max RSS and CPU time. — one more unit of a count changes no measurable time, so the smallest SIZE cannot be measured; the plan already set the 10%
- finding R6 (2026-12-24, reviewer both): DIFFERS — factorial accepts SIZE, --show, --yes and --smoke, reads no stdin with them, and refuses from the threshold with exit 1 before writing; but the requirement covers every SIZE binary, and docs/superpowers/README.md in the diff still says pi-rs has no --yes/--show/--smoke and e-rs has no --yes or --show.
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): DIFFERS — factorial exits 2 with clap's usage on non-terminal stdin and prints the empty line, the required error and exits 1 on EOF at a terminal; the requirement covers every binary. The diff touches only factorial-rs, so the all-crates scope is not shown.
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer A): DIFFERS — factorial's write_digits prints digits only with --show and before the summary line; the requirement covers every binary, and docs/superpowers/README.md in the diff still says pi-rs and e-rs have no --show.
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for Rust-mode tests in tests/test_cli_contract_harness.py; the file is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for a contract step in scripts/crate_templates/Makefile, a contract mode in rust-check.sh and a test requiring tests/cli.rs; none is in the diff.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats changes; neither is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): DIFFERS — factorial's read_line_from and prompt_n_with retry loop and their Cursor tests are removed and replaced by tests of the single prompt; the requirement covers every binary. The diff touches only factorial-rs, so the all-crates scope is not shown.
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — factorial-rs/CLAUDE.md and the factorial entry of the root README.md describe the new usage; ADR-0058, root CLAUDE.md, the other crates' CLAUDE.md files and a README CLI table change are not in the diff.
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — factorial has the required pub fn run signature, a tarpaulin-excluded main() passing unlocked stdout and stderr, and in-process tests using temp dirs; the requirement covers every crate. The diff touches only factorial-rs, so the all-crates scope is not shown.
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — Looked for factorial-rs/.cargo/mutants.toml exclude_re re-anchoring and for tests/test_mutants_exclusions.py with its make and pre-push wiring; none is in the diff, though main.rs is rewritten.
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for the concurrent xargs run in scripts/pre-push and its bats tests; neither file is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for a root make test-rust target and its makefile.bats coverage; neither is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for nextest.toml slow-timeout, the ci.yml coverage timeout-minutes and a guarding test; none is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli SKILL.md change; it is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; neither crate is in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for Cargo.toml checks in tests/test_crate_uniformity.py; the file is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes, including sq's release profile and factorial's clap entry; no Cargo.toml is in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for a test requiring all 11 <crate>-rs/CLAUDE.md files and for the pi and prime moves; neither is in the diff, which only edits the existing e/e-rs/CLAUDE.md.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer A): DIFFERS — Scope: only e is covered. e/e-rs/src/lib.rs declares SMOKE_SIZE 10_000 and LARGE_RUN_THRESHOLD Some(200_000_000), equal to the R5 record, and contract_constants_are_pinned pins both; no other crate's lib.rs is in the diff. The Design table that holds e's SMOKE_SIZE is not in the given files, so 10_000 could not be checked against it.
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- finding R5 (2026-12-24, reviewer A): DIFFERS — Scope: only e's measurement is added (spec amendment: 200000000 at 60.81 s over the limit, 182000000, 9% smaller, at 56.60 s under it, each with RSS and CPU time, timeout 61 and no ulimit -v). sq and factorial records are context lines; no pi record is visible.
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer A): DIFFERS — Scope: only e is covered. e takes SIZE, --show, --yes and --smoke, reads input only in prompt_size, and refuse_large_run exits 1 naming --yes before anything is computed or written; no other binary is in the diff.
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer A): DIFFERS — Scope: only e is covered. In e/e-rs/src/main.rs try_run returns 2 with clap's usage when stdin is not a terminal, and prompt_size prints the empty line and the exact EOF message and leads to exit 1; no other binary is in the diff.
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): DIFFERS — Scope: only e is covered. Its --show digit line prints before the summary, but without --show stdout still gets the preview 'e = 2.718...', which for SIZE of 100 or less holds every result digit (size_writes_the_file_and_reports_in_order expects 'e = 2.7182818284...' for SIZE 10). Whether that preview counts as a result line is not defined in the requirement.
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for a clap rewrite of factorial's argument parsing; no factorial file is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for Rust-mode cases in tests/test_cli_contract_harness.py; the file is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for the test recipe in scripts/crate_templates/Makefile, a contract mode in rust-check.sh and a test requiring tests/cli.rs in every crate; none is in the diff, which only rewrites e's own tests/cli.rs.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push or tests/scripts/pre_push.bats changes about scripts/cli_contract.py; neither file is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer A): DIFFERS — Scope: only e is covered. Its digit re-prompt, large-run confirmation and display prompts are removed with their tests, leaving one read_line in prompt_size; no other binary is in the diff.
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — Partial: e/e-rs/CLAUDE.md, e/README.md and the root README.md describe e's new usage, but the root README change is in e's section bullet, not a CLI table, and ADR-0058, root CLAUDE.md and every other crate's CLAUDE.md are not in the diff.
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer A): DIFFERS — Scope: only e is covered. e/e-rs/src/main.rs has pub fn run with the required parameters returning i32, a coverage-excluded main passing unlocked stdout and stderr, and in-process tests of the R6-R8 paths in temp dirs; no other crate is in the diff.
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- finding R17 (2026-12-24, reviewer A): DIFFERS — Partial: e's .cargo/mutants.toml entries are re-anchored with the rewrite, but tests/test_mutants_exclusions.py and its make test-python and pre-push wiring are not in the diff.
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for a concurrent xargs run in scripts/pre-push and its bats tests; neither file is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for a root Makefile test-rust target and tests/scripts/makefile.bats coverage; neither is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for slow-timeout in scripts/crate_templates/nextest.toml, timeout-minutes in ci.yml and a guarding test; none is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for a math-new-cli skill change; no such file is in the diff (the requirement places it in ai-config).
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no file of either crate is in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_crate_uniformity.py; it is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes in any crate; none in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for new <crate>-rs/CLAUDE.md files, the test requiring them, and content moved from pi/CLAUDE.md or prime/CLAUDE.md; the diff only edits the existing prime/prime-rs/CLAUDE.md.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — Scope: only prime is in the diff; no other crate appears. For prime both constants are declared with a pinning test (SMOKE_SIZE 6, LARGE_RUN_THRESHOLD Some(11), the value R5 records). The Design table is not in the inputs, so 6 was not checked against it.
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- finding R5 (2026-12-24, reviewer both): DIFFERS — Scope: only prime is in the diff; no other crate appears. For prime an amendment records SIZE, wall-clock, max RSS and CPU time and derives Some(11): 10 took 19.86 s, 11 timed out at 61 s with 145.90 s CPU. The doc comment on the constant says '10 takes 14 s', which does not match the recorded 19.86 s.
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer both): DIFFERS — Scope: only prime is in the diff; no other crate appears. For prime SIZE/--show/--yes/--smoke are accepted, stdin is read only when neither SIZE nor --smoke is given, and a SIZE at or above 11 without --yes exits 1 naming --yes before File::create.
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): DIFFERS — Scope: only prime is in the diff; no other crate appears. For prime no arguments off a terminal gives clap usage and exit 2; EOF at the prompt prints an empty line, then the exact message with 'prime 6', and exits 1.
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): DIFFERS — Scope: only prime is in the diff; no other crate appears. For prime the primes are copied to stdout only under --show, before the Found line.
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for factorial changes; none in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/cli_contract.py; not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_cli_contract_harness.py; not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/crate_templates/Makefile, rust-check.sh and a test requiring tests/cli.rs; not in the diff.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats; not in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): DIFFERS — Scope: only prime is in the diff; no other crate appears. For prime read_line_from, prompt_n_with, confirm_large_n_with and the display-all prompt are removed with their tests, and tests of the single prompt and the refusal replace them.
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — Scope: only prime is in the diff; no other crate appears. prime/prime-rs/CLAUDE.md and prime's section of the root README describe the new usage; ADR-0058, the root CLAUDE.md and a README CLI table row are not in the diff.
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — Scope: only prime is in the diff; no other crate appears. For prime run has the required parameters and returns i32, a coverage-excluded main passes unlocked stdout and stderr, and unit tests cover the R6-R8 paths in temp dirs.
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — Looked for a re-anchored prime/prime-rs/.cargo/mutants.toml and for tests/test_mutants_exclusions.py; neither is in the diff, although src/lib.rs lines between the phase 1 and progress-thread hunks move by -1 and prime's CLAUDE.md says the three exclusions are anchored by line:col.
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats; not in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for the root Makefile and tests/scripts/makefile.bats; not in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for nextest.toml, ci.yml and a test of the bounds; not in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli skill; not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for clique and pfactor changes; none in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_crate_uniformity.py comparing Cargo.toml tables; the diff does not touch that file.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes (sq profile, factorial clap); the diff touches no Cargo.toml.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — pi/pi-rs/CLAUDE.md is only edited; no move out of pi/CLAUDE.md or prime/CLAUDE.md and no test requiring the file for all 11 crates is in the diff.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — Scope: only pi is covered. pi declares both constants (pi/pi-rs/src/lib.rs:210, :212) and contract_constants_are_pinned pins both; no other crate's lib.rs is in the diff, and the Design table is not in the given requirements, so 10_000 could not be compared with it.
- R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000
- finding R5 (2026-12-24, reviewer both): NOT-BUILT — pi's 120_000_000 is commented 'Provisional: 50000000 digits take 22 s' (pi/pi-rs/src/lib.rs:211) and called provisional in pi/pi-rs/CLAUDE.md; no over-limit measurement, no under-limit measurement within 10%, and no spec amendment with SIZE, wall-clock, max RSS and CPU time is in the diff.
- R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer both): DIFFERS — Scope: only pi is covered. pi satisfies it: Cli takes SIZE, --show, --yes, --smoke; try_run (pi/pi-rs/src/main.rs:265) reads input only when neither SIZE nor --smoke is given, and refuse_large_run (main.rs:70) returns exit 1 naming --yes before calculate; no other binary is in the diff.
- R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): DIFFERS — Scope: only pi is covered. pi satisfies it: try_run renders clap's usage and returns 2 without a terminal, and prompt_size (pi/pi-rs/src/main.rs:206) prints an empty line and the exact message, exit 1, at EOF (test prompt_at_end_of_input_exits_1); no other binary is in the diff.
- R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): DIFFERS — Without --show pi still prints a 'π = 3.14...' preview line to stdout for SIZE up to 1,000,000, and for SIZE up to 100 that preview holds every computed digit (test size_writes_the_file_and_reports_in_order asserts 'π = 3.1415926535…' for SIZE 10 without --show); the --show line does precede the summary. Other binaries are not in the diff.
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for clap parsing in factorial-rs; no factorial file is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_cli_contract_harness.py; it is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for the Makefile template, rendered Makefiles, a contract mode in rust-check.sh and a test requiring tests/cli.rs; none is in the diff (only pi's own tests/cli.rs changes).
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats changes; none is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): DIFFERS — Scope: only pi is covered. pi drops prompt_digits_with, confirm_large_digits_with, read_line_from and the display prompt with their tests, leaving one read_line in prompt_size (pi/pi-rs/src/main.rs:206) covered by new tests; no other binary is in the diff.
- R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — Only the pi documentation is present: pi/pi-rs/CLAUDE.md Usage and one bullet in the root README's pi section (README.md:158), not a CLI table row; no ADR-0058, root CLAUDE.md or other crate CLAUDE.md change is in the diff.
- R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — Scope: only pi is covered. pi satisfies it: pub fn run has the required parameters and returns i32 (pi/pi-rs/src/main.rs:303), main is under cfg(not(tarpaulin_include)) and passes unlocked stdout and stderr, and in-process tests use temp dirs and cover the prompt and its EOF; no other crate is in the diff.
- R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- finding R17 (2026-12-24, reviewer both): DIFFERS — Only the pi half is present: pi/pi-rs/.cargo/mutants.toml main.rs entries are re-anchored by the +17 line shift; no other crate's file, tests/test_mutants_exclusions.py or its pre-push wiring is in the diff.
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for the concurrent xargs run in scripts/pre-push and its bats cases; neither file is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for a root Makefile test-rust target and makefile.bats coverage; neither is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for nextest.toml slow-timeout, ci.yml timeout-minutes and a guarding test; none is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli SKILL.md, which lives in ai-config; it is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; neither crate is in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_crate_uniformity.py; the file is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes (sq, factorial) and the R1 test; none are in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for the test and the pi and prime CLAUDE.md moves; the diff only edits goldbach/goldbach-rs/CLAUDE.md, which exists.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): NOT-BUILT — The goldbach part is present and conforms: goldbach/goldbach-rs/src/lib.rs:76 SMOKE_SIZE u64 = 3, goldbach/goldbach-rs/src/lib.rs:78 LARGE_RUN_THRESHOLD Some(6), equal to the R5 amendment, both pinned by contract_constants_are_pinned (goldbach/goldbach-rs/src/lib.rs:87). The Design table is not among the inputs, so the value 3 was not checked against it. The other crates this requirement names are not in the diff.
- R4 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- finding R5 (2026-12-24, reviewer both): NOT-BUILT — The goldbach part is present and conforms: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md:494 records SIZE, wall-clock, max RSS and CPU for 4, 5 and 6; 5 took 11.17 s, 6 hit timeout 61 with 52.58 s of CPU, so 6 is the smallest over the limit. No new measurement for the other crates is added by this diff.
- R5 -> After each binary's rewrite, its LARGE_RUN_THRESHOLD is measured on `claude`, or while `claude` is busy on `workstation` and related to `claude` by a run timed on both, as the smallest SIZE whose release run exceeds 60 s wall-clock or 8 GiB maximum resident memory, each probe that may pass the limit under `timeout 61` and all under `/usr/bin/time` with no `ulimit -v`, a timed-out probe counting only when its CPU time shows it was computing, or `None` when the crate's range check rejects every such SIZE; for e, factorial and pi, whose SIZE is a count and not an exponent, it is a SIZE measured over the limit, with a SIZE at most 10% smaller measured under it; each value is recorded as an amendment to this spec with SIZE, wall-clock, max RSS and CPU time. — the operator allowed performance tests on `workstation` on 2026-12-24
- finding R6 (2026-12-24, reviewer both): NOT-BUILT — The goldbach part is present and conforms: goldbach/goldbach-rs/src/main.rs:111 try_run takes size, --show, --yes and --smoke, reads input only in prompt_size, and refuses at or above 6 without --yes with exit 1 before calculate creates the file. The other crates this requirement names are not in the diff.
- R6 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): NOT-BUILT — The goldbach part is present and conforms: goldbach/goldbach-rs/src/main.rs:111 returns 2 with clap's usage when stdin is not a terminal, and goldbach/goldbach-rs/src/main.rs:61 prints the empty line and the exact no-input message with SMOKE_SIZE, exit 1. The other crates this requirement names are not in the diff.
- R7 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): NOT-BUILT — The goldbach part is present and conforms: goldbach/goldbach-rs/src/main.rs:87 calculate copies the pairs to stdout only when show is set, before the Found line; tests at goldbach/goldbach-rs/src/main.rs:305 and goldbach/goldbach-rs/src/main.rs:315 compare the whole stdout. The other crates this requirement names are not in the diff.
- R8 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for factorial-rs argument parsing; no factorial file is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/cli_contract.py; it is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_cli_contract_harness.py; it is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/crate_templates/Makefile, rust-check.sh and the test requiring tests/cli.rs; none are in the diff, though goldbach-rs/tests/cli.rs is.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): NOT-BUILT — The goldbach part is present and conforms: the prompt_n retry loop and its Cursor tests are removed, and prompt_size (goldbach/goldbach-rs/src/main.rs:61) asks once, with tests for an answer, a bad answer and EOF. The other crates this requirement names are not in the diff.
- R14 reviewed: the re-prompt loop of goldbach and its tests are gone, one `read_line` is left; done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): NOT-BUILT — Looked for ADR-0058, root CLAUDE.md and the root README CLI table; none are in the diff. goldbach-rs/CLAUDE.md and the goldbach bullet at README.md:131 do describe the new usage.
- R15 reviewed: the docs of goldbach are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): NOT-BUILT — The goldbach part is present and conforms: goldbach/goldbach-rs/src/main.rs:150 is pub fn run(cli, stdin_is_tty, input, out, err, dir) -> i32, main (goldbach/goldbach-rs/src/main.rs:169) is excluded from tarpaulin and passes unlocked stdout and stderr, and the unit tests cover the R6-R8 paths in temp dirs. The other crates this requirement names are not in the diff.
- R16 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — Looked for .cargo/mutants.toml, tests/test_mutants_exclusions.py and scripts/pre-push; none are in the diff. For goldbach, lib.rs only gains lines after line 73, so entries anchored on earlier lib.rs lines do not move.
- R17 reviewed: the nine anchors sit in lib.rs lines 14-20, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for the root Makefile test-rust target and tests/scripts/makefile.bats; neither is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/crate_templates/nextest.toml, the ci.yml template and the test of both bounds; none are in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli SKILL.md; it is an ai-config file and is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; neither crate is in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_crate_uniformity.py checks on Cargo.toml; the file is not in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — No Cargo.toml is in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for a test requiring all CLAUDE.md files and the pi/prime moves; only an edit to twin-primes-rs/CLAUDE.md is present.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — twin-primes declares SMOKE_SIZE = 3 and LARGE_RUN_THRESHOLD = Some(11) and pins both in smoke_size_and_large_run_threshold; Some(11) equals the R5 record, but the Design table is not in requirements.md, so 3 could not be checked against it. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown.
- R4 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- finding R5 (2026-12-24, reviewer both): DIFFERS — The recorded twin-primes probes ran on `workstation`, not on `claude` as required, and `timeout 61` wrapped only the N=11 probe, not each probe; the 11 probe does show 60.98 s CPU time. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown.
- R5 reviewed: 11 is over the limit and 10 under it on both machines: the record above gives the times on `claude` from 2026-12-03 beside the probes on `workstation`, which R5 as amended for goldbach allows; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer both): DIFFERS — For twin-primes the arguments, no stdin read with SIZE or --smoke, and the exit-1 refusal naming --yes before any file is created all match. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown.
- R6 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): DIFFERS — For twin-primes the exit 2 with clap usage, and the empty line, exact EOF message and exit 1 at the prompt, all match. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown.
- R7 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): DIFFERS — For twin-primes pairs reach stdout only with --show and before the Found/Saved summary; `--smoke --show` deliberately shows none. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown.
- R8 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — No factorial file is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — scripts/cli_contract.py is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — tests/test_cli_contract_harness.py is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — No Makefile template, rust-check.sh contract mode or test requiring tests/cli.rs in every crate is in the diff; only twin-primes' own tests/cli.rs is.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Neither scripts/pre-push nor tests/scripts/pre_push.bats is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): NOT-BUILT — No removal of a read_line prompt path or of an io::Cursor test is in the diff; the removed twin-primes code took a mandatory argument and had neither.
- R14 reviewed: the re-prompt loop of twin-primes and its tests are gone, one `read_line` is left; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — The twin-primes CLAUDE.md describes the new usage, but ADR-0058, root CLAUDE.md and the other crates' files are not in the diff, and the root README change is to a prose bullet, not to a CLI table row.
- R15 reviewed: the docs of twin-primes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — twin-primes has the required run signature, a tarpaulin-excluded main passing unlocked stdout and stderr, and in-process tests of the R6-R8 paths in temp dirs. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown.
- R16 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — No .cargo/mutants.toml, tests/test_mutants_exclusions.py or pre-push change is in the diff, so no re-anchoring is shown.
- R17 reviewed: the five anchors sit in lib.rs lines 16-100, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — scripts/pre-push and its bats file are not in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — No root Makefile test-rust target or makefile.bats change is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — No nextest.toml, ci.yml template or bound test is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — The math-new-cli skill is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — No clique or pfactor file is in the diff.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — No change to tests/test_crate_uniformity.py or any Cargo.toml in the diff.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — No Cargo.toml appears in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Only descartes-rs/CLAUDE.md is edited; no test requiring the 11 files and no pi/prime move appears.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — Scope only: descartes declares SMOKE_SIZE: u64 = 2 and LARGE_RUN_THRESHOLD: Option<u64> = None, both pinned by contract_constants_are_pinned. Every other crate the requirement names is absent from this diff.
- R4 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec
- finding R5 (2026-12-24, reviewer both): DIFFERS — Scope only: the added amendment records descartes as None with SIZE, wall-clock, RSS and CPU time; K = 8, the range maximum, took 26.02 s and 285 MB, under both limits. It was measured on claude while busy (load 24 to 30), not on workstation, which can only lengthen a run and so does not weaken None. Measurements for the other crates are not added here.
- R5 reviewed: the record above gives the time of the largest K, which is under the limit, so the threshold is `None`; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer both): DIFFERS — Scope only: descartes takes [K] --show --yes --smoke, --smoke sets the size so the prompt is not reached, and refuse_large_run exits 1 naming --yes before a file is opened (never triggered, threshold None). Every other crate the requirement names is absent from this diff.
- R6 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): DIFFERS — Scope only: descartes prompts once; EOF prints an empty line, then the exact 'Error: no input; pass SIZE as an argument (e.g. descartes 2).' and exits 1; a non-terminal bare run is a usage error, exit 2. Every other crate the requirement names is absent from this diff.
- R7 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): NOT-BUILT — The code that prints result lines and its order against the summary is not in any hunk; the only related test compares --smoke --show with a plain run, not --show output.
- R8 reviewed: the distinct curvatures are the result lines; the drawing and the counts are the summary, as in descartes.py; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — No factorial file in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — No change to scripts/cli_contract.py in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — No change to tests/test_cli_contract_harness.py in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — No Makefile template, rendered Makefile, rust-check.sh or test requiring tests/cli.rs in the diff.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — No change to scripts/pre-push or tests/scripts/pre_push.bats in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): DIFFERS — Scope only: descartes' re-prompt loop and its reprompt_* tests are removed and replaced by single-prompt tests (non-integer, out of range, K_MAX). Every other crate the requirement names is absent from this diff.
- R14 reviewed: the re-prompt loop of descartes and its tests are gone, one `read_line` is left; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): DIFFERS — Scope only: descartes-rs/CLAUDE.md describes the new usage; ADR-0058, root CLAUDE.md, the root README.md CLI table and the other crates' CLAUDE.md are not in the diff.
- R15 reviewed: the docs of descartes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — Signature differs in descartes itself: run(argv, stdin, term: &Terminal, out_dir, stdout, stderr) -> i32, not run(cli, stdin_is_tty: bool, input, out, err, dir); clap parses inside run. The diff adds a spec note giving this reason, but requirements.md still has the old shape. pub, i32 return, unlocked stdout and stderr, coverage-excluded main and temp-dir tests hold. Other crates are not in the diff.
- R16 reviewed: descartes meets R16 as amended for it above; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — No .cargo/mutants.toml and no tests/test_mutants_exclusions.py change in the diff, though main.rs and lib.rs lines shift; whether descartes has entries that need re-anchoring cannot be told from the diff.
- R17 reviewed: its one exclusion is in lib.rs line 857, above the new constants, so it does not move; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — No change to scripts/pre-push or its bats file in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — No root Makefile or makefile.bats change in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — No nextest.toml or ci.yml template, rendered copy or bound test in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — The math-new-cli skill file is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — No clique or pfactor file in the diff; tests/test_rust_smoke_sizes.py still lists both in NOT_YET.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for a change to tests/test_crate_uniformity.py; the diff does not contain that file.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes (sq profile.release, factorial clap entry); the diff contains no Cargo.toml.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Only an edit to the existing pfactor/pfactor-rs/CLAUDE.md is present; no test requiring the file in every crate and no pi or prime content move.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): NOT-BUILT — No SMOKE_SIZE or LARGE_RUN_THRESHOLD declaration or pinning test is in the diff; pfactor is exempt under R22.
- R4 reviewed: R22 excepts pfactor, which takes no SIZE; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R5 (2026-12-24, reviewer both): NOT-BUILT — No measurement is added; factorial, e, goldbach and twin-primes records appear only as unchanged context lines, the other SIZE crates' records are not shown, and pfactor takes no SIZE.
- R5 reviewed: pfactor takes no SIZE (R22), so it has no threshold; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R6 (2026-12-24, reviewer both): NOT-BUILT — Looked for SIZE/--show/--yes parsing and the threshold refusal; none is in the diff, and pfactor takes no SIZE.
- R6 reviewed: pfactor takes no SIZE (R22); its `--smoke` is that of R22; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R7 (2026-12-24, reviewer both): NOT-BUILT — The terminal prompt, its EOF message and the other binaries are absent; only pfactor's exit 2 with usage on a non-terminal stdin is shown (tests/cli.rs no_arguments_with_a_piped_stdin_exits_2_with_usage_and_reads_nothing).
- R7 reviewed: with no arguments pfactor exits 2 with usage and never reads stdin (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R8 (2026-12-24, reviewer both): NOT-BUILT — Looked for --show handling of result lines; none is in the diff, and pfactor has no --show.
- R8 reviewed: pfactor prints its factorizations, as `pfactor.py` does; it takes no SIZE and has no `--show` (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — No factorial source file is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — scripts/cli_contract.py is not in the diff; it is only referred to in comments and docs.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — tests/test_cli_contract_harness.py is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — No Makefile template, rust-check.sh or test requiring tests/cli.rs is in the diff.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer A): NOT-BUILT — No scripts/pre-push or tests/scripts/pre_push.bats change is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): NOT-BUILT — No removal of read_line prompt paths or io::Cursor tests is in the diff.
- R14 reviewed: pfactor has no prompt; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R15 (2026-12-24, reviewer both): NOT-BUILT — Only pfactor's own CLAUDE.md files and README are updated; ADR-0058, root CLAUDE.md, the root README.md CLI table and the other crates' CLAUDE.md are not in the diff.
- R15 reviewed: the docs of pfactor are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): NOT-BUILT — The pfactor clause is satisfied (lib.rs:245 run(args, out, err), called by main with unlocked handles per its CLAUDE.md, in-process --smoke tests); the run(cli, stdin_is_tty, input, out, err, dir) shape and tests of the other crates are not in the diff.
- R16 reviewed: pfactor meets R16 as amended for it above; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R17 (2026-12-24, reviewer A): NOT-BUILT — No .cargo/mutants.toml or tests/test_mutants_exclusions.py change is in the diff.
- R17 reviewed: its one exclusion is in trial.rs, which is unchanged; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — No scripts/pre-push or pre_push.bats change is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — No root Makefile test-rust target or makefile.bats change is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — No nextest.toml template, ci.yml timeout or test of either bound is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — The math-new-cli skill is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — The pfactor half is built (constants at lib.rs:323 and 326 and pinned by contract_constants_match_the_python_program, --smoke at lib.rs:252, no file written and no-argument exit 2 tested in tests/cli.rs); the clique half is not in the diff, and clique remains in NOT_YET.
- R22 reviewed: done for pfactor in this PR; clique follows, Task 24 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding N6 (2026-12-24, reviewer both): VIOLATED — pfactor/pfactor.py is a <project>/<module>.py program file and the diff changes it; only main()'s docstring changes, with no behaviour change, but the non-goal has no exception for that.
- N6 reviewed: only a docstring sentence that this PR makes false changes, which N6 as amended above allows
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for a change to tests/test_crate_uniformity.py comparing the Cargo.toml sections; the diff does not touch that file.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml changes (sq release profile, factorial clap entry); the diff contains no Cargo.toml.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for pi-rs/prime-rs CLAUDE.md moves and a test requiring every crate CLAUDE.md; only clique-rs/CLAUDE.md is edited.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): NOT-BUILT — Looked for SMOKE_SIZE / LARGE_RUN_THRESHOLD declarations and pinning tests; none in the diff (clique is exempt under R22).
- R4 reviewed: R22 excepts clique, which takes no SIZE; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- finding R5 (2026-12-24, reviewer both): NOT-BUILT — Looked for threshold measurements recorded as amendments; none in the diff (clique has no threshold).
- R5 reviewed: clique takes no SIZE (R22), so it has no threshold; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- finding R6 (2026-12-24, reviewer both): NOT-BUILT — Looked for SIZE/--show/--yes handling and the threshold refusal; none in the diff. Clique takes no SIZE and gains only --smoke.
- R6 reviewed: clique takes no SIZE (R22); its `--smoke` is that of R22; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- finding R7 (2026-12-24, reviewer both): NOT-BUILT — Looked for the terminal prompt, its EOF message and an assertion on clap's usage; none in the diff. For clique only exit code 2 with no arguments is tested (tests/cli.rs no_argument_exits_2_without_reading_stdin, stderr discarded).
- R7 -> With no arguments, every binary exits 2 with clap's usage when stdin is not a terminal; when it is a terminal, a binary that takes a SIZE prompts once, and an EOF there prints an empty line, then `Error: no input; pass SIZE as an argument (e.g. <bin> <SMOKE_SIZE>).`, and exits 1. — clique and pfactor have no prompt and exit 2 at a terminal too (R22)
- finding R8 (2026-12-24, reviewer both): NOT-BUILT — Looked for --show handling; none in the diff. Clique has no --show and prints its Size: line without it, as R22 needs.
- R8 -> In a binary that takes a SIZE, without `--show` no result line reaches stdout; with `--show` the result lines print before the summary. — clique and pfactor have no `--show`, and R22 needs their result on stdout
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for factorial's clap parser; no factorial file is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/cli_contract.py --rust; that file is not in the diff, only comments and a test that refer to it.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_cli_contract_harness.py; it is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for the template Makefile, the rust-check.sh contract mode and a test requiring tests/cli.rs; none in the diff.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats changes; none in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): NOT-BUILT — Looked for removed read_line prompts and io::Cursor tests; the diff removes none.
- R14 reviewed: clique has no prompt; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- finding R15 (2026-12-24, reviewer both): NOT-BUILT — Looked for ADR-0058, root CLAUDE.md and the root README.md CLI table; none in the diff. Only clique/README.md and clique/clique-rs/CLAUDE.md describe the new usage.
- R15 reviewed: the docs of clique are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — R16 exempts only pfactor from run(cli, stdin_is_tty, input, out, err, dir), but clique's driver in src/cli.rs (run_timed) takes raw args, out, err and clocks and parses them itself, with no stdin_is_tty, input or dir.
- R16 -> Every crate's CLI logic is a `pub fn run(cli, stdin_is_tty: bool, input: impl BufRead, out: impl Write, err: impl Write, dir: &Path) -> i32` called by a coverage-excluded `main()` that passes unlocked stdout and stderr, with in-process unit tests of every R6-R8 path, including the terminal prompt and its EOF, writing only into a temp dir; pfactor's `run` takes `(args, out, err)`, because that program has no prompt and writes no file, and clique's takes the arguments, the two output streams, a pool builder, a signal hook and a clock, because it has no prompt and writes only to the path given with `--svg`. — clique's `run` was already public and injected
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — Looked for a .cargo/mutants.toml re-anchor and tests/test_mutants_exclusions.py; neither is in the diff, although clique's src/cli.rs shifts lines. Whether clique has exclusions to re-anchor is not visible.
- R17 reviewed: clique-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for the concurrent pre-push runner and its bats cases; none in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for the root make test-rust target and its bats test; none in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for nextest.toml slow-timeout, coverage timeout-minutes and their test; none in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli skill text; no such file is in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — The clique half is complete: src/lib.rs declares and pins both constants, cli.rs parse_args runs CONTRACT_ARGS for --smoke, and tests/cli.rs covers exit 0, the expected line, no file, and no arguments exiting 2 with stdin held open. Looked for pfactor's constants and --smoke; no pfactor file is in the diff.
- R22 reviewed: done for clique in this PR and for pfactor in math#339; `tests/test_rust_smoke_sizes.py` compares the constants with a second copy, because clique has no Python twin
- R5 reviewed: zeta measured 2026-12-24 on `workstation` (`claude` was busy), release build of the rewritten binary, 32 threads: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 6.47 s, 43 MB, 172 s; 6, stopped by `timeout 61` after 1,671 s of CPU time, and in full 191 s, 415 MB, 3,600 s of CPU time with another job on the machine, all under `/usr/bin/time` with no `ulimit -v`. `claude` had 6.42 s and 130.82 s on 2026-12-03 (`zeta/README.md`)
- R5 reviewed: zeta's `--refine` multiplies the work, so a refined run has its own limit, 5, a private constant beside the public one: `zeta 4 --refine` took 6.79 s, and `zeta 5 --refine` was stopped by `timeout 61` after 1,288 s of CPU time. `cli_contract.py` checks only the public constant; the crate's tests check both
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_crate_uniformity.py; no hunk in the diff touches it.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — Looked for Cargo.toml hunks (sq profile, factorial clap entry); the diff has none.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — Looked for a test requiring <crate>-rs/CLAUDE.md and for the pi and prime moves; only zeta/zeta-rs/CLAUDE.md is edited.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): DIFFERS — Scope: zeta declares SMOKE_SIZE = 2 and LARGE_RUN_THRESHOLD = Some(6), matching the R5 amendment, and size_constants_are_pinned pins both. The diff converts only zeta; the other crates the requirement covers are not in it.
- R4 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24); `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec
- finding R5 (2026-12-24, reviewer both): DIFFERS — Scope: zeta's amendment gives SIZE, wall-clock, max RSS and CPU time, relates workstation to claude by SIZE 5 (6.47 s against 6.42 s), and the timed-out SIZE 6 probe shows 1,671 s of CPU time; it does not state /usr/bin/time or the absence of ulimit -v. The diff converts only zeta; the other crates the requirement covers are not in it.
- R5 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- finding R6 (2026-12-24, reviewer both): DIFFERS — Scope: zeta accepts SIZE [--show] [--yes] and --smoke, reads no stdin with either, and refuses N >= 6 without --yes with exit 1 before touching a file; it also refuses N = 5 with --refine, below the public constant, as the R5 amendment records. The diff converts only zeta; the other crates the requirement covers are not in it.
- R6 -> Every binary that takes a SIZE accepts `SIZE [--show] [--yes]` and `--smoke`, never reads stdin when SIZE or `--smoke` is given, and refuses a SIZE at or above a non-`None` LARGE_RUN_THRESHOLD without `--yes` by exiting 1 before writing any file, with a message naming `--yes`; a crate may refuse a smaller SIZE too when an option of its own multiplies the work. — `zeta 5 --refine` runs for minutes where `zeta 5` takes 6 s
- finding R7 (2026-12-24, reviewer both): DIFFERS — Scope: zeta exits 2 with clap's usage without a terminal, and EOF at its single prompt prints a newline then 'Error: no input; pass SIZE as an argument (e.g. zeta 2).' and exits 1. The diff converts only zeta; the other crates the requirement covers are not in it.
- R7 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- finding R8 (2026-12-24, reviewer both): DIFFERS — Scope: zeta prints the table to stdout only with --show, before the summary (--smoke ignores --show). The diff converts only zeta; the other crates the requirement covers are not in it.
- R8 reviewed: the table rows are the result lines; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — Looked for a factorial change; the diff has none.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/cli_contract.py and its --rust mode; no hunk in the diff touches it.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — Looked for tests/test_cli_contract_harness.py; no hunk in the diff touches it.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/crate_templates/Makefile, a rust-check.sh contract mode and a test requiring tests/cli.rs; none is in the diff, which only extends zeta's own tests/cli.rs.
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): DIFFERS — Scope: zeta's re-prompt loop and the tests that drove it are removed, with tests of the single prompt added. The diff converts only zeta; the other crates the requirement covers are not in it.
- R14 reviewed: the re-prompt loop of zeta and its tests are gone, one `read_line` is left; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- finding R15 (2026-12-24, reviewer both): DIFFERS — Scope: only zeta/zeta-rs/CLAUDE.md (and zeta/README.md) describe the new usage; ADR-0058, root CLAUDE.md, the root README.md CLI table and the other crates' CLAUDE.md files are not in the diff.
- R15 reviewed: the docs of zeta are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): DIFFERS — Scope: zeta's run has the required shape and returns i32, main() is coverage-excluded and passes unlocked stdout and stderr, and in-process tests cover the R6-R8 paths, using temp dirs or an in-memory store. The diff converts only zeta; the other crates the requirement covers are not in it.
- R16 reviewed: zeta-rs has exactly this `run`; a failed write exits 4 and not 1, because the zeta spec gives it that code; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — Looked for a .cargo/mutants.toml hunk re-anchoring exclude_re entries, and for tests/test_mutants_exclusions.py; neither is in the diff, although zeta's main.rs, lib.rs, verify.rs and spacing.rs all shift lines. The diff cannot show whether zeta has line-anchored entries.
- R17 reviewed: `zeta-rs/.cargo/mutants.toml` has no exclusions, so there is nothing to re-anchor
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Looked for a root Makefile test-rust target and tests/scripts/makefile.bats; neither is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — Looked for scripts/crate_templates/nextest.toml, the coverage job timeout and their test; none is in the diff.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — Looked for the math-new-cli skill file; the diff does not contain it.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; the diff has neither, and tests/test_rust_smoke_sizes.py still lists clique in NOT_YET.
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R1 (2026-12-24, reviewer A): NOT-BUILT — Looked for Cargo.toml comparison tests; only the pre-existing TestCargoTomlShape header appears, as context.
- R1 reviewed: already on master: built by math#180
- finding R2 (2026-12-24, reviewer both): NOT-BUILT — No Cargo.toml is in the diff.
- R2 reviewed: already on master: built by math#180
- finding R3 (2026-12-24, reviewer both): NOT-BUILT — No new crate CLAUDE.md, no test requiring one, and no pi/prime move; only one-line edits to fib-rs and sq-rs CLAUDE.md.
- R3 reviewed: already on master: built by math#180
- finding R4 (2026-12-24, reviewer both): NOT-BUILT — No src/lib.rs is in the diff, so no SMOKE_SIZE or LARGE_RUN_THRESHOLD declaration or pinning test.
- R4 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- finding R5 (2026-12-24, reviewer both): NOT-BUILT — No threshold measurement or spec amendment is in the diff.
- R5 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- finding R6 (2026-12-24, reviewer both): NOT-BUILT — No Rust source is in the diff: no SIZE/--show/--yes/--smoke handling.
- R6 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- finding R7 (2026-12-24, reviewer both): NOT-BUILT — No Rust source is in the diff: no no-argument or prompt/EOF handling.
- R7 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- finding R8 (2026-12-24, reviewer both): NOT-BUILT — No Rust source is in the diff: no --show output handling.
- R8 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- finding R9 (2026-12-24, reviewer both): NOT-BUILT — No factorial source or Cargo.toml is in the diff.
- R9 reviewed: already on master: built by math#180
- finding R10 (2026-12-24, reviewer both): NOT-BUILT — The only change to scripts/cli_contract.py is a comment (run_matrix to _run_contract); the --rust mode is not in the diff.
- R10 reviewed: already on master: built by math#323
- finding R11 (2026-12-24, reviewer A): NOT-BUILT — tests/test_cli_contract_harness.py is not in the diff.
- R11 reviewed: already on master: built by math#323
- finding R12 (2026-12-24, reviewer both): NOT-BUILT — Partly evidenced. Present: the template test target runs rust-check.sh test then contract (scripts/crate_templates/Makefile:17-18), rendered to all 15 crate Makefiles, with a recipe test (tests/test_crate_uniformity.py:369) and a tests/cli.rs test (context, :363). Not found: the wrapper code that runs `python3 ../../scripts/cli_contract.py --rust .` under its CARGO_HOME and offline setting; scripts/rust-check.sh shows only a pre-existing contract-mode branch as context and a comment edit.
- R12 reviewed: done: this PR adds the template line and the test for it; the `contract` mode and the `tests/cli.rs` test are on master (math#323)
- finding R13 (2026-12-24, reviewer both): NOT-BUILT — Neither scripts/pre-push nor tests/scripts/pre_push.bats is in the diff.
- R13 reviewed: already on master: built by math#323
- finding R14 (2026-12-24, reviewer both): NOT-BUILT — No Rust source or test is in the diff, so no read_line path removal.
- R14 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- finding R15 (2026-12-24, reviewer both): NOT-BUILT — No ADR-0058, and no usage or CLI-table change; the docs edits only extend the `make test` description in root CLAUDE.md, README.md, fib-rs and sq-rs CLAUDE.md and zeta/README.md.
- R15 reviewed: this PR updates every line that says what `make test` runs; ADR-0058, root CLAUDE.md and the README section follow in the next PR, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- finding R16 (2026-12-24, reviewer both): NOT-BUILT — No Rust source is in the diff: no run() function or unit tests.
- R16 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- finding R17 (2026-12-24, reviewer both): NOT-BUILT — No mutants.toml, tests/test_mutants_exclusions.py or pre-push change is in the diff.
- R17 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- finding R18 (2026-12-24, reviewer both): NOT-BUILT — Neither scripts/pre-push nor tests/scripts/pre_push.bats is in the diff.
- R18 reviewed: already on master: built by math#180
- finding R19 (2026-12-24, reviewer both): NOT-BUILT — Neither the root Makefile (test-rust target) nor tests/scripts/makefile.bats is in the diff.
- R19 reviewed: already on master: built by math#180
- finding R20 (2026-12-24, reviewer both): NOT-BUILT — No nextest.toml or coverage timeout-minutes change; the ci.yml template change only adds a paths entry, and TestRustTimeBounds appears only as context.
- R20 reviewed: already on master: built by math#180
- finding R21 (2026-12-24, reviewer both): NOT-BUILT — The ai-config math-new-cli SKILL.md is not in the diff.
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- finding R22 (2026-12-24, reviewer both): NOT-BUILT — No clique or pfactor source is in the diff: no CONTRACT_ARGS or CONTRACT_EXPECT.
- R22 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- R20 -> `scripts/crate_templates/nextest.toml` sets `slow-timeout = { period = "25s", terminate-after = 3 }` on the default profile, rendered to all 15 crates (widened only to keep 3× headroom over the slowest test measured on `claude`, the Mac Studio and 4-CPU CI, recorded as an amendment), the rendered `ci.yml` coverage job sets `timeout-minutes: 30`, and a test fails if either bound is removed. — zeta's `e2e_refine_at_n_3_brackets_every_odlyzko_zero_more_tightly` took 14.0 to 23.3 s in its last six CI runs up to 2026-12-25, which left 1.9 times and not 3 times; no other crate had a test over 9 s in its last six

## Multi-Lens Review

Reviewed at commit: `218a2e4` (round 1, before the revisions below)

### Goal-Fit

Finding: Worth building. The premise was reproduced: a debug collatz with no argument and an open stdin printed `Enter N (...)` and hung until killed; twin-primes exits 2. The `read_line` counts match. The harness changes a verdict through CI and ci-gate. Defect: the pre-push arm (old R13) runs the Rust mode on pushes that touch only `cli_contract.py`, which build nothing, so a fresh worktree is refused (exit 2) and an old one checks stale binaries.
Assumption: the debug binaries finish the six smoke cases inside the 60 s case timeout on a 2-vCPU runner. Refuted as a risk by the Risk lens's measurement: all 11 run at SMOKE_SIZE in at most 0.41 s.
Disposition: Addressed. R13 now runs the harness's fixture tests and no Rust binary; the 11 binaries are checked by each crate's CI `make test`.

### Ergonomics

Finding: the same pre-push defect, found independently. The obvious fix (build first) costs minutes per push, because 5 crates compile GMP/MPFR in a cold per-checkout `CARGO_HOME`.
Assumption: tarpaulin, run without `--follow-exec`, counts `main.rs` lines exercised only by subprocess tests. If not, deleting the in-process `io::Cursor` tests (R14) drops coverage below 90%.
Disposition: Addressed. R16 requires an injectable `run(cli, stdin_is_tty, input, out)` with in-process tests of every contract path, including the terminal prompt. Operator also added concurrent local tests (R18, R19) after asking whether the build is parallel.

### Risk

Finding: N4 froze the 4 `.cargo/mutants.toml` files while R4 and R14 move the `file:line:col` positions their `exclude_re` patterns pin. About 25 equivalent mutants would silently return as "missed", and survivors are green. Minor:
- R5's probes had no time or memory cap;
- the harness assumed `./target`;
- twin-primes has no `tests/cli.rs`, although nextest still builds its binary.
Assumption: the rewritten `main.rs` logic, including R7's terminal branch, can be covered in-process.
Disposition: Addressed. R17 re-anchors the patterns and adds a test that each matches a listed mutant; N4 now forbids adding or removing exclusions. R5 runs each probe under `timeout 61` and `ulimit -v 8388608`. R10 resolves the target directory with `cargo metadata`. The twin-primes wording is corrected. R16 covers the assumption.

### Adversarial Spec Review (comparison/judge designs only)

N/A — spec has no comparison/evaluator/ambiguous-criteria trigger.

### Round 2

Reviewed at commit: `7ebf29b` (round-1 revisions and parallel local tests)

**Goal-Fit.**
- Finding: the harness's binary was fresh only because every crate happens to have an integration
  test; cargo builds binaries only for those. Round 1's "twin-primes has no `tests/cli.rs`" was
  false (11 of 11 have one).
- Disposition: Addressed. The rendered `test` target runs `cargo build` before the harness, a
  test requires `tests/cli.rs` in all 11 (R12), and the false sentence is removed.

**Ergonomics.**
- Finding: R18 removed the "more than 6: skip" macOS guard without evidence, and its log-only
  output would show nothing during a hang.
- Measurement: on the Mac Studio, the 8 Python suites ran 4 at a time with no hang and no leftover
  `resource_tracker` processes. pi and e failed on a separate spawn-precision bug, fixed in
  math#174.
- Disposition: Addressed. The guard's removal now rests on that measurement. R18 gained per-job
  status files, missing status = FAIL and a killed-job bats case. The default job count is 8,
  because every development machine is workstation-class. V5 and V6 require macOS runs.

**Risk.**
- Finding 1: measuring thresholds on pre-rewrite binaries would record the pi and prime deadlock
  as a threshold. That deadlock was fixed in math#175.
- Finding 2: `ulimit -v` caps virtual size, and the rayon crates reserve GiB at small sizes.
- Finding 3: R16's signature dropped `err` and `dir`.
- Finding 4: xargs exit-status semantics.
- Finding 5: R17's test would run where the drift does not happen.
- Disposition: Addressed. R5 measures after each rewrite, using max RSS and CPU-time evidence and
  no `ulimit -v`. R16 adds `err` and `dir`, with unlocked stdout and stderr. R18 uses status files.
  R17's anchor check moves into the rendered `mutants` recipe.

**Added by the operator after round 2:**
- R20: system GMP and MPFR for the 5 `rug` crates.
- R21: the nextest `slow-timeout` bound.

Both follow measurements made while fixing math#174-#177.

### Round 3

Reviewed at commit: `815dae0` (round-2 dispositions, R20 system GMP/MPFR, R21 nextest bound)

**Goal-Fit.**
- Finding: R20 (system GMP/MPFR) rested on two false premises.
  - The from-source cost is already cached in `~/.cache/gmp-mpfr-sys`, outside the worktree and
    `.cache/`: a fresh clone builds fib-rs in 4 s.
  - MPC, which `rug`'s default `complex` feature needs, is installed nowhere.
- Also: machete would flag the new dependency, against R1's identical-`[package]` rule, and N7
  understated the CI-visible changes.
- Disposition: Addressed. R20 and V7 dropped, with a Backlog row for caching GMP across CI
  rust-cache misses. N7 now enumerates every CI-visible change.

**Ergonomics.**
- Finding: R20 fails on the Mac Studio (`gmp.h` not found; Homebrew is not on the compiler's
  search path) and in both mutation workflows, which install no GMP/MPFR dev packages.
- Measurement for R21: the slowest tests are e 6.07 s and pi 4.12 s, 6.48 s at 4 CPUs, unchanged
  with 8 crates running concurrently. Nested parallelism is not a problem, because root bats runs
  before the sub-project loop.
- Also: the `math-new-cli` skill predates the templates.
- Disposition: Addressed. R20 dropped. The bound is fixed at 10 s × 3 with the measurements
  recorded, and the new R21 updates `math-new-cli`.

**Risk.**
- Finding: R20 does not build as written (`mpc.h: No such file or directory`). It needs `rug`
  `default-features = false` plus `std`, or `libmpc-dev` in every workflow. It would also make
  release binaries dynamically linked, so the SBOM would attest a bundled GMP they no longer
  contain.
- Secondary findings:
  - R17's anchor check listed configured mutants, which already exclude the patterns, so it always
    failed.
  - R21 left the parallel coverage job unbounded.
  - The bound on the default profile also applies to un-retried local runs.
- Disposition: Addressed. R20 dropped. R17 lists with `--no-config`. The coverage job gets
  `timeout-minutes: 30`. The local-run concern is covered by the 4.6× margin, measured
  concurrently.

**Renumbering.** Round 2's R20 (system libraries) is withdrawn. Its R21 (the nextest bound) is now
R20. R21 is the `math-new-cli` update. V7 is withdrawn.

### Round 4 (scoped Risk lens on the round-3 changes)

Reviewed at commit: `94c6f94`

- Finding: the bound was sized against `taskset -c 0-3` on `claude` (6.48 s), but CI's measured
  slowest test is 9.18 s (e, from the `test-metrics-e-rs` artifacts). So 10 s × 3 left 3.27× on CI,
  not the claimed 4.6×, and sat 0.8 s under the widen trigger.
- Checked and clean:
  - there are no dangling references to the withdrawn R20 or V7;
  - the `ci` profile inherits the default profile's bound (tested on nextest 0.9.149);
  - `cargo mutants --list --no-config` exists at 27.1.0 and lists 65 mutants against 62
    configured in factorial-rs;
  - `timeout-minutes: 30` contradicts nothing;
  - N7 is complete.
- Disposition: Addressed. The bound is now 15 s × 3 = 45 s, 4.9× CI's maximum. The table carries
  the real CI row, and P2 re-measures CI after the rewrites.

## Spec alignment (2026-10-26)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R4 | both | NOT-BUILT | No src/lib.rs in the diff declares SMOKE_SIZE or LARGE_RUN_THRESHOLD, and no test pins them. | - R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R5 | both | NOT-BUILT | No binary rewrite or recorded LARGE_RUN_THRESHOLD measurement (SIZE, wall-clock, max RSS, CPU time) appears in the diff. | - R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | NOT-BUILT | No binary gains SIZE [--show] [--yes] / --smoke handling or a --yes refusal; factorial's Cli has only an optional positional n. | - R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | NOT-BUILT | No no-argument exit-2 / terminal-EOF 'Error: no input; pass SIZE as an argument' path appears in any binary. | - R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | NOT-BUILT | No --show gating of result lines appears in any binary. | - R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R10 | both | NOT-BUILT | scripts/cli_contract.py is not in the diff; no --rust mode exists. | - R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R11 | A | NOT-BUILT | tests/test_cli_contract_harness.py is not in the diff; no Rust-mode fixtures or ContractConfigError tests. | - R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R12 | both | NOT-BUILT | scripts/crate_templates/Makefile, rust-check.sh build mode and a tests/cli.rs requirement test are absent from the diff. | - R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | The pre-push RUN_CLI_CONTRACT arm only has comment edits; it does not run tests/test_cli_contract_harness.py and pre_push.bats adds no test for it. | - R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R14 | both | NOT-BUILT | No read_line prompt paths or io::Cursor tests are removed from any binary. | - R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | NOT-BUILT | No ADR-0033 is in the diff, and the CLAUDE.md/README edits describe make test-rust and the pre-push runner, not the new SIZE/--show/--yes/--smoke usage. | - R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | NOT-BUILT | No crate gets pub fn run(cli, stdin_is_tty, input, out, err, dir) -> i32; factorial's run keeps its private generic io::Result<i32> signature. | - R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R17 | both | NOT-BUILT | No .cargo/mutants.toml re-anchoring, no mutants-recipe stale-pattern check, and no makefile.bats coverage of it appear. | - R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R21 | both | NOT-BUILT | The ai-config math-new-cli SKILL.md is not in the diff. | - R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | The diff only shows the TestCargoTomlShape docstring as an unchanged context line; it adds no Cargo.toml key comparison or [[bin]] check. | - R1 reviewed: already on master: built by P1 (math#180) |
| R2 | both | NOT-BUILT | No Cargo.toml file (sq profile, factorial clap entry or any other) is in the diff. | - R2 reviewed: already on master: built by P1 (math#180) |
| R3 | both | NOT-BUILT | No crate-level CLAUDE.md, moved pi/prime content or test requiring those files is in the diff; only root CLAUDE.md changes. | - R3 reviewed: already on master: built by P1 (math#180) |
| R4 | both | NOT-BUILT | No crate src/lib.rs is in the diff, so no SMOKE_SIZE or LARGE_RUN_THRESHOLD declaration or pinning test; the constants appear only in harness test fixtures. | - R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R5 | both | NOT-BUILT | No measured threshold with SIZE, wall-clock, RSS and CPU time is recorded; the spec only gains a note that measurement happens in each crate's own PR. | - R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | NOT-BUILT | No crate binary source is in the diff, so no SIZE/--show/--yes/--smoke parsing or refusal is added. | - R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | NOT-BUILT | No crate binary source is in the diff, so neither the no-argument exit 2 nor the terminal prompt EOF message is added. | - R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | NOT-BUILT | No crate binary source is in the diff, so no --show output handling is added. | - R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | No factorial source or Cargo.toml change is in the diff. | - R9 reviewed: already on master: built by P1 (math#180) |
| R12 | both | DIFFERS | rust-check.sh gains the contract mode and a test requires tests/cli.rs in every crate, but scripts/crate_templates/Makefile and the rendered crate Makefiles are not in the diff, so the test target does not run rust-check.sh contract. | - R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23) |
| R14 | both | NOT-BUILT | No crate source is in the diff, so no read_line prompt path or io::Cursor test is removed. | - R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | NOT-BUILT | No ADR-0058 file, crate CLAUDE.md or README.md CLI table change is in the diff, and the root CLAUDE.md edits only touch the nextest wording and the rust-check test command, not the new CLI usage. | - R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | NOT-BUILT | No crate source is in the diff, so no pub fn run(cli, stdin_is_tty, input, out, err, dir) or in-process tests of it. | - R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R17 | both | NOT-BUILT | No crate rewrite, .cargo/mutants.toml re-anchoring or tests/test_mutants_exclusions.py change is in the diff. | - R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | scripts/pre-push is not in the diff and the one added bats test does not cover concurrency, status files or the 7-or-more case; an existing seven-suite test appears only as a context line. | - R18 reviewed: already on master: built by P1 (math#180) |
| R19 | both | NOT-BUILT | No root Makefile test-rust target or makefile.bats change is in the diff. | - R19 reviewed: already on master: built by P1 (math#180) |
| R20 | both | NOT-BUILT | No nextest.toml template, rendered nextest config, coverage job timeout or test of those bounds is in the diff. | - R20 reviewed: already on master: built by P1 (math#180) |
| R21 | both | NOT-BUILT | The ai-config math-new-cli SKILL.md is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | No clique or pfactor source is in the diff; CONTRACT_ARGS and CONTRACT_EXPECT appear only in the harness and its test fixtures. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, amicable)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for a change to tests/test_crate_uniformity.py comparing Cargo.toml sections; that file is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | No Cargo.toml is in the diff, including sq's [profile.release] and factorial's clap entry. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Only the existing amicable-rs/CLAUDE.md is edited; no test requiring the file in every crate and no move of the pi or prime content is in the diff. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | Scope: only amicable declares SMOKE_SIZE = 5 and LARGE_RUN_THRESHOLD = None (amicable/amicable-rs/src/lib.rs:13-14) with a test pinning both; no other SIZE crate does in the diff, and the Design table is not in my inputs, so the value 5 could not be checked against it. | - R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R5 | both | DIFFERS | Scope: the spec amendment records None for amicable only, with SIZE, wall-clock, max RSS and CPU time for SIZE 5 to 8 and the required probe method; no other binary's measurement is recorded in the diff. | - R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method |
| R6 | both | DIFFERS | Scope: only amicable is changed; there, SIZE [--show] [--yes] and --smoke are accepted, stdin is read only in the no-SIZE terminal branch, and refuse_large_run precedes the file write, names --yes and leads to exit 1. | - R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | DIFFERS | Scope: only amicable is changed; there, no arguments without a terminal prints clap's usage and returns 2, and EOF at the prompt prints a newline, then the required message with 'amicable 5', and returns 1. | - R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | DIFFERS | Scope: only amicable is changed; there, pairs reach stdout only with --show and before the summary, but --smoke --show prints no result lines because --smoke forces show off. | - R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030) |
| R9 | both | NOT-BUILT | No factorial source is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | scripts/cli_contract.py is not in the diff; no --rust mode was found. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | tests/test_cli_contract_harness.py is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | No Makefile template, rendered Makefile, rust-check.sh contract mode or test requiring tests/cli.rs in every crate is in the diff; only amicable's existing tests/cli.rs is edited. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Neither scripts/pre-push nor tests/scripts/pre_push.bats is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | NOT-BUILT | No read_line prompt path or io::Cursor-driven prompt test is removed from any binary in the diff; amicable had none and only gains R7's single prompt. | - R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | Scope: amicable-rs/CLAUDE.md and the amicable bullet in the root README.md describe the new usage, but ADR-0058, root CLAUDE.md, the README CLI table and every other crate's CLAUDE.md are not changed in the diff. | - R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | Scope: only amicable gets run(cli, stdin_is_tty, input, out, err, dir) -> i32 with a coverage-excluded main passing unlocked stdout and stderr; its tests write only to temp dirs, but the large-run refusal is tested only through the refuse_large_run helper, not through run. | - R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run` |
| R17 | both | NOT-BUILT | No .cargo/mutants.toml re-anchoring, tests/test_mutants_exclusions.py change or pre-push change is in the diff, although amicable's src/main.rs and src/lib.rs are changed. | - R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | No scripts/pre-push or tests/scripts/pre_push.bats change is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | No root Makefile test-rust target or tests/scripts/makefile.bats change is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | No nextest.toml template, rendered nextest config, coverage timeout-minutes or test of those bounds is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | No math-new-cli SKILL.md is in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | No clique or pfactor source is in the diff; CONTRACT_ARGS and CONTRACT_EXPECT are not declared. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, collatz)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for tests/test_crate_uniformity.py checks on Cargo.toml; the file is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes, including sq's release profile and factorial's clap entry; no Cargo.toml is in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for the pi-rs and prime-rs CLAUDE.md moves and a test requiring the file in all 11 crates; only an edit to the existing collatz-rs/CLAUDE.md is present. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz, src/lib.rs declares SMOKE_SIZE = 5 and LARGE_RUN_THRESHOLD = Some(10) and contract_constants_are_pinned asserts both; the Design table value for collatz is not in my inputs, so 5 is not checked against it. | - R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5 |
| R5 | both | DIFFERS | Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz, the spec amendment records SIZE, wall-clock, max RSS and CPU time and Some(10) (9 took 43.12 s and 3.9 GB, 10 timed out at 39.0 GB with 66.93 s CPU). It says the probes ran under `/usr/bin/time`, not `/usr/bin/time -v`, and gives no wall-clock figure for SIZE 10 beyond the 61 s timeout. | - R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | DIFFERS | Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz the behaviour matches: main.rs Cli takes SIZE, --show, --yes and --smoke, try_run reads input only when neither SIZE nor --smoke is given, and refuse_large_run returns exit 1 with 'pass --yes to proceed' before any file is created. | - R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | DIFFERS | Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz the behaviour matches: no SIZE without a terminal prints clap's usage and exits 2, and EOF at the prompt prints an empty line, then the exact 'Error: no input; pass SIZE as an argument (e.g. collatz 5).' and exits 1. | - R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | DIFFERS | Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz the behaviour matches: write_records sends records to io::sink() without --show and to out with it, before the 'Saved' summary. | - R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | Looked for a factorial source change using clap; no factorial file is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for Rust-mode tests in tests/test_cli_contract_harness.py; the file is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for the contract step in scripts/crate_templates/Makefile, rust-check.sh and a test requiring tests/cli.rs in every crate; none is in the diff (only collatz-rs/tests/cli.rs is changed). | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for pre-push behaviour and tests/scripts/pre_push.bats coverage of a cli_contract.py push; neither is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | DIFFERS | Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz the behaviour matches: the re-prompt loop prompt_n and its Cursor-driven tests are removed, and the single prompt_size path has new tests. | - R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | Only collatz's documentation is updated (collatz-rs/CLAUDE.md, collatz/README.md, the collatz bullet in root README.md); the diff has no ADR-0058, no root CLAUDE.md change and no other crate's CLAUDE.md, and the root README.md edit is to a prose bullet, not a CLI table. | - R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | Only collatz-rs is changed in this diff, so the all-crates scope is not met. For collatz, pub fn run has the required parameters and i32 return, and the coverage-excluded main passes unlocked io::stdout() and io::stderr(); its unit tests cover the R6-R8 paths, but a_failed_flush_is_reported passes /dev/full to write_records, which is outside a temp dir. | - R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file |
| R17 | both | NOT-BUILT | Looked for re-anchored exclude_re entries in collatz-rs/.cargo/mutants.toml and for tests/test_mutants_exclusions.py; neither is in the diff, although collatz's src files shift lines. | - R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | Looked for the concurrent scripts/pre-push and its bats tests; neither is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for a root make test-rust target and its makefile.bats tests; neither is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for the nextest slow-timeout, the coverage timeout-minutes and a test for both; none is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli SKILL.md change; it is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no clique or pfactor source is in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, fib)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for tests/test_crate_uniformity.py checks on Cargo.toml; that file is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes, including sq's release profile and factorial's clap entry; no Cargo.toml is in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for the all-crates CLAUDE.md test and the pi and prime CLAUDE.md moves; only edits to fib/fib-rs/CLAUDE.md are present. | - R3 reviewed: already on master: built by math#180 |
| R4 | B | DIFFERS | Scope: the requirement covers every crate, and the diff shows only fib. fib conforms in form: SMOKE_SIZE: u64 = 3, LARGE_RUN_THRESHOLD: Option<u64> = Some(5) (the R5 value), both pinned by contract_constants_are_pinned; the Design table is not in my inputs, so the value 3 is not checked against it. | - R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3 |
| R5 | both | DIFFERS | The fib line at spec line 487 says the deciding SIZE 5 probe ran on master's binary, not the rewritten one. It also records a stop at 64 s and does not state `timeout 61`, `/usr/bin/time -v` or the absence of `ulimit -v`. SIZE, wall-clock, RSS and CPU time are recorded, and the value is Some(5). | - R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | B | DIFFERS | Scope: the requirement covers every crate, and the diff shows only fib. fib conforms: SIZE/--show/--yes/--smoke accepted, input is read only in prompt_size when neither SIZE nor --smoke is given, and refuse_large_run returns 1 naming --yes before write_numbers creates the file. | - R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | B | DIFFERS | Scope: the requirement covers every crate, and the diff shows only fib. fib conforms: usage and exit 2 without a terminal; at a terminal one prompt, and EOF prints a newline then 'Error: no input; pass SIZE as an argument (e.g. fib 3).' and exits 1. | - R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | B | DIFFERS | Scope: the requirement covers every crate, and the diff shows only fib. fib conforms: numbers are copied to stdout only when show is set, before the Found/Saved/Total summary. | - R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | Looked for factorial-rs source using clap; no factorial file is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for scripts/cli_contract.py and its --rust mode; the file is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for tests/test_cli_contract_harness.py; it is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for the crate Makefile template, rust-check.sh contract mode and the tests/cli.rs requirement test; none is in the diff (fib's own tests/cli.rs is updated). | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats changes; neither is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | B | DIFFERS | Scope: the requirement covers every crate, and the diff shows only fib. In fib the re-prompt loop, the Continue? and Display all prompts and their Cursor tests are removed, leaving the single prompt_size prompt, with tests of the new paths. | - R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | NOT-BUILT | Looked for ADR-0058 and root CLAUDE.md changes; neither is in the diff. The fib part is present: fib/fib-rs/CLAUDE.md, and the root README.md fib section (a bullet, not a table row). | - R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | B | DIFFERS | Scope: the requirement covers every crate, and the diff shows only fib. fib has the required run signature, a tarpaulin-excluded main passing unlocked stdout and stderr, and in-process tests of the refusal, --show, --smoke, prompt, EOF and no-terminal paths; one test, a_failed_flush_is_reported (line 599), writes to /dev/full rather than a temp dir. | - R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file |
| R17 | both | NOT-BUILT | Looked for fib's .cargo/mutants.toml and tests/test_mutants_exclusions.py; neither is in the diff, so no re-anchoring is shown and whether fib has entries to re-anchor cannot be seen. | - R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for a root Makefile test-rust target and makefile.bats coverage; neither is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for nextest.toml, the ci.yml coverage timeout and their test; none is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli SKILL.md; it is not in the diff (the requirement places it in ai-config). | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no source of either crate is in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, perfect-numbers)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for tests/test_crate_uniformity.py checks on Cargo.toml; the file is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes, including sq's release profile and factorial's clap entry; no Cargo.toml is in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for new pi-rs and prime-rs CLAUDE.md files and a test requiring one per crate; only the existing perfect-numbers-rs/CLAUDE.md is edited. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | Scope: the diff does this for perfect-numbers only, not every crate named. perfect-numbers-rs/src/lib.rs declares SMOKE_SIZE: u64 = 6 and LARGE_RUN_THRESHOLD: Option<u64> = None, pinned by contract_constants_are_pinned; that part conforms. | - R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6 |
| R5 | both | DIFFERS | Scope: the diff does this for perfect-numbers only, not every crate named. The spec amendment records None with SIZE, wall-clock, max RSS and CPU time for 6, 20, 40 and 54, but unlike the collatz line it does not state that the probes ran under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`. | - R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | DIFFERS | Scope: the diff does this for perfect-numbers only, not every crate named. perfect-numbers-rs/src/main.rs has SIZE, --show, --yes and --smoke, reads stdin only when both SIZE and --smoke are absent, and refuses at or above a threshold with exit 1 and a message naming --yes before any file is created; that part conforms. | - R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | DIFFERS | Scope: the diff does this for perfect-numbers only, not every crate named. try_run returns 2 with clap's rendered usage without a terminal, and prompt_size prints an empty line, the exact EOF message and exits 1 at a terminal; that part conforms. | - R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | DIFFERS | Without --show, scan still writes each found perfect number to stdout inside its per-exponent line (e.g. `p=2: M_2=3 [Mersenne prime] -> 6 (1 digit, verified)`); --show gates only the bare-number lines, which do print before the summary. Also only perfect-numbers is in the diff. | - R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | Looked for a clap parser in factorial-rs; no factorial source is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for Rust-mode cases in tests/test_cli_contract_harness.py; the file is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for the template Makefile's contract step, a rust-check.sh contract mode and a test requiring tests/cli.rs per crate; none is in the diff. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for changes to scripts/pre-push or tests/scripts/pre_push.bats; neither is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | DIFFERS | Scope: the diff does this for perfect-numbers only, not every crate named. read_line_from, the looping prompt_n_with and their io::Cursor tests are removed, leaving one single-read prompt_size covered by new terminal tests; that part conforms. | - R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | Partial: perfect-numbers-rs/CLAUDE.md, perfect-numbers/README.md and a root README.md bullet describe the new usage, but ADR-0058, root CLAUDE.md and the other crates' CLAUDE.md are not in the diff, and the README.md change is in a project section bullet, not a CLI table. | - R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | Scope: the diff does this for perfect-numbers only, not every crate named. run has the required parameters and i32 return, main is coverage-excluded and passes io::stdout() and io::stderr() unlocked, and in-process tests cover the R6-R8 paths in temp dirs; that part conforms. | - R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file |
| R17 | both | DIFFERS | Partial: the perfect-numbers mutants.toml entry is re-anchored from main.rs:124 to main.rs:72 in this diff, but tests/test_mutants_exclusions.py and its make test-python and pre-push wiring are not in the diff. | - R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | Looked for concurrent sub-project runs in scripts/pre-push and cases in pre_push.bats; neither is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for a root Makefile test-rust target and makefile.bats coverage; neither is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for slow-timeout in crate_templates/nextest.toml, timeout-minutes in ci.yml and a test of both; none is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli SKILL.md; it is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no source of either crate is in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, sq)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for Cargo.toml checks in tests/test_crate_uniformity.py; that file is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes, including sq's [profile.release] and factorial's clap entry; no Cargo.toml is in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for the pi and prime CLAUDE.md moves and a test requiring CLAUDE.md in all 11 crates; the diff only edits the existing sq/sq-rs/CLAUDE.md. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | Scope: only sq declares and pins SMOKE_SIZE = 1 and LARGE_RUN_THRESHOLD = None (sq/sq-rs/src/lib.rs:31,33, test contract_constants_are_pinned); no other SIZE crate is in the diff. | - R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1 |
| R5 | both | DIFFERS | Scope and method: only sq is recorded (spec line 490), and that record names /usr/bin/time with no ulimit -v but does not say the probe ran under `timeout 61`; no other crate's measurement is added. | - R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | DIFFERS | Scope: only sq gains SIZE [--show] [--yes] and --smoke without stdin reads and with the --yes refusal (sq/sq-rs/src/main.rs try_run, refuse_large_run); no other binary changes. | - R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | DIFFERS | Scope: sq exits 2 with usage off a terminal and prints the specified EOF message with exit 1 (tests no_size_without_a_terminal_exits_2_with_usage, terminal_end_of_input_exits_1); no other binary changes. | - R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | DIFFERS | Scope: sq prints result lines only with --show and before the summary (sq/sq-rs/src/main.rs:53, test show_adds_exactly_the_saved_file_before_the_summary); no other binary changes. | - R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | Looked for clap parsing in factorial; no factorial file is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for Rust-mode tests in tests/test_cli_contract_harness.py; the file is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for the Makefile template's contract step, the rust-check.sh contract mode and a test requiring tests/cli.rs; none is in the diff, only sq's own tests/cli.rs. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for pre-push behaviour on scripts/cli_contract.py changes and its tests in pre_push.bats; neither is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | DIFFERS | Scope: sq's retrying N prompt and its display-all prompt are removed with their Cursor tests and new paths are tested; no other binary's prompt paths are touched. | - R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | Scope: root README.md and sq/sq-rs/CLAUDE.md describe the new sq usage, but ADR-0058, root CLAUDE.md and the other crates' CLAUDE.md are not in the diff. | - R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | Scope: sq has the specified run signature (sq/sq-rs/src/main.rs:132), a coverage-excluded main with unlocked stdout and stderr (line 151) and in-process tests in temp dirs; no other crate is changed. | - R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file |
| R17 | both | NOT-BUILT | Looked for re-anchored .cargo/mutants.toml entries and tests/test_mutants_exclusions.py; neither is in the diff. | - R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | Looked for concurrent make test runs in scripts/pre-push and their bats tests; neither is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for a root make test-rust target and its makefile.bats test; neither is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for the nextest slow-timeout, the coverage timeout-minutes and their test; none is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli skill update; no SKILL.md is in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no file of either crate is in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, factorial)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for Cargo.toml checks in tests/test_crate_uniformity.py; the file is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes (sq release profile, factorial clap entry); no Cargo.toml is in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for a test requiring <crate>-rs/CLAUDE.md in all 11 crates and for the pi and prime moves; only the existing factorial-rs/CLAUDE.md is edited. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | factorial-rs/src/lib.rs declares SMOKE_SIZE = 1000 and LARGE_RUN_THRESHOLD = Some(37_000_000), pinned by contract_constants_are_pinned; the requirement covers every SIZE crate. The diff touches only factorial-rs, so the all-crates scope is not shown. | - R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000 |
| R5 | both | DIFFERS | R5 asks for the smallest SIZE whose run exceeds 60 s or 8 GiB; the amendment records 37000000 and itself says the first such SIZE lies between 34000000 and 37000000, so the value is an upper estimate within 10%, a tolerance R5's text does not contain. SIZE, wall-clock, max RSS and CPU time are recorded. | - R5 -> After each binary's rewrite, its LARGE_RUN_THRESHOLD is measured on `claude` as the smallest SIZE whose release run exceeds 60 s wall-clock or 8 GiB maximum resident memory, each probe under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, a timed-out probe counting only when its CPU time shows it was computing, or `None` when the crate's range check rejects every such SIZE; for e, factorial and pi, whose SIZE is a count and not an exponent, it is a SIZE measured over the limit, with a SIZE at most 10% smaller measured under it; each value is recorded as an amendment to this spec with SIZE, wall-clock, max RSS and CPU time. — one more unit of a count changes no measurable time, so the smallest SIZE cannot be measured; the plan already set the 10% |
| R6 | both | DIFFERS | factorial accepts SIZE, --show, --yes and --smoke, reads no stdin with them, and refuses from the threshold with exit 1 before writing; but the requirement covers every SIZE binary, and docs/superpowers/README.md in the diff still says pi-rs has no --yes/--show/--smoke and e-rs has no --yes or --show. | - R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | DIFFERS | factorial exits 2 with clap's usage on non-terminal stdin and prints the empty line, the required error and exits 1 on EOF at a terminal; the requirement covers every binary. The diff touches only factorial-rs, so the all-crates scope is not shown. | - R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | A | DIFFERS | factorial's write_digits prints digits only with --show and before the summary line; the requirement covers every binary, and docs/superpowers/README.md in the diff still says pi-rs and e-rs have no --show. | - R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R10 | both | NOT-BUILT | Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for Rust-mode tests in tests/test_cli_contract_harness.py; the file is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for a contract step in scripts/crate_templates/Makefile, a contract mode in rust-check.sh and a test requiring tests/cli.rs; none is in the diff. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats changes; neither is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | DIFFERS | factorial's read_line_from and prompt_n_with retry loop and their Cursor tests are removed and replaced by tests of the single prompt; the requirement covers every binary. The diff touches only factorial-rs, so the all-crates scope is not shown. | - R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | factorial-rs/CLAUDE.md and the factorial entry of the root README.md describe the new usage; ADR-0058, root CLAUDE.md, the other crates' CLAUDE.md files and a README CLI table change are not in the diff. | - R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | factorial has the required pub fn run signature, a tarpaulin-excluded main() passing unlocked stdout and stderr, and in-process tests using temp dirs; the requirement covers every crate. The diff touches only factorial-rs, so the all-crates scope is not shown. | - R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory |
| R17 | both | NOT-BUILT | Looked for factorial-rs/.cargo/mutants.toml exclude_re re-anchoring and for tests/test_mutants_exclusions.py with its make and pre-push wiring; none is in the diff, though main.rs is rewritten. | - R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | Looked for the concurrent xargs run in scripts/pre-push and its bats tests; neither file is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for a root make test-rust target and its makefile.bats coverage; neither is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for nextest.toml slow-timeout, the ci.yml coverage timeout-minutes and a guarding test; none is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli SKILL.md change; it is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; neither crate is in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, e)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for Cargo.toml checks in tests/test_crate_uniformity.py; the file is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes, including sq's release profile and factorial's clap entry; no Cargo.toml is in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for a test requiring all 11 <crate>-rs/CLAUDE.md files and for the pi and prime moves; neither is in the diff, which only edits the existing e/e-rs/CLAUDE.md. | - R3 reviewed: already on master: built by math#180 |
| R4 | A | DIFFERS | Scope: only e is covered. e/e-rs/src/lib.rs declares SMOKE_SIZE 10_000 and LARGE_RUN_THRESHOLD Some(200_000_000), equal to the R5 record, and contract_constants_are_pinned pins both; no other crate's lib.rs is in the diff. The Design table that holds e's SMOKE_SIZE is not in the given files, so 10_000 could not be checked against it. | - R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000 |
| R5 | A | DIFFERS | Scope: only e's measurement is added (spec amendment: 200000000 at 60.81 s over the limit, 182000000, 9% smaller, at 56.60 s under it, each with RSS and CPU time, timeout 61 and no ulimit -v). sq and factorial records are context lines; no pi record is visible. | - R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | A | DIFFERS | Scope: only e is covered. e takes SIZE, --show, --yes and --smoke, reads input only in prompt_size, and refuse_large_run exits 1 naming --yes before anything is computed or written; no other binary is in the diff. | - R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | A | DIFFERS | Scope: only e is covered. In e/e-rs/src/main.rs try_run returns 2 with clap's usage when stdin is not a terminal, and prompt_size prints the empty line and the exact EOF message and leads to exit 1; no other binary is in the diff. | - R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | DIFFERS | Scope: only e is covered. Its --show digit line prints before the summary, but without --show stdout still gets the preview 'e = 2.718...', which for SIZE of 100 or less holds every result digit (size_writes_the_file_and_reports_in_order expects 'e = 2.7182818284...' for SIZE 10). Whether that preview counts as a result line is not defined in the requirement. | - R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | Looked for a clap rewrite of factorial's argument parsing; no factorial file is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for Rust-mode cases in tests/test_cli_contract_harness.py; the file is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for the test recipe in scripts/crate_templates/Makefile, a contract mode in rust-check.sh and a test requiring tests/cli.rs in every crate; none is in the diff, which only rewrites e's own tests/cli.rs. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for scripts/pre-push or tests/scripts/pre_push.bats changes about scripts/cli_contract.py; neither file is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | A | DIFFERS | Scope: only e is covered. Its digit re-prompt, large-run confirmation and display prompts are removed with their tests, leaving one read_line in prompt_size; no other binary is in the diff. | - R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | Partial: e/e-rs/CLAUDE.md, e/README.md and the root README.md describe e's new usage, but the root README change is in e's section bullet, not a CLI table, and ADR-0058, root CLAUDE.md and every other crate's CLAUDE.md are not in the diff. | - R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | A | DIFFERS | Scope: only e is covered. e/e-rs/src/main.rs has pub fn run with the required parameters returning i32, a coverage-excluded main passing unlocked stdout and stderr, and in-process tests of the R6-R8 paths in temp dirs; no other crate is in the diff. | - R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written |
| R17 | A | DIFFERS | Partial: e's .cargo/mutants.toml entries are re-anchored with the rewrite, but tests/test_mutants_exclusions.py and its make test-python and pre-push wiring are not in the diff. | - R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | Looked for a concurrent xargs run in scripts/pre-push and its bats tests; neither file is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for a root Makefile test-rust target and tests/scripts/makefile.bats coverage; neither is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for slow-timeout in scripts/crate_templates/nextest.toml, timeout-minutes in ci.yml and a guarding test; none is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for a math-new-cli skill change; no such file is in the diff (the requirement places it in ai-config). | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; no file of either crate is in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, prime)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for tests/test_crate_uniformity.py; it is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes in any crate; none in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for new <crate>-rs/CLAUDE.md files, the test requiring them, and content moved from pi/CLAUDE.md or prime/CLAUDE.md; the diff only edits the existing prime/prime-rs/CLAUDE.md. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | Scope: only prime is in the diff; no other crate appears. For prime both constants are declared with a pinning test (SMOKE_SIZE 6, LARGE_RUN_THRESHOLD Some(11), the value R5 records). The Design table is not in the inputs, so 6 was not checked against it. | - R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6 |
| R5 | both | DIFFERS | Scope: only prime is in the diff; no other crate appears. For prime an amendment records SIZE, wall-clock, max RSS and CPU time and derives Some(11): 10 took 19.86 s, 11 timed out at 61 s with 145.90 s CPU. The doc comment on the constant says '10 takes 14 s', which does not match the recorded 19.86 s. | - R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | DIFFERS | Scope: only prime is in the diff; no other crate appears. For prime SIZE/--show/--yes/--smoke are accepted, stdin is read only when neither SIZE nor --smoke is given, and a SIZE at or above 11 without --yes exits 1 naming --yes before File::create. | - R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | DIFFERS | Scope: only prime is in the diff; no other crate appears. For prime no arguments off a terminal gives clap usage and exit 2; EOF at the prompt prints an empty line, then the exact message with 'prime 6', and exits 1. | - R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | DIFFERS | Scope: only prime is in the diff; no other crate appears. For prime the primes are copied to stdout only under --show, before the Found line. | - R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | Looked for factorial changes; none in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for scripts/cli_contract.py; not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for tests/test_cli_contract_harness.py; not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for scripts/crate_templates/Makefile, rust-check.sh and a test requiring tests/cli.rs; not in the diff. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats; not in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | DIFFERS | Scope: only prime is in the diff; no other crate appears. For prime read_line_from, prompt_n_with, confirm_large_n_with and the display-all prompt are removed with their tests, and tests of the single prompt and the refusal replace them. | - R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | Scope: only prime is in the diff; no other crate appears. prime/prime-rs/CLAUDE.md and prime's section of the root README describe the new usage; ADR-0058, the root CLAUDE.md and a README CLI table row are not in the diff. | - R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | Scope: only prime is in the diff; no other crate appears. For prime run has the required parameters and returns i32, a coverage-excluded main passes unlocked stdout and stderr, and unit tests cover the R6-R8 paths in temp dirs. | - R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there |
| R17 | both | NOT-BUILT | Looked for a re-anchored prime/prime-rs/.cargo/mutants.toml and for tests/test_mutants_exclusions.py; neither is in the diff, although src/lib.rs lines between the phase 1 and progress-thread hunks move by -1 and prime's CLAUDE.md says the three exclusions are anchored by line:col. | - R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats; not in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for the root Makefile and tests/scripts/makefile.bats; not in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for nextest.toml, ci.yml and a test of the bounds; not in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli skill; not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for clique and pfactor changes; none in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, pi)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for tests/test_crate_uniformity.py comparing Cargo.toml tables; the diff does not touch that file. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes (sq profile, factorial clap); the diff touches no Cargo.toml. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | pi/pi-rs/CLAUDE.md is only edited; no move out of pi/CLAUDE.md or prime/CLAUDE.md and no test requiring the file for all 11 crates is in the diff. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | Scope: only pi is covered. pi declares both constants (pi/pi-rs/src/lib.rs:210, :212) and contract_constants_are_pinned pins both; no other crate's lib.rs is in the diff, and the Design table is not in the given requirements, so 10_000 could not be compared with it. | - R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000 |
| R5 | both | NOT-BUILT | pi's 120_000_000 is commented 'Provisional: 50000000 digits take 22 s' (pi/pi-rs/src/lib.rs:211) and called provisional in pi/pi-rs/CLAUDE.md; no over-limit measurement, no under-limit measurement within 10%, and no spec amendment with SIZE, wall-clock, max RSS and CPU time is in the diff. | - R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | DIFFERS | Scope: only pi is covered. pi satisfies it: Cli takes SIZE, --show, --yes, --smoke; try_run (pi/pi-rs/src/main.rs:265) reads input only when neither SIZE nor --smoke is given, and refuse_large_run (main.rs:70) returns exit 1 naming --yes before calculate; no other binary is in the diff. | - R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | DIFFERS | Scope: only pi is covered. pi satisfies it: try_run renders clap's usage and returns 2 without a terminal, and prompt_size (pi/pi-rs/src/main.rs:206) prints an empty line and the exact message, exit 1, at EOF (test prompt_at_end_of_input_exits_1); no other binary is in the diff. | - R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | DIFFERS | Without --show pi still prints a 'π = 3.14...' preview line to stdout for SIZE up to 1,000,000, and for SIZE up to 100 that preview holds every computed digit (test size_writes_the_file_and_reports_in_order asserts 'π = 3.1415926535…' for SIZE 10 without --show); the --show line does precede the summary. Other binaries are not in the diff. | - R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | Looked for clap parsing in factorial-rs; no factorial file is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for a --rust mode in scripts/cli_contract.py; the file is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for tests/test_cli_contract_harness.py; it is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for the Makefile template, rendered Makefiles, a contract mode in rust-check.sh and a test requiring tests/cli.rs; none is in the diff (only pi's own tests/cli.rs changes). | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats changes; none is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | DIFFERS | Scope: only pi is covered. pi drops prompt_digits_with, confirm_large_digits_with, read_line_from and the display prompt with their tests, leaving one read_line in prompt_size (pi/pi-rs/src/main.rs:206) covered by new tests; no other binary is in the diff. | - R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | Only the pi documentation is present: pi/pi-rs/CLAUDE.md Usage and one bullet in the root README's pi section (README.md:158), not a CLI table row; no ADR-0058, root CLAUDE.md or other crate CLAUDE.md change is in the diff. | - R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | Scope: only pi is covered. pi satisfies it: pub fn run has the required parameters and returns i32 (pi/pi-rs/src/main.rs:303), main is under cfg(not(tarpaulin_include)) and passes unlocked stdout and stderr, and in-process tests use temp dirs and cover the prompt and its EOF; no other crate is in the diff. | - R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there |
| R17 | both | DIFFERS | Only the pi half is present: pi/pi-rs/.cargo/mutants.toml main.rs entries are re-anchored by the +17 line shift; no other crate's file, tests/test_mutants_exclusions.py or its pre-push wiring is in the diff. | - R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | Looked for the concurrent xargs run in scripts/pre-push and its bats cases; neither file is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for a root Makefile test-rust target and makefile.bats coverage; neither is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for nextest.toml slow-timeout, ci.yml timeout-minutes and a guarding test; none is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli SKILL.md, which lives in ai-config; it is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; neither crate is in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R5 reviewed: pi measured 2026-12-24, release build of the rewritten binary: LARGE_RUN_THRESHOLD is `Some(120_000_000)`. `claude` was busy all day, so the runs were made on `workstation` (Ryzen 9 7950X, 32 threads; the operator allows performance tests there while `claude` is busy) and scaled to `claude`. SIZE, wall-clock, max RSS, CPU time on `workstation`: 100000000, 37.95 s and 38.25 s, 1.91 GB, 97.70 s; 110000000, 40.00 s, 2.12 GB, 109.94 s; 120000000, 48.51 s, 2.13 GB, 121.98 s; 130000000, 49.38 s, 2.27 GB, 138.19 s. Scale: the old binary took 48.85 s at 100000000 on a quiet `claude` (2026-12-03, `pi/README.md`) and 37.68 s and 37.47 s on `workstation`, a factor of 1.30, and the new binary is as fast as the old (at 120000000, 48.51 s against 48.66 s). That gives about 52 s at 110000000 and 63 s at 120000000 on `claude`, so 120000000 is over the limit and 110000000, 8% smaller, is under it. `/usr/bin/time` with no `ulimit -v`; no `timeout 61`, because every run ended below it; the load was below 4 before each run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000
- R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, goldbach)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for tests/test_crate_uniformity.py; the file is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes (sq, factorial) and the R1 test; none are in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for the test and the pi and prime CLAUDE.md moves; the diff only edits goldbach/goldbach-rs/CLAUDE.md, which exists. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | NOT-BUILT | The goldbach part is present and conforms: goldbach/goldbach-rs/src/lib.rs:76 SMOKE_SIZE u64 = 3, goldbach/goldbach-rs/src/lib.rs:78 LARGE_RUN_THRESHOLD Some(6), equal to the R5 amendment, both pinned by contract_constants_are_pinned (goldbach/goldbach-rs/src/lib.rs:87). The Design table is not among the inputs, so the value 3 was not checked against it. The other crates this requirement names are not in the diff. | - R4 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec |
| R5 | both | NOT-BUILT | The goldbach part is present and conforms: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md:494 records SIZE, wall-clock, max RSS and CPU for 4, 5 and 6; 5 took 11.17 s, 6 hit timeout 61 with 52.58 s of CPU, so 6 is the smallest over the limit. No new measurement for the other crates is added by this diff. | - R5 -> After each binary's rewrite, its LARGE_RUN_THRESHOLD is measured on `claude`, or while `claude` is busy on `workstation` and related to `claude` by a run timed on both, as the smallest SIZE whose release run exceeds 60 s wall-clock or 8 GiB maximum resident memory, each probe that may pass the limit under `timeout 61` and all under `/usr/bin/time` with no `ulimit -v`, a timed-out probe counting only when its CPU time shows it was computing, or `None` when the crate's range check rejects every such SIZE; for e, factorial and pi, whose SIZE is a count and not an exponent, it is a SIZE measured over the limit, with a SIZE at most 10% smaller measured under it; each value is recorded as an amendment to this spec with SIZE, wall-clock, max RSS and CPU time. — the operator allowed performance tests on `workstation` on 2026-12-24 |
| R6 | both | NOT-BUILT | The goldbach part is present and conforms: goldbach/goldbach-rs/src/main.rs:111 try_run takes size, --show, --yes and --smoke, reads input only in prompt_size, and refuses at or above 6 without --yes with exit 1 before calculate creates the file. The other crates this requirement names are not in the diff. | - R6 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | NOT-BUILT | The goldbach part is present and conforms: goldbach/goldbach-rs/src/main.rs:111 returns 2 with clap's usage when stdin is not a terminal, and goldbach/goldbach-rs/src/main.rs:61 prints the empty line and the exact no-input message with SMOKE_SIZE, exit 1. The other crates this requirement names are not in the diff. | - R7 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | NOT-BUILT | The goldbach part is present and conforms: goldbach/goldbach-rs/src/main.rs:87 calculate copies the pairs to stdout only when show is set, before the Found line; tests at goldbach/goldbach-rs/src/main.rs:305 and goldbach/goldbach-rs/src/main.rs:315 compare the whole stdout. The other crates this requirement names are not in the diff. | - R8 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | Looked for factorial-rs argument parsing; no factorial file is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for scripts/cli_contract.py; it is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for tests/test_cli_contract_harness.py; it is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for scripts/crate_templates/Makefile, rust-check.sh and the test requiring tests/cli.rs; none are in the diff, though goldbach-rs/tests/cli.rs is. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | NOT-BUILT | The goldbach part is present and conforms: the prompt_n retry loop and its Cursor tests are removed, and prompt_size (goldbach/goldbach-rs/src/main.rs:61) asks once, with tests for an answer, a bad answer and EOF. The other crates this requirement names are not in the diff. | - R14 reviewed: the re-prompt loop of goldbach and its tests are gone, one `read_line` is left; done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | NOT-BUILT | Looked for ADR-0058, root CLAUDE.md and the root README CLI table; none are in the diff. goldbach-rs/CLAUDE.md and the goldbach bullet at README.md:131 do describe the new usage. | - R15 reviewed: the docs of goldbach are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | NOT-BUILT | The goldbach part is present and conforms: goldbach/goldbach-rs/src/main.rs:150 is pub fn run(cli, stdin_is_tty, input, out, err, dir) -> i32, main (goldbach/goldbach-rs/src/main.rs:169) is excluded from tarpaulin and passes unlocked stdout and stderr, and the unit tests cover the R6-R8 paths in temp dirs. The other crates this requirement names are not in the diff. | - R16 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there |
| R17 | both | NOT-BUILT | Looked for .cargo/mutants.toml, tests/test_mutants_exclusions.py and scripts/pre-push; none are in the diff. For goldbach, lib.rs only gains lines after line 73, so entries anchored on earlier lib.rs lines do not move. | - R17 reviewed: the nine anchors sit in lib.rs lines 14-20, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for the root Makefile test-rust target and tests/scripts/makefile.bats; neither is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for scripts/crate_templates/nextest.toml, the ci.yml template and the test of both bounds; none are in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli SKILL.md; it is an ai-config file and is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; neither crate is in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R4 reviewed: correction to the prime answer below, which says that the Design table gives prime the smoke size 6: the table gives 3. math#334 shipped 6; prime-rs now has 3, and `tests/test_rust_smoke_sizes.py` compares the `SMOKE_SIZE` of each crate on the contract with the Python twin's, or with this spec's value for the Rust-only crates
- R5 reviewed: goldbach measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 2.17 s, 2.6 MB, 2.16 s; 6, stopped at 62 s with 12.2 GB of its 34 GB written, 8.1 MB, 61.97 s, over the time limit. On `claude` itself, at load 100 of 48 threads, 5 took 11.17 s, 2.1 MB, 5.22 s, so it is under the limit there. `/usr/bin/time` wrapped `timeout` (62 s for 6), with no `ulimit -v`
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R5 reviewed: pi measured 2026-12-24, release build of the rewritten binary: LARGE_RUN_THRESHOLD is `Some(120_000_000)`. `claude` was busy all day, so the runs were made on `workstation` (Ryzen 9 7950X, 32 threads; the operator allows performance tests there while `claude` is busy) and scaled to `claude`. SIZE, wall-clock, max RSS, CPU time on `workstation`: 100000000, 37.95 s and 38.25 s, 1.91 GB, 97.70 s; 110000000, 40.00 s, 2.12 GB, 109.94 s; 120000000, 48.51 s, 2.13 GB, 121.98 s; 130000000, 49.38 s, 2.27 GB, 138.19 s. Scale: the old binary took 48.85 s at 100000000 on a quiet `claude` (2026-12-03, `pi/README.md`) and 37.68 s and 37.47 s on `workstation`, a factor of 1.30, and the new binary is as fast as the old (at 120000000, 48.51 s against 48.66 s). That gives about 52 s at 110000000 and 63 s at 120000000 on `claude`, so 120000000 is over the limit and 110000000, 8% smaller, is under it. `/usr/bin/time` with no `ulimit -v`; no `timeout 61`, because every run ended below it; the load was below 4 before each run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000
- R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R6 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of goldbach and its tests are gone, one `read_line` is left; done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of goldbach are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the nine anchors sit in lib.rs lines 14-20, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, twin-primes)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for tests/test_crate_uniformity.py checks on Cargo.toml; the file is not in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | No Cargo.toml is in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for a test requiring all CLAUDE.md files and the pi/prime moves; only an edit to twin-primes-rs/CLAUDE.md is present. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | twin-primes declares SMOKE_SIZE = 3 and LARGE_RUN_THRESHOLD = Some(11) and pins both in smoke_size_and_large_run_threshold; Some(11) equals the R5 record, but the Design table is not in requirements.md, so 3 could not be checked against it. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown. | - R4 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec |
| R5 | both | DIFFERS | The recorded twin-primes probes ran on `workstation`, not on `claude` as required, and `timeout 61` wrapped only the N=11 probe, not each probe; the 11 probe does show 60.98 s CPU time. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown. | - R5 reviewed: 11 is over the limit and 10 under it on both machines: the record above gives the times on `claude` from 2026-12-03 beside the probes on `workstation`, which R5 as amended for goldbach allows; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | DIFFERS | For twin-primes the arguments, no stdin read with SIZE or --smoke, and the exit-1 refusal naming --yes before any file is created all match. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown. | - R6 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | DIFFERS | For twin-primes the exit 2 with clap usage, and the empty line, exact EOF message and exit 1 at the prompt, all match. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown. | - R7 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | DIFFERS | For twin-primes pairs reach stdout only with --show and before the Found/Saved summary; `--smoke --show` deliberately shows none. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown. | - R8 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | No factorial file is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | scripts/cli_contract.py is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | tests/test_cli_contract_harness.py is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | No Makefile template, rust-check.sh contract mode or test requiring tests/cli.rs in every crate is in the diff; only twin-primes' own tests/cli.rs is. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Neither scripts/pre-push nor tests/scripts/pre_push.bats is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | NOT-BUILT | No removal of a read_line prompt path or of an io::Cursor test is in the diff; the removed twin-primes code took a mandatory argument and had neither. | - R14 reviewed: the re-prompt loop of twin-primes and its tests are gone, one `read_line` is left; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | The twin-primes CLAUDE.md describes the new usage, but ADR-0058, root CLAUDE.md and the other crates' files are not in the diff, and the root README change is to a prose bullet, not to a CLI table row. | - R15 reviewed: the docs of twin-primes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | twin-primes has the required run signature, a tarpaulin-excluded main passing unlocked stdout and stderr, and in-process tests of the R6-R8 paths in temp dirs. Scope: only twin-primes is in this diff; the other binaries or crates the requirement names are not shown. | - R16 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there |
| R17 | both | NOT-BUILT | No .cargo/mutants.toml, tests/test_mutants_exclusions.py or pre-push change is in the diff, so no re-anchoring is shown. | - R17 reviewed: the five anchors sit in lib.rs lines 16-100, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | scripts/pre-push and its bats file are not in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | No root Makefile test-rust target or makefile.bats change is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | No nextest.toml, ci.yml template or bound test is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | The math-new-cli skill is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | No clique or pfactor file is in the diff. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R4 reviewed: correction to the prime answer below, which says that the Design table gives prime the smoke size 6: the table gives 3. math#334 shipped 6; prime-rs now has 3, and `tests/test_rust_smoke_sizes.py` compares the `SMOKE_SIZE` of each crate on the contract with the Python twin's, or with this spec's value for the Rust-only crates
- R5 reviewed: goldbach measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 2.17 s, 2.6 MB, 2.16 s; 6, stopped at 62 s with 12.2 GB of its 34 GB written, 8.1 MB, 61.97 s, over the time limit. On `claude` itself, at load 100 of 48 threads, 5 took 11.17 s, 2.1 MB, 5.22 s, so it is under the limit there. `/usr/bin/time` wrapped `timeout` (62 s for 6), with no `ulimit -v`
- R5 reviewed: twin-primes measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.01 s, 3.1 MB, 1.01 s; 10, 10.40 s, 2.7 MB, 10.32 s; 11, stopped at 61 s with 3.3 GB of its 5.8 GB written, 8.3 MB, 60.98 s, over the time limit. The old binary took 10.56 s at 10 there and 16.33 s on `claude` (2026-12-03, `twin-primes/README.md`), so 10 is under the limit on `claude` too; 11 took 186.67 s there. `/usr/bin/time` wrapped `timeout 61` for 11, with no `ulimit -v`
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R5 reviewed: pi measured 2026-12-24, release build of the rewritten binary: LARGE_RUN_THRESHOLD is `Some(120_000_000)`. `claude` was busy all day, so the runs were made on `workstation` (Ryzen 9 7950X, 32 threads; the operator allows performance tests there while `claude` is busy) and scaled to `claude`. SIZE, wall-clock, max RSS, CPU time on `workstation`: 100000000, 37.95 s and 38.25 s, 1.91 GB, 97.70 s; 110000000, 40.00 s, 2.12 GB, 109.94 s; 120000000, 48.51 s, 2.13 GB, 121.98 s; 130000000, 49.38 s, 2.27 GB, 138.19 s. Scale: the old binary took 48.85 s at 100000000 on a quiet `claude` (2026-12-03, `pi/README.md`) and 37.68 s and 37.47 s on `workstation`, a factor of 1.30, and the new binary is as fast as the old (at 120000000, 48.51 s against 48.66 s). That gives about 52 s at 110000000 and 63 s at 120000000 on `claude`, so 120000000 is over the limit and 110000000, 8% smaller, is under it. `/usr/bin/time` with no `ulimit -v`; no `timeout 61`, because every run ended below it; the load was below 4 before each run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000
- R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R6 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of goldbach and its tests are gone, one `read_line` is left; done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of goldbach are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the nine anchors sit in lib.rs lines 14-20, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R5 reviewed: 11 is over the limit and 10 under it on both machines: the record above gives the times on `claude` from 2026-12-03 beside the probes on `workstation`, which R5 as amended for goldbach allows; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of twin-primes and its tests are gone, one `read_line` is left; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of twin-primes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the five anchors sit in lib.rs lines 16-100, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, pfactor)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for a change to tests/test_crate_uniformity.py; the diff does not contain that file. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes (sq profile.release, factorial clap entry); the diff contains no Cargo.toml. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Only an edit to the existing pfactor/pfactor-rs/CLAUDE.md is present; no test requiring the file in every crate and no pi or prime content move. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | NOT-BUILT | No SMOKE_SIZE or LARGE_RUN_THRESHOLD declaration or pinning test is in the diff; pfactor is exempt under R22. | - R4 reviewed: R22 excepts pfactor, which takes no SIZE; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R5 | both | NOT-BUILT | No measurement is added; factorial, e, goldbach and twin-primes records appear only as unchanged context lines, the other SIZE crates' records are not shown, and pfactor takes no SIZE. | - R5 reviewed: pfactor takes no SIZE (R22), so it has no threshold; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | NOT-BUILT | Looked for SIZE/--show/--yes parsing and the threshold refusal; none is in the diff, and pfactor takes no SIZE. | - R6 reviewed: pfactor takes no SIZE (R22); its `--smoke` is that of R22; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | NOT-BUILT | The terminal prompt, its EOF message and the other binaries are absent; only pfactor's exit 2 with usage on a non-terminal stdin is shown (tests/cli.rs no_arguments_with_a_piped_stdin_exits_2_with_usage_and_reads_nothing). | - R7 reviewed: with no arguments pfactor exits 2 with usage and never reads stdin (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | NOT-BUILT | Looked for --show handling of result lines; none is in the diff, and pfactor has no --show. | - R8 reviewed: pfactor prints its factorizations, as `pfactor.py` does; it takes no SIZE and has no `--show` (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | No factorial source file is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | scripts/cli_contract.py is not in the diff; it is only referred to in comments and docs. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | tests/test_cli_contract_harness.py is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | No Makefile template, rust-check.sh or test requiring tests/cli.rs is in the diff. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | A | NOT-BUILT | No scripts/pre-push or tests/scripts/pre_push.bats change is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | NOT-BUILT | No removal of read_line prompt paths or io::Cursor tests is in the diff. | - R14 reviewed: pfactor has no prompt; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | NOT-BUILT | Only pfactor's own CLAUDE.md files and README are updated; ADR-0058, root CLAUDE.md, the root README.md CLI table and the other crates' CLAUDE.md are not in the diff. | - R15 reviewed: the docs of pfactor are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | NOT-BUILT | The pfactor clause is satisfied (lib.rs:245 run(args, out, err), called by main with unlocked handles per its CLAUDE.md, in-process --smoke tests); the run(cli, stdin_is_tty, input, out, err, dir) shape and tests of the other crates are not in the diff. | - R16 reviewed: pfactor meets R16 as amended for it above; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R17 | A | NOT-BUILT | No .cargo/mutants.toml or tests/test_mutants_exclusions.py change is in the diff. | - R17 reviewed: its one exclusion is in trial.rs, which is unchanged; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | No scripts/pre-push or pre_push.bats change is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | No root Makefile test-rust target or makefile.bats change is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | No nextest.toml template, ci.yml timeout or test of either bound is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | The math-new-cli skill is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | The pfactor half is built (constants at lib.rs:323 and 326 and pinned by contract_constants_match_the_python_program, --smoke at lib.rs:252, no file written and no-argument exit 2 tested in tests/cli.rs); the clique half is not in the diff, and clique remains in NOT_YET. | - R22 reviewed: done for pfactor in this PR; clique follows, Task 24 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| N6 | both | VIOLATED | pfactor/pfactor.py is a <project>/<module>.py program file and the diff changes it; only main()'s docstring changes, with no behaviour change, but the non-goal has no exception for that. | - N6 reviewed: only a docstring sentence that this PR makes false changes, which N6 as amended above allows |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R4 reviewed: correction to the prime answer below, which says that the Design table gives prime the smoke size 6: the table gives 3. math#334 shipped 6; prime-rs now has 3, and `tests/test_rust_smoke_sizes.py` compares the `SMOKE_SIZE` of each crate on the contract with the Python twin's, or with this spec's value for the Rust-only crates
- R5 reviewed: goldbach measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 2.17 s, 2.6 MB, 2.16 s; 6, stopped at 62 s with 12.2 GB of its 34 GB written, 8.1 MB, 61.97 s, over the time limit. On `claude` itself, at load 100 of 48 threads, 5 took 11.17 s, 2.1 MB, 5.22 s, so it is under the limit there. `/usr/bin/time` wrapped `timeout` (62 s for 6), with no `ulimit -v`
- R5 reviewed: twin-primes measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.01 s, 3.1 MB, 1.01 s; 10, 10.40 s, 2.7 MB, 10.32 s; 11, stopped at 61 s with 3.3 GB of its 5.8 GB written, 8.3 MB, 60.98 s, over the time limit. The old binary took 10.56 s at 10 there and 16.33 s on `claude` (2026-12-03, `twin-primes/README.md`), so 10 is under the limit on `claude` too; 11 took 186.67 s there. `/usr/bin/time` wrapped `timeout 61` for 11, with no `ulimit -v`
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R5 reviewed: pi measured 2026-12-24, release build of the rewritten binary: LARGE_RUN_THRESHOLD is `Some(120_000_000)`. `claude` was busy all day, so the runs were made on `workstation` (Ryzen 9 7950X, 32 threads; the operator allows performance tests there while `claude` is busy) and scaled to `claude`. SIZE, wall-clock, max RSS, CPU time on `workstation`: 100000000, 37.95 s and 38.25 s, 1.91 GB, 97.70 s; 110000000, 40.00 s, 2.12 GB, 109.94 s; 120000000, 48.51 s, 2.13 GB, 121.98 s; 130000000, 49.38 s, 2.27 GB, 138.19 s. Scale: the old binary took 48.85 s at 100000000 on a quiet `claude` (2026-12-03, `pi/README.md`) and 37.68 s and 37.47 s on `workstation`, a factor of 1.30, and the new binary is as fast as the old (at 120000000, 48.51 s against 48.66 s). That gives about 52 s at 110000000 and 63 s at 120000000 on `claude`, so 120000000 is over the limit and 110000000, 8% smaller, is under it. `/usr/bin/time` with no `ulimit -v`; no `timeout 61`, because every run ended below it; the load was below 4 before each run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000
- R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R6 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of goldbach and its tests are gone, one `read_line` is left; done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of goldbach are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the nine anchors sit in lib.rs lines 14-20, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R5 reviewed: 11 is over the limit and 10 under it on both machines: the record above gives the times on `claude` from 2026-12-03 beside the probes on `workstation`, which R5 as amended for goldbach allows; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of twin-primes and its tests are gone, one `read_line` is left; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of twin-primes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the five anchors sit in lib.rs lines 16-100, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: R22 excepts pfactor, which takes no SIZE; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: pfactor takes no SIZE (R22), so it has no threshold; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: pfactor takes no SIZE (R22); its `--smoke` is that of R22; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: with no arguments pfactor exits 2 with usage and never reads stdin (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: pfactor prints its factorizations, as `pfactor.py` does; it takes no SIZE and has no `--show` (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: pfactor has no prompt; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pfactor are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: pfactor meets R16 as amended for it above; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: its one exclusion is in trial.rs, which is unchanged; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: done for pfactor in this PR; clique follows, Task 24 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- N6 reviewed: only a docstring sentence that this PR makes false changes, which N6 as amended above allows

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, descartes)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | No change to tests/test_crate_uniformity.py or any Cargo.toml in the diff. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | No Cargo.toml appears in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Only descartes-rs/CLAUDE.md is edited; no test requiring the 11 files and no pi/prime move appears. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | Scope only: descartes declares SMOKE_SIZE: u64 = 2 and LARGE_RUN_THRESHOLD: Option<u64> = None, both pinned by contract_constants_are_pinned. Every other crate the requirement names is absent from this diff. | - R4 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec |
| R5 | both | DIFFERS | Scope only: the added amendment records descartes as None with SIZE, wall-clock, RSS and CPU time; K = 8, the range maximum, took 26.02 s and 285 MB, under both limits. It was measured on claude while busy (load 24 to 30), not on workstation, which can only lengthen a run and so does not weaken None. Measurements for the other crates are not added here. | - R5 reviewed: the record above gives the time of the largest K, which is under the limit, so the threshold is `None`; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R6 | both | DIFFERS | Scope only: descartes takes [K] --show --yes --smoke, --smoke sets the size so the prompt is not reached, and refuse_large_run exits 1 naming --yes before a file is opened (never triggered, threshold None). Every other crate the requirement names is absent from this diff. | - R6 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R7 | both | DIFFERS | Scope only: descartes prompts once; EOF prints an empty line, then the exact 'Error: no input; pass SIZE as an argument (e.g. descartes 2).' and exits 1; a non-terminal bare run is a usage error, exit 2. Every other crate the requirement names is absent from this diff. | - R7 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R8 | both | NOT-BUILT | The code that prints result lines and its order against the summary is not in any hunk; the only related test compares --smoke --show with a plain run, not --show output. | - R8 reviewed: the distinct curvatures are the result lines; the drawing and the counts are the summary, as in descartes.py; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R9 | both | NOT-BUILT | No factorial file in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | No change to scripts/cli_contract.py in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | No change to tests/test_cli_contract_harness.py in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | No Makefile template, rendered Makefile, rust-check.sh or test requiring tests/cli.rs in the diff. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | No change to scripts/pre-push or tests/scripts/pre_push.bats in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | DIFFERS | Scope only: descartes' re-prompt loop and its reprompt_* tests are removed and replaced by single-prompt tests (non-integer, out of range, K_MAX). Every other crate the requirement names is absent from this diff. | - R14 reviewed: the re-prompt loop of descartes and its tests are gone, one `read_line` is left; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R15 | both | DIFFERS | Scope only: descartes-rs/CLAUDE.md describes the new usage; ADR-0058, root CLAUDE.md, the root README.md CLI table and the other crates' CLAUDE.md are not in the diff. | - R15 reviewed: the docs of descartes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | Signature differs in descartes itself: run(argv, stdin, term: &Terminal, out_dir, stdout, stderr) -> i32, not run(cli, stdin_is_tty: bool, input, out, err, dir); clap parses inside run. The diff adds a spec note giving this reason, but requirements.md still has the old shape. pub, i32 return, unlocked stdout and stderr, coverage-excluded main and temp-dir tests hold. Other crates are not in the diff. | - R16 reviewed: descartes meets R16 as amended for it above; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R17 | both | NOT-BUILT | No .cargo/mutants.toml and no tests/test_mutants_exclusions.py change in the diff, though main.rs and lib.rs lines shift; whether descartes has entries that need re-anchoring cannot be told from the diff. | - R17 reviewed: its one exclusion is in lib.rs line 857, above the new constants, so it does not move; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R18 | both | NOT-BUILT | No change to scripts/pre-push or its bats file in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | No root Makefile or makefile.bats change in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | No nextest.toml or ci.yml template, rendered copy or bound test in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | The math-new-cli skill file is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | No clique or pfactor file in the diff; tests/test_rust_smoke_sizes.py still lists both in NOT_YET. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R5 reviewed: descartes measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 7, 0.79 s, 31 MB, 10.64 s; 8 (the range maximum), 26.02 s, 285 MB, 375.64 s. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 24 to 30 of 48 threads), which can only lengthen a run, and K = 8 took 11.76 s on 2026-12-03 (`descartes/README.md`)
- R16 reviewed: descartes' `run` is `pub fn run(argv, stdin, term, out_dir, stdout, stderr) -> i32`. It takes the raw arguments, so that clap's errors go to the injected streams, and a `Terminal` in place of `stdin_is_tty`, because the drawing also needs the size of the terminal. The rest of R16 holds
- R7 reviewed: descartes asks once, as R7 says. A K outside 1 to 8 exits 2, at the prompt too, where the other crates exit 1: R14 of 2026-11-15-descartes-design.md requires 2 for the argument, as `descartes.py` exits, and the prompt answer gets the same code
- R4 reviewed: correction to the prime answer below, which says that the Design table gives prime the smoke size 6: the table gives 3. math#334 shipped 6; prime-rs now has 3, and `tests/test_rust_smoke_sizes.py` compares the `SMOKE_SIZE` of each crate on the contract with the Python twin's, or with this spec's value for the Rust-only crates
- R5 reviewed: goldbach measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 2.17 s, 2.6 MB, 2.16 s; 6, stopped at 62 s with 12.2 GB of its 34 GB written, 8.1 MB, 61.97 s, over the time limit. On `claude` itself, at load 100 of 48 threads, 5 took 11.17 s, 2.1 MB, 5.22 s, so it is under the limit there. `/usr/bin/time` wrapped `timeout` (62 s for 6), with no `ulimit -v`
- R5 reviewed: twin-primes measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.01 s, 3.1 MB, 1.01 s; 10, 10.40 s, 2.7 MB, 10.32 s; 11, stopped at 61 s with 3.3 GB of its 5.8 GB written, 8.3 MB, 60.98 s, over the time limit. The old binary took 10.56 s at 10 there and 16.33 s on `claude` (2026-12-03, `twin-primes/README.md`), so 10 is under the limit on `claude` too; 11 took 186.67 s there. `/usr/bin/time` wrapped `timeout 61` for 11, with no `ulimit -v`
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R5 reviewed: pi measured 2026-12-24, release build of the rewritten binary: LARGE_RUN_THRESHOLD is `Some(120_000_000)`. `claude` was busy all day, so the runs were made on `workstation` (Ryzen 9 7950X, 32 threads; the operator allows performance tests there while `claude` is busy) and scaled to `claude`. SIZE, wall-clock, max RSS, CPU time on `workstation`: 100000000, 37.95 s and 38.25 s, 1.91 GB, 97.70 s; 110000000, 40.00 s, 2.12 GB, 109.94 s; 120000000, 48.51 s, 2.13 GB, 121.98 s; 130000000, 49.38 s, 2.27 GB, 138.19 s. Scale: the old binary took 48.85 s at 100000000 on a quiet `claude` (2026-12-03, `pi/README.md`) and 37.68 s and 37.47 s on `workstation`, a factor of 1.30, and the new binary is as fast as the old (at 120000000, 48.51 s against 48.66 s). That gives about 52 s at 110000000 and 63 s at 120000000 on `claude`, so 120000000 is over the limit and 110000000, 8% smaller, is under it. `/usr/bin/time` with no `ulimit -v`; no `timeout 61`, because every run ended below it; the load was below 4 before each run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000
- R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R6 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of goldbach and its tests are gone, one `read_line` is left; done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of goldbach are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the nine anchors sit in lib.rs lines 14-20, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R5 reviewed: 11 is over the limit and 10 under it on both machines: the record above gives the times on `claude` from 2026-12-03 beside the probes on `workstation`, which R5 as amended for goldbach allows; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of twin-primes and its tests are gone, one `read_line` is left; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of twin-primes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the five anchors sit in lib.rs lines 16-100, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec
- R5 reviewed: the record above gives the time of the largest K, which is under the limit, so the threshold is `None`; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the distinct curvatures are the result lines; the drawing and the counts are the summary, as in descartes.py; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of descartes and its tests are gone, one `read_line` is left; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of descartes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: descartes meets R16 as amended for it above; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: its one exclusion is in lib.rs line 857, above the new constants, so it does not move; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, clique)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for a change to tests/test_crate_uniformity.py comparing the Cargo.toml sections; the diff does not touch that file. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml changes (sq release profile, factorial clap entry); the diff contains no Cargo.toml. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for pi-rs/prime-rs CLAUDE.md moves and a test requiring every crate CLAUDE.md; only clique-rs/CLAUDE.md is edited. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | NOT-BUILT | Looked for SMOKE_SIZE / LARGE_RUN_THRESHOLD declarations and pinning tests; none in the diff (clique is exempt under R22). | - R4 reviewed: R22 excepts clique, which takes no SIZE; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24) |
| R5 | both | NOT-BUILT | Looked for threshold measurements recorded as amendments; none in the diff (clique has no threshold). | - R5 reviewed: clique takes no SIZE (R22), so it has no threshold; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24) |
| R6 | both | NOT-BUILT | Looked for SIZE/--show/--yes handling and the threshold refusal; none in the diff. Clique takes no SIZE and gains only --smoke. | - R6 reviewed: clique takes no SIZE (R22); its `--smoke` is that of R22; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24) |
| R7 | both | NOT-BUILT | Looked for the terminal prompt, its EOF message and an assertion on clap's usage; none in the diff. For clique only exit code 2 with no arguments is tested (tests/cli.rs no_argument_exits_2_without_reading_stdin, stderr discarded). | - R7 -> With no arguments, every binary exits 2 with clap's usage when stdin is not a terminal; when it is a terminal, a binary that takes a SIZE prompts once, and an EOF there prints an empty line, then `Error: no input; pass SIZE as an argument (e.g. <bin> <SMOKE_SIZE>).`, and exits 1. — clique and pfactor have no prompt and exit 2 at a terminal too (R22) |
| R8 | both | NOT-BUILT | Looked for --show handling; none in the diff. Clique has no --show and prints its Size: line without it, as R22 needs. | - R8 -> In a binary that takes a SIZE, without `--show` no result line reaches stdout; with `--show` the result lines print before the summary. — clique and pfactor have no `--show`, and R22 needs their result on stdout |
| R9 | both | NOT-BUILT | Looked for factorial's clap parser; no factorial file is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for scripts/cli_contract.py --rust; that file is not in the diff, only comments and a test that refer to it. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for tests/test_cli_contract_harness.py; it is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for the template Makefile, the rust-check.sh contract mode and a test requiring tests/cli.rs; none in the diff. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats changes; none in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | NOT-BUILT | Looked for removed read_line prompts and io::Cursor tests; the diff removes none. | - R14 reviewed: clique has no prompt; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24) |
| R15 | both | NOT-BUILT | Looked for ADR-0058, root CLAUDE.md and the root README.md CLI table; none in the diff. Only clique/README.md and clique/clique-rs/CLAUDE.md describe the new usage. | - R15 reviewed: the docs of clique are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | R16 exempts only pfactor from run(cli, stdin_is_tty, input, out, err, dir), but clique's driver in src/cli.rs (run_timed) takes raw args, out, err and clocks and parses them itself, with no stdin_is_tty, input or dir. | - R16 -> Every crate's CLI logic is a `pub fn run(cli, stdin_is_tty: bool, input: impl BufRead, out: impl Write, err: impl Write, dir: &Path) -> i32` called by a coverage-excluded `main()` that passes unlocked stdout and stderr, with in-process unit tests of every R6-R8 path, including the terminal prompt and its EOF, writing only into a temp dir; pfactor's `run` takes `(args, out, err)`, because that program has no prompt and writes no file, and clique's takes the arguments, the two output streams, a pool builder, a signal hook and a clock, because it has no prompt and writes only to the path given with `--svg`. — clique's `run` was already public and injected |
| R17 | both | NOT-BUILT | Looked for a .cargo/mutants.toml re-anchor and tests/test_mutants_exclusions.py; neither is in the diff, although clique's src/cli.rs shifts lines. Whether clique has exclusions to re-anchor is not visible. | - R17 reviewed: clique-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor |
| R18 | both | NOT-BUILT | Looked for the concurrent pre-push runner and its bats cases; none in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for the root make test-rust target and its bats test; none in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for nextest.toml slow-timeout, coverage timeout-minutes and their test; none in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli skill text; no such file is in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | The clique half is complete: src/lib.rs declares and pins both constants, cli.rs parse_args runs CONTRACT_ARGS for --smoke, and tests/cli.rs covers exit 0, the expected line, no file, and no arguments exiting 2 with stdin held open. Looked for pfactor's constants and --smoke; no pfactor file is in the diff. | - R22 reviewed: done for clique in this PR and for pfactor in math#339; `tests/test_rust_smoke_sizes.py` compares the constants with a second copy, because clique has no Python twin |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R5 reviewed: descartes measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 7, 0.79 s, 31 MB, 10.64 s; 8 (the range maximum), 26.02 s, 285 MB, 375.64 s. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 24 to 30 of 48 threads), which can only lengthen a run, and K = 8 took 11.76 s on 2026-12-03 (`descartes/README.md`)
- R16 reviewed: descartes' `run` is `pub fn run(argv, stdin, term, out_dir, stdout, stderr) -> i32`. It takes the raw arguments, so that clap's errors go to the injected streams, and a `Terminal` in place of `stdin_is_tty`, because the drawing also needs the size of the terminal. The rest of R16 holds
- R7 reviewed: descartes asks once, as R7 says. A K outside 1 to 8 exits 2, at the prompt too, where the other crates exit 1: R14 of 2026-11-15-descartes-design.md requires 2 for the argument, as `descartes.py` exits, and the prompt answer gets the same code
- R4 reviewed: correction to the prime answer below, which says that the Design table gives prime the smoke size 6: the table gives 3. math#334 shipped 6; prime-rs now has 3, and `tests/test_rust_smoke_sizes.py` compares the `SMOKE_SIZE` of each crate on the contract with the Python twin's, or with this spec's value for the Rust-only crates
- R5 reviewed: goldbach measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 2.17 s, 2.6 MB, 2.16 s; 6, stopped at 62 s with 12.2 GB of its 34 GB written, 8.1 MB, 61.97 s, over the time limit. On `claude` itself, at load 100 of 48 threads, 5 took 11.17 s, 2.1 MB, 5.22 s, so it is under the limit there. `/usr/bin/time` wrapped `timeout` (62 s for 6), with no `ulimit -v`
- R5 reviewed: twin-primes measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.01 s, 3.1 MB, 1.01 s; 10, 10.40 s, 2.7 MB, 10.32 s; 11, stopped at 61 s with 3.3 GB of its 5.8 GB written, 8.3 MB, 60.98 s, over the time limit. The old binary took 10.56 s at 10 there and 16.33 s on `claude` (2026-12-03, `twin-primes/README.md`), so 10 is under the limit on `claude` too; 11 took 186.67 s there. `/usr/bin/time` wrapped `timeout 61` for 11, with no `ulimit -v`
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R5 reviewed: pi measured 2026-12-24, release build of the rewritten binary: LARGE_RUN_THRESHOLD is `Some(120_000_000)`. `claude` was busy all day, so the runs were made on `workstation` (Ryzen 9 7950X, 32 threads; the operator allows performance tests there while `claude` is busy) and scaled to `claude`. SIZE, wall-clock, max RSS, CPU time on `workstation`: 100000000, 37.95 s and 38.25 s, 1.91 GB, 97.70 s; 110000000, 40.00 s, 2.12 GB, 109.94 s; 120000000, 48.51 s, 2.13 GB, 121.98 s; 130000000, 49.38 s, 2.27 GB, 138.19 s. Scale: the old binary took 48.85 s at 100000000 on a quiet `claude` (2026-12-03, `pi/README.md`) and 37.68 s and 37.47 s on `workstation`, a factor of 1.30, and the new binary is as fast as the old (at 120000000, 48.51 s against 48.66 s). That gives about 52 s at 110000000 and 63 s at 120000000 on `claude`, so 120000000 is over the limit and 110000000, 8% smaller, is under it. `/usr/bin/time` with no `ulimit -v`; no `timeout 61`, because every run ended below it; the load was below 4 before each run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000
- R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R6 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of goldbach and its tests are gone, one `read_line` is left; done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of goldbach are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the nine anchors sit in lib.rs lines 14-20, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R5 reviewed: 11 is over the limit and 10 under it on both machines: the record above gives the times on `claude` from 2026-12-03 beside the probes on `workstation`, which R5 as amended for goldbach allows; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of twin-primes and its tests are gone, one `read_line` is left; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of twin-primes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the five anchors sit in lib.rs lines 16-100, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec
- R5 reviewed: the record above gives the time of the largest K, which is under the limit, so the threshold is `None`; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the distinct curvatures are the result lines; the drawing and the counts are the summary, as in descartes.py; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of descartes and its tests are gone, one `read_line` is left; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of descartes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: descartes meets R16 as amended for it above; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: its one exclusion is in lib.rs line 857, above the new constants, so it does not move; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: R22 excepts pfactor, which takes no SIZE; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: pfactor takes no SIZE (R22), so it has no threshold; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: pfactor takes no SIZE (R22); its `--smoke` is that of R22; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: with no arguments pfactor exits 2 with usage and never reads stdin (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: pfactor prints its factorizations, as `pfactor.py` does; it takes no SIZE and has no `--show` (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: pfactor has no prompt; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pfactor are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: pfactor meets R16 as amended for it above; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: its one exclusion is in trial.rs, which is unchanged; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: done for pfactor in this PR; clique follows, Task 24 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- N6 reviewed: only a docstring sentence that this PR makes false changes, which N6 as amended above allows
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: R22 excepts clique, which takes no SIZE; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R5 reviewed: clique takes no SIZE (R22), so it has no threshold; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R6 reviewed: clique takes no SIZE (R22); its `--smoke` is that of R22; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: clique has no prompt; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R15 reviewed: the docs of clique are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: clique-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: done for clique in this PR and for pfactor in math#339; `tests/test_rust_smoke_sizes.py` compares the constants with a second copy, because clique has no Python twin

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, zeta)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for tests/test_crate_uniformity.py; no hunk in the diff touches it. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | Looked for Cargo.toml hunks (sq profile, factorial clap entry); the diff has none. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | Looked for a test requiring <crate>-rs/CLAUDE.md and for the pi and prime moves; only zeta/zeta-rs/CLAUDE.md is edited. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | DIFFERS | Scope: zeta declares SMOKE_SIZE = 2 and LARGE_RUN_THRESHOLD = Some(6), matching the R5 amendment, and size_constants_are_pinned pins both. The diff converts only zeta; the other crates the requirement covers are not in it. | - R4 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24); `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec |
| R5 | both | DIFFERS | Scope: zeta's amendment gives SIZE, wall-clock, max RSS and CPU time, relates workstation to claude by SIZE 5 (6.47 s against 6.42 s), and the timed-out SIZE 6 probe shows 1,671 s of CPU time; it does not state /usr/bin/time or the absence of ulimit -v. The diff converts only zeta; the other crates the requirement covers are not in it. | - R5 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24) |
| R6 | both | DIFFERS | Scope: zeta accepts SIZE [--show] [--yes] and --smoke, reads no stdin with either, and refuses N >= 6 without --yes with exit 1 before touching a file; it also refuses N = 5 with --refine, below the public constant, as the R5 amendment records. The diff converts only zeta; the other crates the requirement covers are not in it. | - R6 -> Every binary that takes a SIZE accepts `SIZE [--show] [--yes]` and `--smoke`, never reads stdin when SIZE or `--smoke` is given, and refuses a SIZE at or above a non-`None` LARGE_RUN_THRESHOLD without `--yes` by exiting 1 before writing any file, with a message naming `--yes`; a crate may refuse a smaller SIZE too when an option of its own multiplies the work. — `zeta 5 --refine` runs for minutes where `zeta 5` takes 6 s |
| R7 | both | DIFFERS | Scope: zeta exits 2 with clap's usage without a terminal, and EOF at its single prompt prints a newline then 'Error: no input; pass SIZE as an argument (e.g. zeta 2).' and exits 1. The diff converts only zeta; the other crates the requirement covers are not in it. | - R7 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24) |
| R8 | both | DIFFERS | Scope: zeta prints the table to stdout only with --show, before the summary (--smoke ignores --show). The diff converts only zeta; the other crates the requirement covers are not in it. | - R8 reviewed: the table rows are the result lines; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24) |
| R9 | both | NOT-BUILT | Looked for a factorial change; the diff has none. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | Looked for scripts/cli_contract.py and its --rust mode; no hunk in the diff touches it. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | Looked for tests/test_cli_contract_harness.py; no hunk in the diff touches it. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Looked for scripts/crate_templates/Makefile, a rust-check.sh contract mode and a test requiring tests/cli.rs; none is in the diff, which only extends zeta's own tests/cli.rs. | - R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R13 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | DIFFERS | Scope: zeta's re-prompt loop and the tests that drove it are removed, with tests of the single prompt added. The diff converts only zeta; the other crates the requirement covers are not in it. | - R14 reviewed: the re-prompt loop of zeta and its tests are gone, one `read_line` is left; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24) |
| R15 | both | DIFFERS | Scope: only zeta/zeta-rs/CLAUDE.md (and zeta/README.md) describe the new usage; ADR-0058, root CLAUDE.md, the root README.md CLI table and the other crates' CLAUDE.md files are not in the diff. | - R15 reviewed: the docs of zeta are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | DIFFERS | Scope: zeta's run has the required shape and returns i32, main() is coverage-excluded and passes unlocked stdout and stderr, and in-process tests cover the R6-R8 paths, using temp dirs or an in-memory store. The diff converts only zeta; the other crates the requirement covers are not in it. | - R16 reviewed: zeta-rs has exactly this `run`; a failed write exits 4 and not 1, because the zeta spec gives it that code; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24) |
| R17 | both | NOT-BUILT | Looked for a .cargo/mutants.toml hunk re-anchoring exclude_re entries, and for tests/test_mutants_exclusions.py; neither is in the diff, although zeta's main.rs, lib.rs, verify.rs and spacing.rs all shift lines. The diff cannot show whether zeta has line-anchored entries. | - R17 reviewed: `zeta-rs/.cargo/mutants.toml` has no exclusions, so there is nothing to re-anchor |
| R18 | both | NOT-BUILT | Looked for scripts/pre-push and tests/scripts/pre_push.bats; neither is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Looked for a root Makefile test-rust target and tests/scripts/makefile.bats; neither is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | Looked for scripts/crate_templates/nextest.toml, the coverage job timeout and their test; none is in the diff. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | Looked for the math-new-cli skill file; the diff does not contain it. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | Looked for CONTRACT_ARGS and CONTRACT_EXPECT in clique and pfactor; the diff has neither, and tests/test_rust_smoke_sizes.py still lists clique in NOT_YET. | - R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R5 reviewed: descartes measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 7, 0.79 s, 31 MB, 10.64 s; 8 (the range maximum), 26.02 s, 285 MB, 375.64 s. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 24 to 30 of 48 threads), which can only lengthen a run, and K = 8 took 11.76 s on 2026-12-03 (`descartes/README.md`)
- R16 reviewed: descartes' `run` is `pub fn run(argv, stdin, term, out_dir, stdout, stderr) -> i32`. It takes the raw arguments, so that clap's errors go to the injected streams, and a `Terminal` in place of `stdin_is_tty`, because the drawing also needs the size of the terminal. The rest of R16 holds
- R7 reviewed: descartes asks once, as R7 says. A K outside 1 to 8 exits 2, at the prompt too, where the other crates exit 1: R14 of 2026-11-15-descartes-design.md requires 2 for the argument, as `descartes.py` exits, and the prompt answer gets the same code
- R4 reviewed: correction to the prime answer below, which says that the Design table gives prime the smoke size 6: the table gives 3. math#334 shipped 6; prime-rs now has 3, and `tests/test_rust_smoke_sizes.py` compares the `SMOKE_SIZE` of each crate on the contract with the Python twin's, or with this spec's value for the Rust-only crates
- R5 reviewed: goldbach measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 2.17 s, 2.6 MB, 2.16 s; 6, stopped at 62 s with 12.2 GB of its 34 GB written, 8.1 MB, 61.97 s, over the time limit. On `claude` itself, at load 100 of 48 threads, 5 took 11.17 s, 2.1 MB, 5.22 s, so it is under the limit there. `/usr/bin/time` wrapped `timeout` (62 s for 6), with no `ulimit -v`
- R5 reviewed: twin-primes measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.01 s, 3.1 MB, 1.01 s; 10, 10.40 s, 2.7 MB, 10.32 s; 11, stopped at 61 s with 3.3 GB of its 5.8 GB written, 8.3 MB, 60.98 s, over the time limit. The old binary took 10.56 s at 10 there and 16.33 s on `claude` (2026-12-03, `twin-primes/README.md`), so 10 is under the limit on `claude` too; 11 took 186.67 s there. `/usr/bin/time` wrapped `timeout 61` for 11, with no `ulimit -v`
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R5 reviewed: pi measured 2026-12-24, release build of the rewritten binary: LARGE_RUN_THRESHOLD is `Some(120_000_000)`. `claude` was busy all day, so the runs were made on `workstation` (Ryzen 9 7950X, 32 threads; the operator allows performance tests there while `claude` is busy) and scaled to `claude`. SIZE, wall-clock, max RSS, CPU time on `workstation`: 100000000, 37.95 s and 38.25 s, 1.91 GB, 97.70 s; 110000000, 40.00 s, 2.12 GB, 109.94 s; 120000000, 48.51 s, 2.13 GB, 121.98 s; 130000000, 49.38 s, 2.27 GB, 138.19 s. Scale: the old binary took 48.85 s at 100000000 on a quiet `claude` (2026-12-03, `pi/README.md`) and 37.68 s and 37.47 s on `workstation`, a factor of 1.30, and the new binary is as fast as the old (at 120000000, 48.51 s against 48.66 s). That gives about 52 s at 110000000 and 63 s at 120000000 on `claude`, so 120000000 is over the limit and 110000000, 8% smaller, is under it. `/usr/bin/time` with no `ulimit -v`; no `timeout 61`, because every run ended below it; the load was below 4 before each run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000
- R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R6 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of goldbach and its tests are gone, one `read_line` is left; done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of goldbach are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the nine anchors sit in lib.rs lines 14-20, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R5 reviewed: 11 is over the limit and 10 under it on both machines: the record above gives the times on `claude` from 2026-12-03 beside the probes on `workstation`, which R5 as amended for goldbach allows; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of twin-primes and its tests are gone, one `read_line` is left; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of twin-primes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the five anchors sit in lib.rs lines 16-100, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec
- R5 reviewed: the record above gives the time of the largest K, which is under the limit, so the threshold is `None`; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the distinct curvatures are the result lines; the drawing and the counts are the summary, as in descartes.py; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of descartes and its tests are gone, one `read_line` is left; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of descartes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: descartes meets R16 as amended for it above; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: its one exclusion is in lib.rs line 857, above the new constants, so it does not move; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: R22 excepts pfactor, which takes no SIZE; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: pfactor takes no SIZE (R22), so it has no threshold; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: pfactor takes no SIZE (R22); its `--smoke` is that of R22; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: with no arguments pfactor exits 2 with usage and never reads stdin (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: pfactor prints its factorizations, as `pfactor.py` does; it takes no SIZE and has no `--show` (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: pfactor has no prompt; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pfactor are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: pfactor meets R16 as amended for it above; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: its one exclusion is in trial.rs, which is unchanged; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: done for pfactor in this PR; clique follows, Task 24 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- N6 reviewed: only a docstring sentence that this PR makes false changes, which N6 as amended above allows
- R5 reviewed: zeta measured 2026-12-24 on `workstation` (`claude` was busy), release build of the rewritten binary, 32 threads: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 6.47 s, 43 MB, 172 s; 6, stopped by `timeout 61` after 1,671 s of CPU time, and in full 191 s, 415 MB, 3,600 s of CPU time with another job on the machine, all under `/usr/bin/time` with no `ulimit -v`. `claude` had 6.42 s and 130.82 s on 2026-12-03 (`zeta/README.md`)
- R5 reviewed: zeta's `--refine` multiplies the work, so a refined run has its own limit, 5, a private constant beside the public one: `zeta 4 --refine` took 6.79 s, and `zeta 5 --refine` was stopped by `timeout 61` after 1,288 s of CPU time. `cli_contract.py` checks only the public constant; the crate's tests check both
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24); `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec
- R5 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R7 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R8 reviewed: the table rows are the result lines; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of zeta and its tests are gone, one `read_line` is left; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R15 reviewed: the docs of zeta are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: zeta-rs has exactly this `run`; a failed write exits 4 and not 1, because the zeta spec gives it that code; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R17 reviewed: `zeta-rs/.cargo/mutants.toml` has no exclusions, so there is nothing to re-anchor
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded

## Spec alignment (2026-12-24, template)

- spec: docs/superpowers/specs/2026-10-25-uniform-rust-cli-and-cargo-design.md
- anchor: a28049369036b19c836c4e375c4de574574fd883
- in scope: R1, R2, R3, R4, R5, R6, R7, R8, R9, R10, R11, R12, R13, R14, R15, R16, R17, R18, R19, R20, R21, R22
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |
| R1 | A | NOT-BUILT | Looked for Cargo.toml comparison tests; only the pre-existing TestCargoTomlShape header appears, as context. | - R1 reviewed: already on master: built by math#180 |
| R2 | both | NOT-BUILT | No Cargo.toml is in the diff. | - R2 reviewed: already on master: built by math#180 |
| R3 | both | NOT-BUILT | No new crate CLAUDE.md, no test requiring one, and no pi/prime move; only one-line edits to fib-rs and sq-rs CLAUDE.md. | - R3 reviewed: already on master: built by math#180 |
| R4 | both | NOT-BUILT | No src/lib.rs is in the diff, so no SMOKE_SIZE or LARGE_RUN_THRESHOLD declaration or pinning test. | - R4 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342) |
| R5 | both | NOT-BUILT | No threshold measurement or spec amendment is in the diff. | - R5 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342) |
| R6 | both | NOT-BUILT | No Rust source is in the diff: no SIZE/--show/--yes/--smoke handling. | - R6 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342) |
| R7 | both | NOT-BUILT | No Rust source is in the diff: no no-argument or prompt/EOF handling. | - R7 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342) |
| R8 | both | NOT-BUILT | No Rust source is in the diff: no --show output handling. | - R8 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342) |
| R9 | both | NOT-BUILT | No factorial source or Cargo.toml is in the diff. | - R9 reviewed: already on master: built by math#180 |
| R10 | both | NOT-BUILT | The only change to scripts/cli_contract.py is a comment (run_matrix to _run_contract); the --rust mode is not in the diff. | - R10 reviewed: already on master: built by math#323 |
| R11 | A | NOT-BUILT | tests/test_cli_contract_harness.py is not in the diff. | - R11 reviewed: already on master: built by math#323 |
| R12 | both | NOT-BUILT | Partly evidenced. Present: the template test target runs rust-check.sh test then contract (scripts/crate_templates/Makefile:17-18), rendered to all 15 crate Makefiles, with a recipe test (tests/test_crate_uniformity.py:369) and a tests/cli.rs test (context, :363). Not found: the wrapper code that runs `python3 ../../scripts/cli_contract.py --rust .` under its CARGO_HOME and offline setting; scripts/rust-check.sh shows only a pre-existing contract-mode branch as context and a comment edit. | - R12 reviewed: done: this PR adds the template line and the test for it; the `contract` mode and the `tests/cli.rs` test are on master (math#323) |
| R13 | both | NOT-BUILT | Neither scripts/pre-push nor tests/scripts/pre_push.bats is in the diff. | - R13 reviewed: already on master: built by math#323 |
| R14 | both | NOT-BUILT | No Rust source or test is in the diff, so no read_line path removal. | - R14 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342) |
| R15 | both | NOT-BUILT | No ADR-0058, and no usage or CLI-table change; the docs edits only extend the `make test` description in root CLAUDE.md, README.md, fib-rs and sq-rs CLAUDE.md and zeta/README.md. | - R15 reviewed: this PR updates every line that says what `make test` runs; ADR-0058, root CLAUDE.md and the README section follow in the next PR, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md |
| R16 | both | NOT-BUILT | No Rust source is in the diff: no run() function or unit tests. | - R16 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342) |
| R17 | both | NOT-BUILT | No mutants.toml, tests/test_mutants_exclusions.py or pre-push change is in the diff. | - R17 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342) |
| R18 | both | NOT-BUILT | Neither scripts/pre-push nor tests/scripts/pre_push.bats is in the diff. | - R18 reviewed: already on master: built by math#180 |
| R19 | both | NOT-BUILT | Neither the root Makefile (test-rust target) nor tests/scripts/makefile.bats is in the diff. | - R19 reviewed: already on master: built by math#180 |
| R20 | both | NOT-BUILT | No nextest.toml or coverage timeout-minutes change; the ci.yml template change only adds a paths entry, and TestRustTimeBounds appears only as context. | - R20 reviewed: already on master: built by math#180 |
| R21 | both | NOT-BUILT | The ai-config math-new-cli SKILL.md is not in the diff. | - R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR |
| R22 | both | NOT-BUILT | No clique or pfactor source is in the diff: no CONTRACT_ARGS or CONTRACT_EXPECT. | - R22 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342) |

### Reviewed

- R4 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 (constants) and 20 (threshold pins) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 20 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R11 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 6 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R12 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 8 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 7 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R14 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Tasks 9-19 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 21 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R21 reviewed: P1 of the two-PR plan builds R1-R3, R9 and R18-R20; this requirement is P2, Task 23 (its own ai-config PR) of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: operator decision 2026-12-23: each crate's threshold is measured and recorded in that crate's own PR, because it replaces the confirmation prompt the same PR removes
- R11 reviewed: fixed by "fix(review): name the right rerun command and cover every Rust-mode case"; audit of all nine cases, size 1-6 and closed-form 1-3: each now has a Rust-mode test that fails on a defective stub
- R1 reviewed: already on master: built by P1 (math#180)
- R2 reviewed: already on master: built by P1 (math#180)
- R3 reviewed: already on master: built by P1 (math#180)
- R4 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by P1 (math#180)
- R12 reviewed: this PR adds the `contract` mode and the `tests/cli.rs` requirement; the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, so that master stays green while crates are converted (operator decision 2026-12-23)
- R14 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: not in this PR: Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: not in this PR: each crate PR builds it for its crate, Tasks 9-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by P1 (math#180)
- R19 reviewed: already on master: built by P1 (math#180)
- R20 reviewed: already on master: built by P1 (math#180)
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: amicable measured 2026-12-23 on `claude`, release build, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.01 s, 6.3 MB, 0.01 s; 7, 0.76 s, 42 MB, 0.75 s; 8 (the range maximum), 10.85 s, 393 MB, 10.83 s. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`, and none timed out. Machine load was about 9, which can only lengthen a run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the measurement record now gives CPU time for every SIZE and the probe method
- R6 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `--smoke` ignores `--show`, as the Python CLIs do (ADR-0030)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: amicable had no `read_line` prompt to remove; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: amicable's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for amicable in this PR; the other crates follow, one PR each, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; amicable never refuses a size, so its refusal is tested through `refuse_large_run` with a threshold passed in, and a crate with a real threshold tests it through `run`
- R17 reviewed: amicable has one exclusion, on a `lib.rs` line that did not move, so nothing needed re-anchoring; `tests/test_mutants_exclusions.py` passes; the other crates follow, Tasks 10-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: collatz measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(10)`. SIZE, wall-clock, max RSS, CPU time: 5, 0.00 s, 2.8 MB, 0.00 s; 6, 0.03 s, 6.3 MB, 0.02 s; 7, 0.37 s, 42 MB, 0.36 s; 8, 4.21 s, 393 MB, 4.20 s; 9, 42.95 s, 3.9 GB, 42.94 s; 10, 66.96 s including the stop at 61 s, 39.0 GB, 66.95 s, so it exceeds both limits. Each probe ran alone under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; for SIZE 10 `time` wrapped `timeout`, because a killed `time` prints nothing. Machine load was about 6 of 48 threads
- R5 reviewed: fib measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `Some(5)`. SIZE, wall-clock, max RSS, CPU time: 1, 0.00 s, 2.5 MB, 0.00 s; 2, 0.00 s, 2.8 MB, 0.00 s; 3, 0.01 s, 4.8 MB, 0.01 s; 4, 1.62 s, 11.3 MB, 1.62 s; 5, 61.00 s including the stop at 61 s, 11.3 MB, 60.98 s, with 4.5 GB of about 24 GB written, so it exceeds the time limit (the same generator on master, stopped at 64 s, had used 63.98 s). Each probe ran alone under `timeout 61` and `/usr/bin/time` with no `ulimit -v`; for SIZE 5 `time -v` wrapped `timeout`, because a killed `time` prints nothing
- R5 reviewed: perfect-numbers measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 6, 0.00 s, 2.8 MB, 0.00 s; 20, 0.00 s, 2.8 MB, 0.00 s; 40, 0.00 s, 2.4 MB, 0.00 s; 54 (the maximum), 0.00 s, 2.8 MB, 0.00 s. Not every SIZE was probed: the work grows with SIZE and the maximum is below the resolution of `time`
- R5 reviewed: sq measured 2026-12-24 on `claude`, release build of the rewritten binary, 1 thread: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 1 (the only valid SIZE), 0.00 s, 2.5 MB, 0.00 s, under `timeout 61` and `/usr/bin/time -v` with no `ulimit -v`; the machine was busy (load 57 on 48 threads), which cannot make a run look faster
- R5 reviewed: factorial measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(37_000_000)`. SIZE, wall-clock, max RSS, CPU time: 1000, 0.00 s, 3 MB, 0.03 s; 10000000, 11.44 s, 216 MB, 13.30 s; 20000000, 27.35 s, 448 MB, 31.80 s; 37000000, 60.27 s, 845 MB, 71.47 s, over the time limit; 40000000, 61.09 s including the stop at 61 s, 916 MB, 73.48 s. 34000000 took 55.70 s, 762 MB, 65.26 s, on a busy machine (load 16 of 48 threads), which can only make it slower, so the first SIZE over 60 s lies between 34000000 and 37000000 and the threshold is within 10% of it, the tolerance that the plan sets for this crate. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; for the other SIZEs the load was below 4 before each probe
- R5 reviewed: e measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `Some(200_000_000)`. SIZE, wall-clock, max RSS, CPU time: 10000000, 1.84 s, 116 MB, 3.70 s; 100000000, 26.84 s, 1.22 GB, 47.97 s; 182000000, 56.60 s, 1.77 GB, 99.62 s; 200000000, 60.81 s, 2.08 GB, 107.69 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`; the load was below 4 before each probe
- R5 reviewed: descartes measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads: LARGE_RUN_THRESHOLD is `None`. SIZE, wall-clock, max RSS, CPU time: 7, 0.79 s, 31 MB, 10.64 s; 8 (the range maximum), 26.02 s, 285 MB, 375.64 s. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 24 to 30 of 48 threads), which can only lengthen a run, and K = 8 took 11.76 s on 2026-12-03 (`descartes/README.md`)
- R16 reviewed: descartes' `run` is `pub fn run(argv, stdin, term, out_dir, stdout, stderr) -> i32`. It takes the raw arguments, so that clap's errors go to the injected streams, and a `Terminal` in place of `stdin_is_tty`, because the drawing also needs the size of the terminal. The rest of R16 holds
- R7 reviewed: descartes asks once, as R7 says. A K outside 1 to 8 exits 2, at the prompt too, where the other crates exit 1: R14 of 2026-11-15-descartes-design.md requires 2 for the argument, as `descartes.py` exits, and the prompt answer gets the same code
- R4 reviewed: correction to the prime answer below, which says that the Design table gives prime the smoke size 6: the table gives 3. math#334 shipped 6; prime-rs now has 3, and `tests/test_rust_smoke_sizes.py` compares the `SMOKE_SIZE` of each crate on the contract with the Python twin's, or with this spec's value for the Rust-only crates
- R5 reviewed: goldbach measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 2.17 s, 2.6 MB, 2.16 s; 6, stopped at 62 s with 12.2 GB of its 34 GB written, 8.1 MB, 61.97 s, over the time limit. On `claude` itself, at load 100 of 48 threads, 5 took 11.17 s, 2.1 MB, 5.22 s, so it is under the limit there. `/usr/bin/time` wrapped `timeout` (62 s for 6), with no `ulimit -v`
- R5 reviewed: twin-primes measured 2026-12-24 on `workstation` (Ryzen 9 7950X, faster than `claude`, which was busy; load below 4), release build of the rewritten binary, 1 thread, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.01 s, 3.1 MB, 1.01 s; 10, 10.40 s, 2.7 MB, 10.32 s; 11, stopped at 61 s with 3.3 GB of its 5.8 GB written, 8.3 MB, 60.98 s, over the time limit. The old binary took 10.56 s at 10 there and 16.33 s on `claude` (2026-12-03, `twin-primes/README.md`), so 10 is under the limit on `claude` too; 11 took 186.67 s there. `/usr/bin/time` wrapped `timeout 61` for 11, with no `ulimit -v`
- R5 reviewed: prime measured 2026-12-24 on `claude`, release build of the rewritten binary, 48 threads, output on disk: LARGE_RUN_THRESHOLD is `Some(11)`. SIZE, wall-clock, max RSS, CPU time: 9, 1.89 s, 58 MB, 4.01 s; 10, 19.86 s, 58 MB, 41.70 s; 11, stopped at 61 s with 32% sieved, 58 MB, 145.90 s, over the time limit. `/usr/bin/time` wrapped `timeout 61`, with no `ulimit -v`. The machine was busy (load 90 of 48 threads), which can only lengthen a run; at 11 the old binary, whose sieve is the same, also reached only 41% in 61 s at load 7, and took 125.44 s on 2026-12-03 at load below 3
- R5 reviewed: pi measured 2026-12-24, release build of the rewritten binary: LARGE_RUN_THRESHOLD is `Some(120_000_000)`. `claude` was busy all day, so the runs were made on `workstation` (Ryzen 9 7950X, 32 threads; the operator allows performance tests there while `claude` is busy) and scaled to `claude`. SIZE, wall-clock, max RSS, CPU time on `workstation`: 100000000, 37.95 s and 38.25 s, 1.91 GB, 97.70 s; 110000000, 40.00 s, 2.12 GB, 109.94 s; 120000000, 48.51 s, 2.13 GB, 121.98 s; 130000000, 49.38 s, 2.27 GB, 138.19 s. Scale: the old binary took 48.85 s at 100000000 on a quiet `claude` (2026-12-03, `pi/README.md`) and 37.68 s and 37.47 s on `workstation`, a factor of 1.30, and the new binary is as fast as the old (at 120000000, 48.51 s against 48.66 s). That gives about 52 s at 110000000 and 63 s at 120000000 on `claude`, so 120000000 is over the limit and 110000000, 8% smaller, is under it. `/usr/bin/time` with no `ulimit -v`; no `timeout 61`, because every run ended below it; the load was below 4 before each run
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives collatz the smoke size 5
- R5 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: collatz's `prompt_n` loop and its tests are gone, one `read_line` is left; done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: collatz's own docs are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for collatz in this PR (amicable: math#324); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test writes to `/dev/full`, which is the only way to reach the error of the final flush, and it creates no file
- R17 reviewed: collatz-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives fib the smoke size 3
- R5 reviewed: the SIZE 5 probe was repeated on the rewritten binary under the prescribed command and the record above now states it; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of fib and its tests are gone, one `read_line` is left; done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of fib are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for fib in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: fib-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives perfect-numbers the smoke size 6
- R5 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the per-exponent lines are the report on each exponent tested, as in the Python program, which prints them without `--show` too; `--show` adds the bare result lines; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of perfect-numbers and its tests are gone, one `read_line` is left; done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of perfect-numbers are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for perfect-numbers in this PR (amicable: math#324, collatz: math#326); the other crates follow, one PR each, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: the `if pn > limit` anchor is moved with its line; the two `max_p` anchors in main.rs are removed instead and `verify_perfect` in lib.rs is narrowed (N4 amended above); the other crates follow, Tasks 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives sq the smoke size 1
- R5 reviewed: the probe was repeated under `timeout 61` and `/usr/bin/time -v`, and the record above now says so; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of sq and its tests are gone, one `read_line` is left; done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of sq are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for sq in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one or two tests use `/dev/full`, the only way to reach the error of the final flush or a stdout that refuses every write, and they create no file
- R17 reviewed: sq-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives factorial the smoke size 1000
- R6 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of factorial and its tests are gone, one `read_line` is left; done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of factorial are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for factorial in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; no test uses a path outside its temp directory
- R17 reviewed: the three anchors sit in lib.rs lines 13-41, which are unchanged, so none moves; each was checked to hide one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives e the smoke size 10000
- R5 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`e = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of e and its tests are gone, one `read_line` is left; done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of e are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for e in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; one test sends stderr to `/dev/full`, the only way to reach a progress line that cannot be written
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the ten others are removed (N4 amended above); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives prime the smoke size 6
- R5 reviewed: 11 is over the limit: the record above gives the quiet-machine time from 2026-12-03 beside the probe on a busy one; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of prime and its tests are gone, one `read_line` is left; done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of prime are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for prime in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the three anchors sit in lib.rs lines 35, 37 and 199, which do not move, and `tests/test_mutants_exclusions.py` passes; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; the Design table gives pi the smoke size 10000
- R5 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the digit line of the file is the result line; the preview of at most 100 digits (`π = ...`) is a different line, which the Python program prints too without `--show`; `--smoke` turns `--show` off, as in every crate; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of pi and its tests are gone, one `read_line` is left; done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pi are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for pi in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the six anchors that stay are re-anchored and each hides one mutant; the three on the old write-chunk constant are removed, because the constant is now a literal (N4 as amended for e); the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R6 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of goldbach and its tests are gone, one `read_line` is left; done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of goldbach are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for goldbach in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the nine anchors sit in lib.rs lines 14-20, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 3, against this spec
- R5 reviewed: 11 is over the limit and 10 under it on both machines: the record above gives the times on `claude` from 2026-12-03 beside the probes on `workstation`, which R5 as amended for goldbach allows; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of twin-primes and its tests are gone, one `read_line` is left; done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of twin-primes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: done for twin-primes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach and twin-primes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; tests that need a stream which refuses every write use `/dev/full`, and create no file there
- R17 reviewed: the five anchors sit in lib.rs lines 16-100, which are unchanged; each hides one mutant that the tests miss; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md; `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec
- R5 reviewed: the record above gives the time of the largest K, which is under the limit, so the threshold is `None`; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: the distinct curvatures are the result lines; the drawing and the counts are the summary, as in descartes.py; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of descartes and its tests are gone, one `read_line` is left; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of descartes are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: descartes meets R16 as amended for it above; done for descartes in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: its one exclusion is in lib.rs line 857, above the new constants, so it does not move; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: R22 excepts pfactor, which takes no SIZE; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R5 reviewed: pfactor takes no SIZE (R22), so it has no threshold; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R6 reviewed: pfactor takes no SIZE (R22); its `--smoke` is that of R22; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R7 reviewed: with no arguments pfactor exits 2 with usage and never reads stdin (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R8 reviewed: pfactor prints its factorizations, as `pfactor.py` does; it takes no SIZE and has no `--show` (R22); done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: pfactor has no prompt; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R15 reviewed: the docs of pfactor are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: pfactor meets R16 as amended for it above; done for pfactor in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor and descartes: one PR each on 2026-12-24); the other crates follow, one PR each, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: its one exclusion is in trial.rs, which is unchanged; the other crates follow, the open Tasks among 11-19 and 24-27 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: done for pfactor in this PR; clique follows, Task 24 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- N6 reviewed: only a docstring sentence that this PR makes false changes, which N6 as amended above allows
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: R22 excepts clique, which takes no SIZE; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R5 reviewed: clique takes no SIZE (R22), so it has no threshold; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R6 reviewed: clique takes no SIZE (R22); its `--smoke` is that of R22; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: clique has no prompt; done for clique in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R15 reviewed: the docs of clique are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R17 reviewed: clique-rs has no `.cargo/mutants.toml`, so there is nothing to re-anchor
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: done for clique in this PR and for pfactor in math#339; `tests/test_rust_smoke_sizes.py` compares the constants with a second copy, because clique has no Python twin
- R5 reviewed: zeta measured 2026-12-24 on `workstation` (`claude` was busy), release build of the rewritten binary, 32 threads: LARGE_RUN_THRESHOLD is `Some(6)`. SIZE, wall-clock, max RSS, CPU time: 5, 6.47 s, 43 MB, 172 s; 6, stopped by `timeout 61` after 1,671 s of CPU time, and in full 191 s, 415 MB, 3,600 s of CPU time with another job on the machine, all under `/usr/bin/time` with no `ulimit -v`. `claude` had 6.42 s and 130.82 s on 2026-12-03 (`zeta/README.md`)
- R5 reviewed: zeta's `--refine` multiplies the work, so a refined run has its own limit, 5, a private constant beside the public one: `zeta 4 --refine` took 6.79 s, and `zeta 5 --refine` was stopped by `timeout 61` after 1,288 s of CPU time. `cli_contract.py` checks only the public constant; the crate's tests check both
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24); `tests/test_rust_smoke_sizes.py` checks the smoke size, 2, against this spec
- R5 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R7 reviewed: done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R8 reviewed: the table rows are the result lines; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: the `contract` mode and the `tests/cli.rs` requirement are on master (math#323); the template line comes last, in Task 28 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R13 reviewed: already on master: built by math#323
- R14 reviewed: the re-prompt loop of zeta and its tests are gone, one `read_line` is left; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R15 reviewed: the docs of zeta are updated here; ADR-0058, root CLAUDE.md and the README CLI table are Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: zeta-rs has exactly this `run`; a failed write exits 4 and not 1, because the zeta spec gives it that code; done for zeta in this PR (amicable: math#324, collatz: math#326, fib: math#327, perfect-numbers: math#330, sq: math#331, factorial: math#332, e: math#333, prime: math#334 and math#336, pi: math#335, goldbach: math#337, twin-primes: math#338, pfactor: math#339, descartes: math#340, clique and zeta: one PR each on 2026-12-24)
- R17 reviewed: `zeta-rs/.cargo/mutants.toml` has no exclusions, so there is nothing to re-anchor
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: not in this PR: the clique and pfactor PRs, Tasks 24 and 26 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R1 reviewed: already on master: built by math#180
- R2 reviewed: already on master: built by math#180
- R3 reviewed: already on master: built by math#180
- R4 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- R5 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- R6 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- R7 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- R8 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- R9 reviewed: already on master: built by math#180
- R10 reviewed: already on master: built by math#323
- R11 reviewed: already on master: built by math#323
- R12 reviewed: done: this PR adds the template line and the test for it; the `contract` mode and the `tests/cli.rs` test are on master (math#323)
- R13 reviewed: already on master: built by math#323
- R14 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- R15 reviewed: this PR updates every line that says what `make test` runs; ADR-0058, root CLAUDE.md and the README section follow in the next PR, Task 22 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md
- R16 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- R17 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)
- R18 reviewed: already on master: built by math#180
- R19 reviewed: already on master: built by math#180
- R20 reviewed: already on master: built by math#180
- R21 reviewed: not in this PR: Task 23 of docs/superpowers/plans/2026-10-26-uniform-rust-cli-and-cargo.md, an ai-config PR
- R22 reviewed: on master: all 15 crates have it, one PR each (math#324 to math#342)

### Verifications

- V1: no evidence recorded
- V2: no evidence recorded
- V3: no evidence recorded
- V4: no evidence recorded
- V5: no evidence recorded
- V6: no evidence recorded
