# zeta: never print "verified" with a wrong count

- **Date:** 2026-12-25
- **Approved:** 2026-12-25
- **Scope:** `zeta/zeta-rs/src/main.rs`, one root test, the wording that describes the self-check, and the Backlog row "zeta self-check shares theta"

## Problem

`RH verified: all K nontrivial zeros` can be false after a single programming fault, with exit 0. The program requires the zeros it finds to match the number Turing's method allows, but one fault can lower both by the same amount.

Measured 2026-12-25 on a scratch copy with one injected fault at a time. The correct counts are 649 at N = 3 and 10142 at N = 4.

| Injected fault | N | Printed, with exit 0 |
| --- | --- | --- |
| theta too low by 2 pi, everywhere or above 301 | 3 | `all 647` |
| theta too low by 2 pi above 9990 | 4 | `all 10140` |
| Gram points two places off, from g_200 | 3 | `all 647` |
| Gram points two places off, from g_10100 | 4 | `all 10140` |
| end point M chosen ten places too low | 3 | `all 639` |
| M's label four too low, its height right | 4 | `all 10140` |
| Turing's method given 0.99 T | 3 | `all 641` |
| the whole run given 0.99 T | 4 | `all 10025` |
| one zero dropped from the result | 4 | `all 10141` |

The program is correct today, and no published result is affected: the recorded runs at N = 5, 6 and 7 have the published counts. The existing tests catch several of these faults, but not all. With theta low by 2 pi from 9990 up, or Gram points two places off from g_10100 up, every `theta.rs` test passes.

The Backlog row that started this blames the self-check for not seeing theta errors. That is mostly wrong. Two parts of the self-check see them. `hardy_z` stops the run when the imaginary part of e^(i theta) zeta(1/2 + it) excludes 0, and that zeta never reads theta: errors of 1e-15 to 0.1, injected at every height, fail there. An error of pi leaves the imaginary part at 0, but then the Riemann-Siegel and Euler-Maclaurin enclosures no longer meet. Both end in exit 5. A multiple of 2 pi passes it, and so does any error that starts outside the self-check's range, [200, 300].

## Design

The CLI accepts six sizes, N = 2 to 7, and the number of zeros up to 10^N is published for each (OEIS A072080): 29, 649, 10142, 138069, 1747146, 21136125.

When `verify` returns `Verified`, the program compares the count with the published one. If they differ, it prints

    internal error: found 647 zeros up to 1000, but the published count is 649 (OEIS A072080)

to stderr and exits 6. It does so before refinement and before the table is written, so the run prints no verdict line and writes no table. A table left by an earlier run stays as it was.

The check only takes a claim away. The published count is never used to find, count or certify a zero, and a run that agrees prints what it prints today. What changes is the meaning of agreement: from now on every printed count matches the published one because the program insists on it, so the match is no longer separate evidence that the program is right.

With the check in the scratch copy, 33 fault cases gave no false `RH verified`; without it, 22 did. All 494 existing tests pass. The cost is one integer comparison per run.

## What this does not do

- It does not say which part is broken, only that one is.
- It speaks at the end of a run, so at N = 7 the time is lost. It fires only when the program has a bug.
- It does not cover a right count reached by a broken proof. Two cases are known. Turing's method can use too few blocks. And with theta too high by pi only on [7000.3, 7002.9] at N = 4, Z changes sign where it has no zero, the run prints the correct 10142, and its table holds two brackets without a zero. All existing tests pass under that fault.
- It does not touch the results page. `scripts/zeta_results.py` prints `equal` or `differs` for each run against the published count. The runs published today were made without the check, so `equal` is evidence for them. For a run made with it, `differs` can no longer occur, and the page has to say so when such a run is first added (Backlog).
- It does not cover library callers of `verify` at other heights. There are none outside the tests.

## Rejected alternatives

- **Compare theta with its asymptotic expansion** (the first version of this spec). It misses wrong labels and a low end point, and its error was swallowed on the way out of `gram_bracket`.
- **Check each Gram point's label and that the end point reaches T** (the second version). Two checks instead of one. Four further single faults got past them, each needing another check.
- **Only more tests.** They cover the heights and faults someone thought of. The count covers the run that was made.
- **Compare with an estimate of N(T).** The true count differs from it by S(T), which jumps by 1 at every zero, so it cannot see a miss of 1.

## Requirements

