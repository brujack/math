# zeta --primes Implementation Plan

> **Status: DONE** — merged in math#369 (4174176).

spec: docs/superpowers/specs/2026-12-26-zeta-primes-design.md

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `zeta N --primes` (N = 2 to 4) rebuilds π(x) from the zeros it has just found, draws the staircase appearing, and prints how many counts come out right.

**Architecture:** `src/primes.rs` holds the numbers (formula, sieve, one parallel pass over all x). `src/prime_report.rs` turns them into text. `src/main.rs` runs both between refinement and the save, and prints the text last.

**Tech Stack:** Rust 2024, existing crates only (clap, rayon, rug, tempfile for tests).

## Global Constraints

- Every requirement R1 to R17 and non-goal N1 to N5 of the spec applies. Exact strings are in the spec; copy them.
- No new dependency, no `unsafe`, no `#[ignore]`.
- Without `--primes`, nothing changes except `--help` and `Elapsed:`.
- Work only in the branch worktree. Do not edit `Makefile`, `.cargo/mutants.toml`, workflows or templates.
- Read `~/.claude/standards/rust.md` before writing Rust.
- `make test` in `zeta/zeta-rs` (lint, nextest, CLI contract) takes about a minute; run it in the foreground with a 600 s timeout.
- Commit messages: Conventional Commits, with the two trailer lines given in the dispatch.

## Verification of the whole

- `cd zeta/zeta-rs && make test` passes, and `./target/release/zeta 2 --primes` after `Elapsed:` equals `tests/fixtures/primes_n2.txt`. That file is made by the orchestrator with a separate Python program before Task 3, never from the program's own output.
- `zeta 4 --primes` prints the table in the spec's Design section, value for value.
- `zeta 5 --primes --yes` prints `Error: --primes needs N from 2 to 4.` and exits 1 with no file made.
- Orchestrator at the end: V1 to V4 of the spec, changed-line mutation run, master's binary against the new one without `--primes`.

### Task 1: The numbers

```yaml-task
id: 1
description: Add src/primes.rs with the explicit formula, the sieve and one parallel pass over every x
role: executor
model: sonnet
tdd: required
requirements: [R8, R9]
acceptance:
  - cmd: 'cd zeta/zeta-rs && cargo nextest run --lib primes:: 2>&1 | tail -5'
    exit_code: 0
    stdout_match: "[1-9][0-9]* passed"
  - cmd: cd zeta/zeta-rs && make test
    exit_code: 0
max_retries: 3
files_touched:
  - zeta/zeta-rs/src/primes.rs
  - zeta/zeta-rs/src/lib.rs
  - zeta/zeta-rs/src/verify.rs
depends_on: []
```

**Interfaces**
- Consumes: `verify::{Runner, PoolPolicy, Fault}` (`Runner::new(policy, stderr)`, `runner.try_map(len, |i| -> Result<R, Fault>)`), `isolate::midpoint(a, b)`, `rug::Float::eint`.
- Produces, all `pub`, for Task 2 and 3:

```rust
/// Columns of dots in a drawing.
pub const COLUMNS: usize = 140;
/// The largest whole x of the `right` column; the smallest is 2.
pub const RIGHT_MAX: usize = 999;

/// π(x) for x = 0..=limit from a sieve.
pub fn exact_counts(limit: usize) -> Vec<u32>;
/// How many zeros each table row uses, for N = 2, 3 and 4 (R5, R7).
pub fn zero_counts(n: u32, heights: &[f64]) -> Vec<usize>;
/// x at a column of a drawing: 2 + 48(i + 0.5)/140.
pub fn column_x(i: usize) -> f64;

#[derive(Debug, Clone, PartialEq)]
pub struct Row {
    pub zeros: usize,
    pub curve: Vec<f64>,   // COLUMNS values
    pub powers: Vec<f64>,  // x = 10^1 ..= 10^n
    pub right: usize,
}
#[derive(Debug, Clone, PartialEq)]
pub struct PrimeCounts {
    pub rows: Vec<Row>,         // one for each of zero_counts
    pub exact_curve: Vec<f64>,  // COLUMNS values
    pub exact_powers: Vec<u32>,
}
pub fn rebuild<E: Write>(n: u32, brackets: &[(f64, f64)], policy: PoolPolicy, stderr: &mut E)
    -> Result<PrimeCounts, Fault>;
```

**The core** (private; write the tests first):

