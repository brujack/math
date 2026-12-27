# ADR-0046: Shard the Rust mutation runs

**Date:** 2026-11-24
**Status:** Accepted (amended 2026-12-27)

## Context

Both Rust mutation runs gave one crate one job. The monthly sweep (`mutation-testing.yml`) ran every mutant of a crate in a single 60-minute job. The per-PR job `mutation-rs` (`mutation-pr.yml`) ran all changed crates' changed-line mutants, then the amicable-rs canary, then the Python baselines, serially in one 60-minute job. A crate with many mutants cannot finish inside the job limit: descartes has 831 mutants on master, zeta has 432 (748 with math#246), and a large diff does the same to the PR gate. A fixed `--timeout` was removed in #95 because it capped the baseline and tested zero mutants, so the fix has to be fewer mutants per job, not a shorter clock.

Spec: `docs/superpowers/specs/2026-11-23-shard-rust-mutation-design.md`. Plan: `docs/superpowers/plans/2026-11-24-shard-rust-mutation.md`.

## Decision

1. **Shard size.** `B = 75` mutants per shard. A crate with K mutants gets `n = max(1, ceil(K/75))` shards and no per-crate cap. Assignment is round-robin (`--sharding round-robin`), so shard k (0-based, as `MUTANT_SHARD`) holds `ceil((K-k)/n)` mutants. The whole plan is red past 256 emitted units, fault units included (the GitHub matrix limit; R3 amendment).
2. **Planner.** `scripts/mutation-rs-plan.sh (<base-ref> | --whole) <crate-dir>...` lists mutants with cargo-mutants and prints a JSON array of `{crate, slug, k, n, count}` units, `[]` when none. A base ref counts changed-line mutants (`--in-diff`); `--whole` counts every mutant for the sweep.
3. **PR job graph.** `mutation-rs-plan` (`timeout-minutes: 30`) runs `mutation-pr-detect.sh` and the planner and writes `units=[]` when no crate changed. `mutation-rs` (`if: needs.mutation-rs-plan.outputs.units != '[]'`, `fail-fast: false`, `timeout-minutes: 60`) is a matrix over the units, one job per shard, each running `scripts/mutation-pr-run.sh "origin/${GITHUB_BASE_REF}" --shard "${K}/${N}" --expect "${COUNT}" "${CRATE}"`. `mutation-rs-canary` (`if: needs.mutation-rs-plan.outputs.rs_canary == 'true'`) plans its own diff of the amicable canary line and runs its shard with `--min-caught 1`. `mutation-py-baseline` (`needs: mutation-py-plan`, `if: needs.mutation-py-plan.outputs.has_py == 'true'`, `timeout-minutes: 30`) runs the Python baseline once, and `mutation-py-plan` gains outputs `has_py` and `py_dirs`. The aggregator `mutation-pr` keeps the required-check name and `if: always()`, needs every Python and Rust job (`mutation-py-plan`, `mutation-py`, `mutation-py-canary`, `mutation-py-baseline`, `mutation-rs-plan`, `mutation-rs`, `mutation-rs-canary`), and is red on any `failure` or `cancelled`; a `skipped` job is green only when its plan had no work (`units` is `[]`, `rs_canary` or `has_py` is not `true`). Sharded `mutation-pr-run.sh` takes exactly one crate (R4 amendment).
4. **Sweep job graph.** `mutation-testing.yml` `setup` runs `mutation-rs-plan.sh --whole`; `mutants` is a matrix with one job per shard (`fail-fast: false`); `notify` needs both and keeps its label and full-sweep rules. A crate whose listing faults becomes a fault unit (slug `<name>-plan`, field `fault`) whose leg prints `red: <slug> - plan fault: <cause>`, so the other crates are still tested and `notify` names the fault; it is never a `setup` failure. `setup` exits 1 only on an unknown `crate` input, an empty crate list, a non-zero planner exit, or a plan with no unit (R8 amendment).
5. **Post-run count check.** `--expect <count>` (via `scripts/mutation-shard-count.sh <outcomes.json> <label> <count>`) compares the mutants the shard actually tested with the planned count. A mismatch is red and the classifier does not run, so a shard that tested nothing or the wrong set cannot pass. An empty shard lists `[]` and writes no `outcomes.json`.
6. **No `--min-caught` on PR shards.** PR shards classify with limit 0 and no `--min-caught`: a diff whose mutants all time out must stay green (timeouts are green beside a catch only in the sweep). `--expect` is the guard against a shard that tested nothing. Only the canary keeps `--min-caught 1`.
7. **Cost driver.** cargo-mutants runs the crate's test suite once per mutant and times a mutant out at 5x the baseline test time (minimum 30 s), so per-mutant cost follows the baseline test time, not the mutant count. B = 75 is tuned to a baseline of about 15 s. Separately, the unmutated baseline build and test are paid once per shard, so more shards add fixed cost. Above about 42 s per mutant a 75-mutant shard reaches 60 minutes; B is lowered before merge if a measured shard passes about 50 minutes.

