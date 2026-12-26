# zeta published count Implementation Plan

> **Status: DONE**, merged 2026-12-26 in math#357. Mutation testing (V3): 968 mutants, 818 caught, 23 timed out, 127 did not build, 0 missed.

spec: docs/superpowers/specs/2026-12-25-zeta-theta-check-design.md

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `zeta` refuses to print `RH verified` when its count of zeros is not the published one.

**Architecture:** `run_core` in `main.rs` compares the count of a `Verified` verdict with a table in `Env`, right after `verify` returns and before refinement. A mismatch is an internal error, exit 6. A root Python test ties the Rust table to `scripts/zeta_results.py`.

**Tech Stack:** Rust 2024 (zeta-rs), Python `unittest`.

## Global Constraints

- Message, exactly: `internal error: found <count> zeros up to <10^N>, but the published count is <published> (OEIS A072080)`
- Published counts for N = 2 to 7: 29, 649, 10142, 138069, 1747146, 21136125.
- No change to any printed line, exit code or file of a run whose count is right.
- No Rust code changes outside `main.rs`, comments excepted. No new dependency.
- The published count is used in this comparison only.
- Python runs under the main checkout's venv: `. /home/bruce/git-repos/personal/math/.venv/bin/activate`.

## Verification

- `make -C zeta/zeta-rs test` passes, then the spec's V1 on a scratch copy (every Problem row exits 6, no `RH verified`) and V2 at N = 6 (1747146, same table).

---

### Task 1: Compare the count before anything is claimed

```yaml-task
id: 1
description: Compare a verified count with the published one in run_core and stop with exit 6 on a mismatch.
role: executor
model: sonnet
tdd: required
requirements: [R1, R2, R3, R4, R5]
acceptance:
  - cmd: make -C zeta/zeta-rs test
    exit_code: 0
  - cmd: '. /home/bruce/git-repos/personal/math/.venv/bin/activate && python3 -m unittest tests.test_zeta_results && make lint'
    exit_code: 0
max_retries: 3
files_touched:
  - zeta/zeta-rs/src/main.rs
  - tests/test_zeta_results.py
depends_on: []
```

**Files:** `zeta/zeta-rs/src/main.rs` (constants near `MAX_N`, `struct Env`, `run`, `run_core`, the seven `Env { .. }` literals in the tests, `mod tests`); `tests/test_zeta_results.py`.

**Interfaces:**

- Produces: `const PUBLISHED_COUNTS: PublishedCounts` and `Env.published: PublishedCounts`, neither optional.

- [x] Write the failing Rust tests in `mod tests`, using the existing `MemStore`, `drive_with` and `FaultAfter` as `e2e_a_z_fault_during_refinement_exits_6_and_saves_no_table` does. For the published count of N = 2 set to 28 and to 30, run `2`, then `2 --show`, then `2 --refine`: exit 6, stdout empty, stderr's last line is `internal error: found 29 zeros up to 100, but the published count is 28 (OEIS A072080)` (30 likewise), the store holds no name. With 29: exit 0 and `RH verified: all 29 `.
- [x] A second test runs once with the right table and then, on the same store, with a wrong one: the first run's table is still there with the same bytes, and no temporary name is left.
- [x] A third test uses `FaultAfter` with `limit` set to the calls verification needs and `--refine` with a wrong table: stderr's last line is the count message, not the Z fault.
- [x] A fourth test asserts `PUBLISHED_COUNTS == [29, 649, 10142, 138069, 1747146, 21136125]`. The existing tests that go through `run` at N = 2 then fail if `run` passes a wrong entry for it.
- [x] Run them and see them fail to compile or fail.
- [x] Implement:

```rust
/// One count for each accepted N.
type PublishedCounts = [usize; (MAX_N - MIN_N + 1) as usize];
/// The number of zeros with 0 < Im s <= 10^N for N = MIN_N..=MAX_N (OEIS A072080). It can
/// only withdraw a claim (see `run_core`); `scripts/zeta_results.py` holds the same numbers.
const PUBLISHED_COUNTS: PublishedCounts = [29, 649, 10_142, 138_069, 1_747_146, 21_136_125];
```

  In `Env`: `/// The published count for each N, which a verified count must equal.` then `published: PublishedCounts,`. `run` passes `published: PUBLISHED_COUNTS`; so does every existing test literal. In `run_core`, directly after `let verdict = verify(..);`:

```rust
    // One fault can lower the zeros found and the zeros expected alike, so a verdict whose
    // count is not the published one is a bug. Checked before anything is refined or saved.
    let published = env.published[(n - MIN_N) as usize];
    if let Verdict::Verified { count, .. } = &verdict
        && *count != published
    {
        writeln!(
            err,
            "internal error: found {count} zeros up to {height}, but the published count is {published} (OEIS A072080)"
        )?;
        return Ok(6);
    }
```

- [x] Python test in `tests/test_zeta_results.py`: read `zeta/zeta-rs/src/main.rs`, match `const PUBLISHED_COUNTS: PublishedCounts = \[([0-9_, ]+)\];` exactly once, strip `_`, and compare with `list(zr.PUBLISHED_COUNTS.values())`; also assert that its keys are `[2, 3, 4, 5, 6, 7]` and that `MIN_N` is 2 and `MAX_N` is 7 in `main.rs`.
- [x] Prove the tests can fail, reverting after each: remove the comparison; move it after refinement; change `!=` to `<`; make `run` pass 30 for N = 2; change one Rust count (the Python test).
- [x] Commit: `feat(zeta): refuse a verdict whose count is not the published one`.

### Task 2: Say what is checked

```yaml-task
id: 2
description: Correct what the README, CLAUDE.md and the self_check comment say about theta and describe the count check (docs and comments only, no behaviour change).
role: executor
model: sonnet
tdd: not-applicable
requirements: [R6, R7]
acceptance:
  - cmd: '! command grep -rnE "theta error is invisible|θ error is invisible" zeta/README.md zeta/zeta-rs/CLAUDE.md zeta/zeta-rs/src'
    exit_code: 0
  - cmd: 'command grep -q "A072080" zeta/README.md && command grep -q "PUBLISHED_COUNTS" zeta/zeta-rs/CLAUDE.md && ! command grep -q "zeta self-check shares theta" docs/superpowers/README.md'
    exit_code: 0
  - cmd: '. /home/bruce/git-repos/personal/math/.venv/bin/activate && python3 -m unittest tests.test_project_readmes && make -C zeta/zeta-rs lint'
    exit_code: 0
max_retries: 3
files_touched:
  - zeta/README.md
  - zeta/zeta-rs/CLAUDE.md
  - zeta/zeta-rs/src/zfun.rs
  - docs/superpowers/README.md
depends_on: [1]
```

**Files:** `zeta/README.md` (step 1 of "How it works", the step after verification, the exit-code row for 6, the Self-check bullet near line 265); `zeta/zeta-rs/CLAUDE.md` (the `main.rs` and `zfun.rs` lines, the exit-code line); `zeta/zeta-rs/src/zfun.rs` (doc comment of `self_check`); `docs/superpowers/README.md` (Backlog).

- [x] Self-check, in all three places: it sees a theta error in [200, 300] in two ways. The imaginary part of e^(iθ)ζ must contain 0, and ζ there does not use θ; and an error of π separates the two enclosures. It does not see a multiple of 2π, or an error outside that range.
- [x] Count check, in the README and `CLAUDE.md`: after verification the count must equal the published one (OEIS A072080), else `internal error` and exit 6, with nothing refined or saved. It can only withdraw a claim: no zero is found, counted or certified with it. Because the match is enforced, it is not separate evidence that the program is right. It does not catch a fault that leaves the count right.
- [x] Add "a count that differs from the published one" to what exit 6 means in both exit-code texts.
- [x] Backlog: remove the row "zeta self-check shares theta". Add `| zeta results page: say the count match is enforced | With the first published run made by a zeta that refuses a count other than the published one, scripts/zeta_results.py's "equal" is no longer evidence for that run. Say so on the page when it is added. Spec specs/2026-12-25-zeta-theta-check-design.md. |`.
- [x] Commit: `docs(zeta): say what the self-check and the count check catch`.