```rust
/// Steps of the continued fraction for Ei and E1.
const STEPS: u32 = 20;
/// Terms of the sum over the trivial zeros.
const TRIVIAL_TERMS: u32 = 30;

/// E1(y) for y >= 2 ln 2: e^-y / (y + f), f = 1/(1 + 1/(y + 2/(1 + 2/(y + ...)))).
fn e1(y: f64) -> f64 {
    let mut f = 0.0;
    for k in (1..=STEPS).rev().map(f64::from) {
        f = k / (1.0 + k / (y + f));
    }
    (-y).exp() / (y + f)
}
/// Re Ei(re + i im), im > 0: the same fraction with w = -z. The iπ it leaves out has no real part.
fn re_ei(re: f64, im: f64) -> f64;           // plain (f64, f64) complex arithmetic
/// π_K(x) for every K in `counts` (ascending), adding the zeros in order of height.
fn values_at(x: f64, heights: &[f64], counts: &[usize]) -> Vec<f64>;
```

`values_at`: for n = 1, 2, ... while `2f64.powi(n) <= x` (compare with x itself, never with logarithms) and μ(n) ≠ 0, with y = ln x / n: smooth part μ(n)/n · (Ei(y) − ln 2 + Σ_{k=1..30} e1(2ky)), Ei(y) from `rug` at 53 bits; each zero t subtracts Σ_n μ(n)/n · 2 · re_ei(y/2, t·y). Push the running value whenever the number of zeros added equals an entry of `counts` (0 included).

`rebuild`: heights are the midpoints of the brackets; the x values are the 140 columns, 10^1..=10^n, and k + 0.5 for k in 2..=999, in one list; `runner.try_map` over that list with one `values_at` for each x, so the result cannot depend on the number of threads. `right` counts the k with |value − exact_counts[k]| < 0.5. The sieve goes to max(10^n, 999).

`zero_counts`: N = 2 gives 0, 10, all; N = 3 gives 0, 10, 100, all; N = 4 gives 0, 10, 100, those with t ≤ 1000, all. `rebuild` with fewer than 10 zeros or another n is a caller bug: `zero_counts` clamps every entry to `heights.len()` and drops repeats, so it cannot index out of range.

**Tests** (in `src/primes.rs`; the fixture is `tests/fixtures/odlyzko_1e3.txt`, last field of each line not starting with `#`)
- [ ] `exact_counts`: 4, 25, 168, 1229 at powers of ten; index 0 and 1 are 0; limits 0, 1 and 2 work.
- [ ] `e1` against mpmath: E1(2 ln 2) = 0.118662056447123, within 1e-7 relative; E1(2) = 0.0489005107080611 and E1(10) = 4.15696892968532e-6 within 1e-9 relative.
- [ ] `re_ei` at z = (1/2 + 14.134725141734694 i)·ln 2 and ·ln 10^4 against mpmath `m.ei`, within 1e-12 of |Ei|.
- [ ] `values_at` with the fixture: x = 100: 25.689 / 25.281 / 25.236 for 0 / 10 / 29 zeros; x = 1000: 168.335 / 168.090 / 167.567; x = 50: 14.894 / 15.092 / 15.090; x = 10: 4.426 / 3.929 / 4.002; x = 10000: 1226.889 with 0 and 1229.497 with 649; all within 0.001. x = 967.5 with 649 zeros is 0.497 from the exact count, within 0.001.
- [ ] `column_x(17) == 8.0` and `column_x(87) == 32.0` exactly, and the value with 0 zeros at x = 8 is below the one at 8 − 1e-9 by 0.165 within 0.01.
- [ ] `zero_counts` for N = 2, 3, 4 from made-up heights (29 up to 100, 649 up to 1000, 700 in all): `[0, 10, 29]`, `[0, 10, 100, 649]`, `[0, 10, 100, 649, 700]`; a list of 5 heights gives no entry above 5 and no repeat.
- [ ] `rebuild(3, fixture as (t, t))`: `right` is 516, 738, 924, 998; `rebuild(2, first 29)`: 516, 738, 810. The same call with `Serial` and with `Threads(3)` gives equal results.

Add `pub mod primes;` to `src/lib.rs`. `src/verify.rs` changes only if something there must become `pub(crate)`.

- [ ] Commit: `feat(zeta): compute prime counts from the zeros`

### Task 2: The text

```yaml-task
id: 2
description: Add src/prime_report.rs, which draws the staircases in braille and writes the table
role: executor
model: sonnet
tdd: required
requirements: [R4, R5, R6, R7]
acceptance:
  - cmd: 'cd zeta/zeta-rs && cargo nextest run --lib prime_report:: 2>&1 | tail -5'
    exit_code: 0
    stdout_match: "[1-9][0-9]* passed"
  - cmd: cd zeta/zeta-rs && make test
    exit_code: 0
max_retries: 3
files_touched:
  - zeta/zeta-rs/src/prime_report.rs
  - zeta/zeta-rs/src/lib.rs
depends_on: [1]
```