- **R1.** When `verify` returns `Verified` at size N with a count that differs from the published count for N, the run writes `internal error: found <count> zeros up to <10^N>, but the published count is <published> (OEIS A072080)` to stderr and exits 6.
- **R2.** In that case the run prints nothing on stdout after the prompt for N, if there was one, does no refinement, writes no table, and leaves an earlier run's table unchanged and no temporary file.
- **R3.** The published counts are 29, 649, 10142, 138069, 1747146 and 21136125 for N = 2 to 7, in one constant in `main.rs` with one entry for each accepted N. The run takes the whole table through a field of `Env` that cannot be absent, and `run` passes the constant.
- **R4.** A Rust test runs the program at N = 2 with an injected published count one above and one below 29 and asserts R1 and R2, and with 29 asserts exit 0. With `--refine` and a Z that faults at the first refinement call, the wrong count still gives the message of R1. The tests fail if the comparison is removed, moved after refinement, or given a wrong entry for N = 2 by `run`.
- **R5.** A root Python test asserts that the constant in `main.rs` equals `PUBLISHED_COUNTS` in `scripts/zeta_results.py`.
- **R6.** `zeta/README.md` and `zeta/zeta-rs/CLAUDE.md` describe the check and that it can only withdraw a claim, add it to what exit 6 means, and say that a printed count's agreement with the published one is enforced and is not separate evidence. They and the doc comment of `self_check` in `zfun.rs` say which theta errors the self-check catches and by which of its two parts; no text says that a theta error is invisible.
- **R7.** The Backlog row "zeta self-check shares theta" is removed, and a row is added for the note the results page needs with the first run made with the check.
- **V1.** On a scratch copy of the finished code, each row of the Problem table, injected on its own, exits 6 and prints no `RH verified`; with no fault injected the same copy prints 29, 649 and 10142 at N = 2, 3 and 4.
- **V2.** N = 6 gives 1747146 zeros and a byte-identical table before and after, on the same machine.
- **V3.** `mutation-rs` reports at least one caught and no missed mutant for `zeta-rs`.
- **N1.** No change to any printed line, exit code or file of a run whose count is right.
- **N2.** No new dependency.
- **N3.** No change outside `main.rs` to any Rust code, comments excepted.
- **N4.** The published count is not used anywhere except in this comparison.

## Multi-Lens Review

### Round 1 (reviewed at `806a9592c9e4f0f4869f40bc9d7164857565890c`, the first version)

- **Goal-fit.** Worth building, but the claim that the error always surfaces as exit 5 or 6 was false, one verification case could not fail, and a test-only sweep was missing from the alternatives.
- **Ergonomics.** `gram_bracket` swallows theta errors, so the check could fire and the run still end in exit 3 without naming theta.
- **Risk.** The same swallow path. A Gram point two places off gives the same false count and the check would not see it.

All of these are answered by moving the check to `certify_boundary`, adding check B and R7, and rewriting V1. The low M was found while testing that move.

### Round 2 (reviewed at `3f62fb630bbb918816673d0ef4f6de5c0eb2eb56`, the second version)

- **Goal-fit.** The claim that a verdict rests on three facts was false: assigning zeros to the wrong side of T gives a false count too. Proposed comparing the count with the published one.
- **Ergonomics.** No required test failed if the two checks were never called, and one message stated a disagreement as a fact.
- **Risk.** With both checks in place, four further single faults still printed a false count.

Answered by replacing both checks with the count comparison, and by R4, which tests the call and not only the comparison.

### Round 3 (reviewed at `a89553bec1c3ee846cca0a25bd07b8e3f861b3cb`, this version)

- **Goal-fit.** Worth building, no simpler path. A matching count stops being separate evidence, and the text said otherwise. Answered in Design and R6.
- **Ergonomics.** R4 could pass while `run` never made the comparison, nothing tested that it comes before refinement, and "neither the table is left" was wrong after an earlier run. Answered in R2, R3 and R4.
- **Risk.** All six counts confirmed with mpmath, and `<` against `<=` makes no difference at these heights. The text denied that a false claim can survive with the right count; an injected fault shows one. Answered in Problem and "What this does not do".

Every assumption the lenses named was settled by a measurement or is now listed as a limit.

## External Review

### Round 1 (reviewed at `a8597ee2ae31a9e6e40d4c4032f295664530af65`)

Report: [round1.md](2026-12-25-zeta-theta-check-design.external-review/round1.md)

#### Author response

| finding | disposition | evidence | reviewer verdict | operator (Step 9) |
| ------- | ----------- | -------- | ---------------- | ----------------- |
| F1.1 | Fixed | Named under "What this does not do"; R7 adds a Backlog row for the results page | unjudged | approved 2026-12-25 ("Approved") |
| F1.2 | Fixed | Problem names both parts of the self-check; R6 requires the texts to do so | unjudged | approved 2026-12-25 ("Approved") |

Stopped: reviewer recommended stopping in round 1

## Spec alignment (2026-12-26)

- spec: docs/superpowers/specs/2026-12-25-zeta-theta-check-design.md
- anchor: ba67fd6c19243bfc8f7204c1eacd2fc848d6882f
- in scope: R1, R2, R3, R4, R5, R6, R7
- out of scope: none

### Findings

| ID | Reviewer | Verdict | Reason | Amendment |
| --- | --- | --- | --- | --- |

### Reviewed

- none

### Verifications

- V1: 2026-12-25, copy of the finished code: every Problem row exits 6, prints no `RH verified` and leaves no table; with no fault 29, 649 and 10142 at N = 2, 3 and 4.
- V2: 2026-12-25 on claude: 1747146 zeros before (137.5 s) and after (143.5 s, other work running), table and output identical apart from the time.
- V3: Runs in CI on the pull request (`mutation-rs`), which must pass before merge.
