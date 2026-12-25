# zeta: check the Gram points a "verified" rests on

- **Date:** 2026-12-25
- **Scope:** `zeta/zeta-rs/src/boundary.rs`, `turing.rs`, `zfun.rs`, `theta.rs` (visibility only), the wording that describes the self-check, and the Backlog row "zeta self-check shares theta"

## Problem

`RH verified: all K` rests on three facts:

1. K sign changes of Z were found at certified heights, so at least K zeros exist.
2. Turing's method shows that at most M + 1 zeros lie below the Gram point g_M. It reads the labels of g_M and of the Gram points after it.
3. g_M is not below T.

A sign change cannot be invented by a wrong label, so the count can only come out too low. If a label or the end point is wrong, facts 2 and 3 are about the wrong height, zeros are missed, and the program still prints `RH verified` and exits 0. Nothing at run time checks either fact.

Measured 2026-12-25 on a scratch copy with one injected fault at a time. The correct counts are 649 at N = 3 and 10142 at N = 4.

| Injected fault | N | Printed, with exit 0 |
| --- | --- | --- |
| theta too low by 2 pi, everywhere or above 301 | 3 | `all 647` |
| theta too low by 2 pi above 9990 | 4 | `all 10140` |
| theta too low by 2 pi only within 0.1 of T | 3 | `all 647` |
| each Gram point is really the one two places on, from g_200 | 3 | `all 647` |
| the same, from g_10100 | 4 | `all 10140` |
| M three places too low | 3 | `all 646` |
| M ten places too low | 3 | `all 639` |

The program is correct today, and no published result is affected. The existing tests catch some of these faults and not others: with theta low by 2 pi from 9990 up, or Gram points two places off from g_10100 up, every `theta.rs` test passes, because the highest height they compare with mpmath is about 1421.

The Backlog row that started this says something else, and it is mostly wrong. It says a theta error is invisible to the self-check because both of its paths share theta. `hardy_z` stops the run when the imaginary part of e^(i theta) zeta(1/2 + it) excludes 0, and that zeta never reads theta. Injected errors of 1e-15 to 0.1, and of pi, all fail the self-check with exit 5. Only a multiple of 2 pi passes it.

## Design

Two checks, each at the one place where the fact enters.

**A. A Gram point is where its label says.** `certify_boundary(n)` is the only production source of Gram points. After `gram_bracket` returns (lo, hi), it requires

|asymptotic_theta(lo) - n pi| <= 1e-4

and otherwise returns a fault that names n and lo. `asymptotic_theta` is the f64 expansion (t/2) ln(t / 2 pi) - t/2 - pi/8 + 1/(48 t) + 7/(5760 t^3) + 31/(80640 t^5). It shares no code with the certified theta: no complex logarithm, no recurrence, no Bernoulli table, no interval arithmetic. It already seeds the Gram-point search. That does not weaken the check, because the search ends where the certified theta crosses n pi, and the check then asks the expansion about that height.

Consecutive Gram points differ by pi in theta, so a wrong label is wrong by at least 3.14. The expansion was within 2.2e-9 of theta from 2 pi to 14 and 1.6e-5 at 1e10, the largest height Z accepts; at the CLI's largest height, 1e7, it was within 2.2e-8.

**B. The end point reaches T.** `choose_m` requires that the upper end of g_M's bracket is not below T, and otherwise returns an internal fault. This is an exact comparison of two f64 values. The upper end is the right one, because T may lie inside the bracket.

Both faults leave through the existing paths and end in exit 6 with `internal error: ...`. No verdict is printed.

With both checks in the scratch copy, every row of the table above exits 6. So do theta too high by 2 pi, and an error of 1 above 301, which ran for more than 100 s without a result before. All 494 existing tests pass. At N = 5, three runs each: 7.35, 7.48 and 7.58 s without, 7.49, 7.49 and 7.58 s with.

## What this does not do