**Interfaces**
- Consumes from Task 1: `PrimeCounts`, `Row`, `COLUMNS`, `column_x`, `exact_counts`.
- Produces: `pub fn write_prime_report<W: Write>(out: &mut W, counts: &PrimeCounts) -> io::Result<()>`, and private `fn draw(curve: &[f64]) -> Vec<String>` (12 lines) and `fn prime_marks() -> String`.

**Drawing.** Dot row of a value y: `(3.0 * y).round().clamp(0.0, 47.0)`, counted from the bottom. Column i > 0 also fills every row between its own and column i − 1's. Cell (c, l) has the braille character U+2800 plus the bits 1, 2, 4, 64 for the left column's dots from top to bottom and 8, 16, 32, 128 for the right column's; a cell with no dot is a space; trailing spaces are removed. `prime_marks`: for each prime p from 2 to 47, `^` in cell i/2 of the first column i with `column_x(i) >= p`.

**Text**, exactly (the drawings are the rows with `zeros` up to the fourth, so N = 4's fifth row is only in the table):

```text

Prime counts rebuilt from the zeros (an approximation, not certified)
x from 2 to 50, y from 0 to 16; ^ marks a prime

0 zeros: the smooth estimate alone
<12 lines>
<marks>

10 zeros
...

exact
<12 lines>
<marks>

Each zero adds one wave to the smooth estimate.
right = whole x from 2 to 999, taken at x + 0.5, that round to the exact count
        zeros     x=10    x=100    x=1000    x=10000         right
            0    4.426   25.689   168.335   1226.889    516 of 998
        exact        4       25       168       1229
```

Column widths, right aligned: `zeros` 13; the powers 9, 9, 10, 11 in order; `right` 14. The `exact` row ends after its last number.

**Tests**
- [ ] `draw` of a constant 4.0 and of 3.9 and 4.1: all give the same single flat line. Of 0.0: the bottom dot row; of 16.0, 20.0 and −5.0: rows 47, 47 and 0.
- [ ] `draw` of a step from 1 to 3 at column 71: the rows between are filled in column 71 only.
- [ ] `prime_marks()` equals `^^  ^  ^     ^  ^     ^  ^    ^        ^  ^        ^     ^  ^    ^`. For p from 3, the marked cell is the one where the exact curve's dot row first rises.
- [ ] The whole text for a made-up `PrimeCounts` with two rows and N = 2; the header and rows for a made-up N = 4 with five rows: five table rows, four drawings plus `exact`.
- [ ] No line of the N = 4 text is longer than 80 characters (count `chars()`).
- [ ] A writer that fails after k bytes, for a k inside a drawing and one inside the table, returns its error.

Add `pub mod prime_report;` to `src/lib.rs`.

- [ ] Commit: `feat(zeta): draw the prime staircase and its table`

### Task 3: The flag

```yaml-task
id: 3
description: Wire --primes into the command line, the run and its failure paths
role: executor
model: sonnet
tdd: required
requirements: [R1, R2, R3, R10, R11, R12, R13, R14]
acceptance:
  - cmd: 'cd zeta/zeta-rs && cargo nextest run primes 2>&1 | tail -5'
    exit_code: 0
    stdout_match: "[1-9][0-9]* passed"
  - cmd: cd zeta/zeta-rs && make test
    exit_code: 0
max_retries: 3
files_touched:
  - zeta/zeta-rs/src/main.rs
  - zeta/zeta-rs/tests/cli.rs
depends_on: [2]
```

**Interfaces**
- Consumes: `zeta::primes::{rebuild, PrimeCounts}`, `zeta::prime_report::write_prime_report`, and `tests/fixtures/primes_n2.txt` (already committed: everything on stdout after the `Elapsed:` line of `zeta 2 --primes`).

**Changes in `src/main.rs`**
- [ ] `Cli`: `primes: bool` with `#[arg(long)]`, help `Rebuild the prime counts from the zeros (approximate; refines every zero; N from 2 to 4)`. Add `"primes"` to `smoke`'s `conflicts_with_all`.
- [ ] `const PRIMES_MAX_N: u32 = 4;`. With `cli.primes`, an N that is not 2, 3 or 4, from the argument or the prompt, writes `Error: --primes needs N from 2 to 4.` and exits 1. The prompt is then `Enter N (rebuilds the prime counts from the zeros up to height 10^N, 2-4): `. Give `parse_n`, `range_error` and `prompt_n` the flag; keep today's texts without it.
- [ ] `run_core`: refine when `cli.refine || cli.primes`. With `cli.primes`, write `Refining <count> zeros...` to `err` before refinement and `Rebuilding the prime counts...` before the sums, both as `let _ = writeln!(...)` like the N = 7 warning. Call the sums after refinement and before `Summary` takes `elapsed`; a fault writes `internal error: {e}` and returns 6, as refinement's does.
- [ ] `Env` gets `rebuild: fn(u32, &[(f64, f64)], PoolPolicy, &mut dyn Write) -> Result<PrimeCounts, Fault>` so a test can make the sums fault; production uses `primes::rebuild` (adapt with a small wrapper if the generic parameter needs it).
- [ ] `Summary` gets `spacing: bool` (`cli.refine`); `report` prints the spacing report only when it is set, then the prime report when there is one.

**Tests in `src/main.rs`** (`run_with`, N = 2, names containing `primes`)
- [ ] Text after the `Elapsed:` line equals the fixture; the test also states the rows' `516 of 998`, `738 of 998` and `810 of 998`; stderr has both progress lines; the saved table starts with `# n a b t_n w_n`.
- [ ] No spacing report with `--primes` alone; with `--primes --refine` it comes before `Prime counts rebuilt`.
- [ ] N = 5, 6, 7, 8 and `x`, as argument and typed at the prompt, with and without `--yes`: the message, exit 1, no file, and nothing on stdout except the prompt. The prompt text.
- [ ] Sums that fault: exit 6, no table, no `RH verified`, and an earlier table unchanged.
- [ ] A Z that is not verified or a failed save: none of the new text.
- [ ] A stdout writer that accepts everything up to the end of the `Elapsed:` line and then fails, one that fails inside a drawing and one that fails inside the table: exit 4, table saved.
- [ ] A stderr that always fails does not change stdout or the exit code of a `--primes` run.
- [ ] `Serial` and `Threads(3)` give the same text after `Elapsed:`.

**Tests in `tests/cli.rs`** (the built program)
- [ ] `--primes --smoke` exits 2 and stderr names both flags (`cannot be used with`).
- [ ] `e2e_` `zeta 2 --primes` equals the fixture after `Elapsed:`.
- [ ] `--help` has the text for `--primes`.

- [ ] Commit: `feat(zeta): add --primes`

### Task 4: The documents

```yaml-task
id: 4
description: README, CLAUDE.md, ADR and Backlog for --primes (documentation only, no behaviour)
role: executor
model: sonnet
tdd: not-applicable
requirements: [R15, R16, R17]
acceptance:
  - cmd: python3 -m unittest tests.test_project_readmes
    exit_code: 0
  - cmd: 'test "$(grep -c "Prime counts from zeta zeros" docs/superpowers/README.md)" = 0'
    exit_code: 0
max_retries: 3
files_touched:
  - zeta/README.md
  - zeta/zeta-rs/CLAUDE.md
  - docs/adr/0061-prime-counts-are-uncertified-sums.md
  - docs/adr/README.md
  - docs/superpowers/README.md
  - README.md
depends_on: [3]
```

- [ ] `zeta/README.md`, for a reader who knows no analytic number theory: a section on the primes in the zeros with the formula, every term explained in words, and where each is in the code (the README's From math to code table takes `values_at`, `re_ei`, `e1`, `exact_counts`); usage of `--primes`; the complete output of `zeta 3 --primes` after `Elapsed:` (run it, paste it); its limits. State as measurements, with the numbers the dispatch gives: the zeros up to 10^N give every count up to 10^N at N = 2 and 3 (worst errors 0.453 and 0.497); 6 of the 9000 from 1000 to 9999 miss at N = 4, the worst by 0.56 at 9742; no other heights tried in place of the 649 zeros came near 998 of 998, each construction named. Say that the zeros are certified and the counts are not. Follow the README standard and the other sections' style.
- [ ] `zeta/zeta-rs/CLAUDE.md`: usage line, flag rules, the two modules, the `rebuild` seam in `Env`, exit codes unchanged.
- [ ] ADR-0061 in the house format (Context, Decision, Consequences, Related) and its row in `docs/adr/README.md`: `--primes` prints uncertified `f64` sums inside a program whose other claims are certified. Why: bounding the explicit formula's error rigorously needs far more zeros and an error analysis, and the aim is to show the idea. What keeps the two apart: the heading line, no word "verified" near a count, and values printed even when they round wrong.
- [ ] Remove the Backlog row "Prime counts from zeta zeros". Root `README.md`: mention the flag where zeta is described, if its table lists options.
- [ ] Commit: `docs(zeta): explain --primes`

## Non-goal check

2026-12-26, one fresh reviewer: N1 to N5 all CLEAR, so no change to the plan or the spec.
