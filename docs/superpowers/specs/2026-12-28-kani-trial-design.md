# Kani trial: does a model checker find what tests miss?

- **Date:** 2026-12-28
- **Status:** Retired on 2026-12-28 before any work started: the operator chose a cheap extra test instead ([ADR-0063](../../adr/0063-large-start-tests-instead-of-kani.md))
- **Kind:** throwaway experiment. No Kani code, crate or CI job is merged.

## Problem

Two Backlog rows propose Kani, a bounded model checker for Rust. Their reason: index, offset and
overflow bugs in the pure-integer crates "are only sampled by tests". The history supports it in
part:

- **A bug that tests missed:** `collatz-rs` computed 3n + 1 in a `u64` that wrapped silently above
  2^64. Start 12327829503 gave 576 steps, not 543. It could be reached only from N = 11, which
  needs a 400 GB table, and was fixed on 2026-12-23 (#316). Boundary tests now catch it.
- **A bug that tests caught:** `2ed9bed` corrected an off-by-one in the sieve's count of odd
  numbers. Three tests had failed.
- **Against it:** no past bug is known that only a model checker could have found, and for small
  sizes a plain test over every combination proves the same thing.

Population: `git log -i --grep='overflow|off-by-one|out of bounds|index|wrap'` over the 93 commits
that touch `*-rs/src/*`, read by title, and these two read in full. A bug whose message uses other
words is not counted.

So the question is narrow: **does Kani catch a bug that a user could hit and that neither today's
tests nor a cheap extra test catches?**

Rejected before: Verus (2026-11-13, in the Backlog row), for its annotation cost.

## Code under trial

`sieve_segment(lo, limit, small_primes, seg)` in `prime/prime-rs/src/lib.rs`: offset and bitmap
arithmetic, called with numbers up to 10^18. `twin-primes` has the same function apart from an
assertion message. The crate's direct tests of it use `limit` up to 200.

It is the best candidate in the six crates of the Backlog row. `collatz_next` in `collatz-rs` is
used for the control only: it is one line of checked arithmetic with tests at its boundary.

**What the programs pass:** `seg` = 2^19; `lo` odd; `lo <= limit <= size <= 10^18`; `small_primes`
all primes up to floor(sqrt(size)) + 1, which is below `lo`. **The right result** is every odd number
from `lo` to min(`lo` + `seg` - 1, `limit`) that no listed prime divides. A check may use a smaller
even `seg` and a shorter list of primes, because the right result is defined for them too.

## Contenders

| Name | What it is | Limits |
|---|---|---|
| Today | the crate's own `cargo test`, unchanged | as today |
| Extra test | every combination of small `lo`, `limit` and `seg`; 20 hand-picked large cases; then seeded random inputs up to 10^18 | 60 s in all, debug build, fixed seed and case count |
| Kani | harness S: small inputs, exact result. Harness L: `lo` anywhere up to 10^18, a small `seg`, three fixed primes, exact result | 10 minutes and 16 GB for each harness |

The main session writes the extra test and the harnesses, with the same care.

**Caught by a test** means a failed test. **Caught by Kani** means a failed check, other than an
unwinding assertion, whose example gives a wrong result or a panic when the code is run on it. A
timeout, a memory limit or a tool error is *not caught* and is recorded as such. A patch that one
harness catches is caught, even if the other harness does not finish.

## Stage 1: can Kani do this at all?

1. Install Kani 0.69.0 with `CARGO_HOME`, `RUSTUP_HOME` and `KANI_HOME` under
   `/var/tmp/kani-trial`, and copy the crates there. The install and `cargo fetch` need the network
   and run directly. Everything else runs as
   `~/.claude/scripts/agent-box --rw /var/tmp/kani-trial --memory 16G bash -c '...'`.
2. Write harness L and run it on the unchanged code, with `seg` >= 32 and the primes 3, 5 and 7. A
   `kani::cover` on the line that marks a composite must be satisfied.
3. **Stop here** if it does not finish within the limits: the verdict is "not worth it", because Kani
   then reaches only the sizes that a plain test covers completely.
4. Write harness S and the extra test. Run all three contenders on the unchanged code.
5. **Control.** Put the two past bugs back into today's code: the odd-number count of `2ed9bed`, and
   `collatz_next` with wrapping arithmetic inside `Some(...)`. Kani and the extra test must each
   catch both; one more harness and one more test over `collatz_next` exist for this. Kani must
   report the expected number of harnesses, and `cargo test` the expected number of tests. If a
   contender misses a bug or runs nothing, its checks are repaired once and the control is repeated.
   If it fails again, the trial is **void**: no verdict, and the operator decides.
6. Record the sha256 of the checks. They do not change after this.

## Stage 2: planted bugs

7. A fresh agent plants 12 bugs in `sieve_segment`, each one patch. It gets the function and what the
   programs pass. It is not told how the bugs will be looked for.
   - Each is a slip that a programmer could make: a wrong operator, bound, constant, offset, type
     width or order. A new condition on an input value is not allowed.
   - At least 3 give a right result for every `lo` below 2^32.
   - Each comes with a *witness*: an input that a program passes, for which the result is wrong or
     the code panics.
8. The main session runs each witness with and without its patch. A patch that does not compile, or
   whose witness gives the right result, goes back for a replacement.
9. Run each contender on each patch.

## Verdict

The first rule that applies decides.

1. **Void:** the control failed twice.
2. **Worth a pilot:** Kani found a bug in the unchanged code for an input that a program passes, and
   Today and the extra test did not.
3. **Not worth it:** harness L did not finish in step 3; or Kani reports a failure on the unchanged
   code whose example gives the right result when run, and it is still there after step 5.
4. **Worth a pilot:** Kani caught at least 2 of the 12 planted bugs that Today and the extra test
   both missed.
5. **Not worth it:** everything else.

A pilot is not part of this work. It would need its own design, with a CI job, a pinned version and
an answer to the rule that all crates are treated alike.

## What stays in the repo

- `docs/adr/0063-kani-trial.md`, one page: the verdict and its rule, the table of results, and which
  crates were not tried. After "not worth it", a new proposal needs a new reason, such as a Kani
  version that finishes harness L.
- `docs/superpowers/evidence/kani-trial.md`: the source of the checks, the 12 patches with their
  witnesses, the exact commands and versions, so that the trial can be repeated.
- Backlog: both Kani rows go. "Worth a pilot" adds one row for the pilot, with the numbers. If the
  extra test catches a bug that Today misses, one row proposes adding it.
- A real bug in the unchanged code is reported to the operator at once and gets its own PR.

`/var/tmp/kani-trial` is deleted at the end.

## Limits of the result

- It is about one function. `amicable`, `goldbach` and `sq` are not tried, and neither are the
  parallel parts: Kani does not support threads.
- Twelve bugs planted by one agent are a small sample.
- The planter and the author of the checks are the same kind of model and may miss the same things.

## Requirements

- **R1.** `docs/adr/0063-kani-trial.md` states one of "worth a pilot", "not worth it" or "void", and
  the number of the rule in the spec's Verdict section that decided it.
- **R2.** The ADR gives, for the unchanged code and for each of the two control bugs, the result and
  time of each contender, and the time limit and memory limit used.
- **R3.** If stage 2 ran, the ADR has a table with 12 planted bugs that says for each one whether
  Today, the extra test and Kani caught it.
- **R4.** The ADR says that `amicable`, `goldbach`, `sq` and all parallel code were not tried.
- **R5.** `docs/superpowers/evidence/kani-trial.md` contains the source of every harness and extra
  test with its sha256, the Kani and Rust versions, the commands, and, if stage 2 ran, the 12
  patches with their witnesses.
- **R6.** `docs/superpowers/README.md` no longer has the rows "Kani bounded-model-checking trial on
  the six pure-integer crates" and "Kani formal verification".
- **R7.** `docs/adr/README.md` has a row for ADR-0063.
- **V1.** The sha256 of the checks after step 9 equal those of step 6.
- **V2.** Each witness gives a wrong result or a panic with its patch and the right result without it.
- **V3.** Kani reports a satisfied `cover` in harness L, and the number of harnesses and tests that
  ran is recorded and is not 0.
- **V4.** `~/.cargo`, `~/.rustup` and `~/.kani` have no new entries from the trial, and
  `/var/tmp/kani-trial` is gone at the end.
- **N1.** No file under any `*-rs/` directory, workflow, Makefile or template changes.
- **N2.** No Kani dependency, attribute or `cfg(kani)` code is merged outside `docs/`.

## Multi-Lens Review

Reviewed at commit: `894747e` (the first version of this spec). The body above is the revision that
answers it.

### Goal-Fit

Finding: The evidence covers two functions, but the change closes a row about six crates. There is no
early exit before the bugs are planted, and step 8 (past bugs) could not run as written.
Assumption: Kani finishes the `sieve_segment` harness with `lo` up to 10^18 in 10 minutes and 16 GB.
To settle it, run that harness first on the unchanged code, with a `kani::cover`.
Disposition:

### Ergonomics

Finding: The 12 patches would be thrown away, so nobody could read or repeat the result. The
`agent-box` command was missing. No step noticed a contender that checks nothing.
Assumption: the same as in Goal-Fit.
Disposition:

### Risk

Finding: One contrived bug, such as "wrong only for n = 2^40", could decide the verdict. An unwinding
failure counted as a catch. The 400 GB table that the past bug needs was not mentioned.
Assumption: the same as in Goal-Fit.
Disposition:

### Adversarial Spec Review (comparison/judge designs only)

Finding: As Risk; the extra test used 0.05 s of its 60 s; five outcomes could be read in two ways; and
no past bug is known that only Kani could have found.
Assumption: the same as in Goal-Fit.
Disposition:

## External Review

### Round 1 (reviewed at `fbc04324138e87eb44a89b60dcd3b821e0afdf3b`)

Report: [round1.md](2026-12-28-kani-trial-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Measured | Confirmed on the real `prime` crate: five planted large-number slips, 0 caught by the tests of `f8ac371`, 5 by a test with starts near 2^31, 2^32, 2^53 and 10^18 (0.02 s). This was a first version of the test; ADR-0063 lists the slips tried on the merged one. Stage 2 would have ended "not worth it" by construction. The operator retired the trial. | unjudged | |
| F1.2 | Not fixed | The trial was retired before the spec was changed for this. | unjudged | |
| F1.3 | Not fixed | The trial was retired before the spec was changed for this. | unjudged | |
| F1.4 | Not fixed | The trial was retired before the spec was changed for this. | unjudged | |
| F1.5 | Not fixed | The trial was retired before the spec was changed for this. | unjudged | |
| F1.6 | Not fixed | The trial was retired before the spec was changed for this. | unjudged | |
| F1.7 | Not fixed | The trial was retired before the spec was changed for this. | unjudged | |
| F1.8 | Not fixed | The lines stay empty: the operator retired the trial before Step 9, and only the operator fills them. | unjudged | |
| F1.9 | Not fixed | The trial was retired before the spec was changed for this. | unjudged | |

Stopped: halted: the operator retired the trial after round 1