- A theta error confined to a narrow window can leave the search with no certified bracket. The run then says `RH NOT verified ... has no certified bracket` with exit 3, as today. It names the Gram point but not theta. It makes no false claim.
- It does not check theta between Gram points. Z depends on theta there only through e^(i theta), which a multiple of 2 pi leaves alone. Errors of 1e-9 to 1e-3 above 301 left the counts right.
- It does not detect the same mistake made in both theta and the expansion.
- A sign of Z that is wrong at a certified height is out of scope. The enclosures and the self-check cover it.

## Rejected alternatives

- **Compare theta with the expansion inside `ThetaContext::theta`** (the first version of this spec). It misses wrong labels and a low M, and its error is swallowed on the way out of `gram_bracket`, so the run reports exit 3 without naming theta.
- **Only a test that compares theta with the expansion up to 1e7.** It needs no production code and catches a theta error, but not a wrong label or a low M, and not an error between its sample heights.
- **Compare K with the expansion's estimate of N(T).** The true count differs from it by S(T), which reaches beyond 2 at these heights, so it cannot tell a miss of 2 from a normal value.
- **A second certified theta.** It would be about as much code as theta itself and would catch only errors that change no verdict.

## Requirements

- **R1.** `certify_boundary(n)` returns `Err` with a new `ZFault` variant holding n and lo when `gram_bracket(n)` gives (lo, hi) and `|asymptotic_theta(lo) - n pi| > 1e-4`.
- **R2.** The `ZFault` variant of R1 displays `Gram point g_<n> was placed at t = <lo>, where theta is not <n> pi`.
- **R3.** `choose_m` returns `Err` with a new `InternalFault` variant holding M, the upper end of g_M's bracket and T when that upper end is below T.
- **R4.** The `InternalFault` variant of R3 displays `Turing's end point g_<M> ends at <hi>, below T = <T>`.
- **R5.** Both faults end the run with exit 6 and print no verdict line and write no table.
- **R6.** Each comparison is a function of its own, taking numbers, so a test can give it wrong ones. Tests cover: R1 with the height of g_(n-2), g_(n+2) and g_(n+1), just inside and just outside 1e-4 on each side, and n = -1; R3 with the upper end one f64 below T, equal to T and one f64 above T.
- **R7.** A test compares `theta` with `asymptotic_theta` at heights spaced by at most 1 % from 2 pi to 1e7 and requires a difference of at most 1e-6.
- **R8.** `zeta/README.md`, the doc comment of `self_check` in `zfun.rs` and `zeta/zeta-rs/CLAUDE.md` say which theta errors the self-check catches and what the two checks add; no text says that a theta error is invisible.
- **R9.** The Backlog row "zeta self-check shares theta" is removed.
- **V1.** On a scratch copy of the finished code, each row of the Problem table, injected on its own, exits 6 and prints no `RH verified`; with no fault injected the same copy prints 649 at N = 3 and 10142 at N = 4.
- **V2.** N = 6 gives 1747146 zeros and a byte-identical table before and after, on the same machine.
- **V3.** `mutation-rs` reports at least one caught and no missed mutant for `zeta-rs`.
- **N1.** No change to any printed line, exit code or file of a run without a fault.
- **N2.** No new dependency.
- **N3.** No change to how theta, a Gram bracket or M is computed.

## Multi-Lens Review

### Round 1 (reviewed at `806a9592c9e4f0f4869f40bc9d7164857565890c`, the first version)

- **Goal-fit.** Worth building, but the claim that the error always surfaces as exit 5 or 6 was false, one verification case could not fail, and a test-only sweep was missing from the alternatives.
- **Ergonomics.** `gram_bracket` swallows theta errors, so the check could fire and the run still end in exit 3 without naming theta.
- **Risk.** The same swallow path. A Gram point two places off gives the same false count and the check would not see it.

All of these are answered by moving the check to `certify_boundary`, adding check B and R7, and rewriting V1. The low M was found while testing that move.

### Round 2

(pending)