## Measurements

Population is stated per row; estimates are labelled.

cargo-mutants 27.1.0 lists zeta's 339 PR-3 diff mutants in 0.23 s, so planning is cheap. 339 mutants split 68/68/68/68/67 over 5 shards. zeta whole-crate (432 mutants on master) split over 10 shards gives 44, 44, 43 x 8, and their union equals the unsharded list. A shard that selects nothing lists `[]` and writes no `outcomes.json`.

| Population | Mutants | Baseline test | s per mutant | Source |
|---|---|---|---|---|
| 11 crates, full sweep, run 42328612206 (sha 9313b1a) | 20-166 each, 947 total | not recorded | 1.5-5.0, mean 2.9 | `Run mutants` step timestamps; counts from `cargo mutants --list --json` on that sha |
| zeta-rs, earlier PR runs 45126222244 and 45232851299 | 309 and 132 | 2 s | 3.3 and 2.7 | `N mutants tested in Mm` and `Unmutated baseline` log lines |
| zeta-rs PR 3 diff, CI, run 45309470730 | 339 listed | not printed (cancelled) | more than 20.8 | step ran 117.6 min and was cancelled |
| zeta-rs earlier PR 3 diff, `claude`, 4 CPUs | 313 with outcomes | 12.1 s (`cargo test -- --skip e2e_`) | 14.5 | 4553 s; 234 caught, 55 unviable, 24 timeouts at about 61 s, 0 missed |

- PR 3 raised zeta's unit-suite time about 6x (2 s to 12-15 s; CI nextest ran all 400 tests in 15.1 s, run 45309470687). The descartes-rs suite takes about 3 s on 4 CPUs.
- The measured CI lower bound for the zeta PR 3 diff is more than 20.8 s per mutant (run 45309470730, cancelled job). 30 s per mutant is an estimate, not a measurement; the local row is an earlier state of the branch (313 of the final 339 mutants).
- A cold zeta `cargo build --tests` takes 108.6 s on 4 CPUs.
- Plan on master at the branch base (`mutation-rs-plan.sh --whole`, all 13 crates, measured): 2221 mutants, 37 shards. With math#246's zeta (748 mutants) the spec counted 2537 mutants and 41 shards at 26dde61.

Pending results, one row per crate for V1 (the sweep, shard counts from the 37-shard plan) and one for V2:

| run | crate | shards | mutants per shard | baseline test time | longest shard | source |
|---|---|---|---|---|---|---|
| V1 (sweep) | amicable-rs | 1 | 20 | 0.7 s | 1.4 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | collatz-rs | 1 | 44 | 0.2 s | 2.0 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | descartes-rs | 12 | 70×3, 69×9 | 1.8–3.5 s | 7.4 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | e-rs | 2 | 68×2 | 8.7 s | 5.7 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | factorial-rs | 1 | 64 | 0.2 s | 3.2 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | fib-rs | 1 | 41 | 0.2 s | 1.7 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | goldbach-rs | 2 | 44, 43 | 0.2–0.7 s | 2.2 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | perfect-numbers-rs | 2 | 45, 44 | 0.6 s | 2.1 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | pi-rs | 3 | 56, 55, 55 | 4.5–6.1 s | 2.9 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | prime-rs | 3 | 53, 53, 52 | 1.0–2.4 s | 3.2 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | sq-rs | 1 | 32 | 0.9 s | 2.3 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | twin-primes-rs | 2 | 61, 60 | 0.5–0.6 s | 2.7 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V1 (sweep) | zeta-rs | 6 | 72×6 | 2.5–3.5 s | 6.1 min | run 45479226540 (branch, cargo-mutants 27.1.0) |
| V2 (math#246) | zeta-rs | 5 | 68×4, 67 | 15–23 s | 33.8 min | run 45485279204 (math#246 at de9d972) |

V1 (2026-11-24, run 45479226540, master's 13 crates at the branch): all 37 shard jobs green, longest 7.4 min (descartes-rs), so B = 75 stands for the sweep. From the downloaded `mutants-output-<slug>` artifacts, each crate's shard `total_mutants` sum to its K and its shards' mutant names are disjoint; 0 missed. Baseline test time is the per-shard Test phase of the Baseline scenario in `outcomes.json`. This zeta-rs is master's (432 mutants, 2.5–3.5 s suite); math#246's zeta (12–15 s suite) is V2.

V2 (2026-11-24, run 45485279204, math#246's 339 changed-line zeta mutants): all 5 shards finished under 60 minutes, longest 33.8 min (zeta-rs-1, about 29.6 s per mutant with a 15–23 s CI baseline test), so a full 75-mutant shard projects to about 37 min and B = 75 stands for the PR gate too. The run was red on one genuinely missed mutant (`turing.rs` `next_good`, `+` to `*` in the search bound), which math#246 then killed with a test; the gate worked as designed.

Rule: a shard past about 50 minutes lowers B before merge.

## Amendment (2026-12-27): B = 40

`B` is now 40 mutants per shard, so decision 1 gives `n = max(1, ceil(K/40))` shards. The per-mutant times in decision 7 and the measurements above are for 75 and stay as they were written.

By the rule above, B was due to be lowered. The slowest zeta-rs shard took 55 minutes on math#342, 50 on math#357 and 54 on math#369, against the 60-minute limit. On math#369:

- The baseline test took 31 to 60 s, depending on the runner GitHub gave the job, and the 16 shards took 25 to 54 minutes.
- The slowest shard spent 40.6 minutes in tests, 4.9 in builds and 10 of the test minutes in two timeouts (304 s each).

At 40, zeta-rs (1,194 mutants) gets 30 shards. The slowest shard of math#369 scales to about 30 minutes. Measured at 40 before the merge (run 52142515293): all 30 shards green, the slowest 34.2 minutes, the whole run 36. All 15 crates together get 118 shards instead of 66, inside the 256 limit. GitHub ran up to 40 jobs at once on this repository (math#367), so the extra shards shorten the wait.

Rejected: building the tests with `opt-level = 1`. On the five zeta-rs mutants tested both ways it cut the test time per mutant from about 15 to 6 s but raised the rebuild from about 1 to 7 s, so a mutant took 13 s instead of 16. That is too small a gain to fix the limit. A sample of 8 clique-rs mutants took longer, not shorter (105 s instead of 75), and one caught collatz-rs mutant became a timeout.

## Consequences

- At B = 40 a Rust mutation job reaches the 60-minute limit when the average time per mutant is about 85 s, allowing 3 to 4 minutes for setup and the baseline. At the original B = 75 that was about 45 s, and math#369's slowest shard averaged 44 s.
- Total CI minutes rise by the baseline cost of every extra shard; wall time falls because shards run in parallel.
- The matrix limit of 256 bounds the plan; a plan past it is red rather than silently truncated.
- Every shard is checked against its planned count, so a plan that disagrees with the runner (different list, different diff) goes red instead of passing on a subset.

## Related

- ADR-0042: Rust sweep holds zero missed
- ADR-0043: mutation runs disable core dumps
- ADR-0044: per-PR Python mutation gate (aggregator and plan-job pattern)
- #95: fixed `--timeout` removed
- Spec `docs/superpowers/specs/2026-11-23-shard-rust-mutation-design.md`; plan `docs/superpowers/plans/2026-11-24-shard-rust-mutation.md`
