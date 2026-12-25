# zeta: check theta against its asymptotic expansion

- **Date:** 2026-12-25
- **Scope:** `zeta/zeta-rs/src/theta.rs`, the wording that describes the self-check, and the Backlog row "zeta self-check shares theta"

## Problem

`zeta` counts zeros with Turing's method, which reads theta(t) at Gram points. If theta is too low by exactly 2 pi, the program prints a false claim and exits 0.

Measured 2026-12-25 on a scratch copy whose `ThetaContext::theta` adds a chosen error, at N = 3 (T = 1000) and N = 4 (T = 10000):

| Error added to theta | N | Result |
| --- | --- | --- |
| none | 3 | `RH verified: all 649 nontrivial zeros`, exit 0 (correct) |
| 1e-15, 1e-12, 1e-9, 1e-6, 1e-3, 0.1 at every height | 3 | self-check fails, exit 5 |
| +pi, -pi at every height | 3 | self-check fails, exit 5 |
| +2 pi at every height | 3, 4 | not verified, exit 3 |
| **-2 pi at every height** | 3 | **`RH verified: all 647 nontrivial zeros`, exit 0** |
| **-2 pi above 301** | 3 | **`RH verified: all 647 nontrivial zeros`, exit 0** |
| **-2 pi above 9990** | 4 | **`RH verified: all 10140 nontrivial zeros`, exit 0; the count is 10142** |
| 1e-9, 1e-6, 1e-3 above 301 | 3, 4 | correct count, exit 0 |
| +1 above 301 | 3, 4 | no result within 100 s |

The Backlog row, `README.md` and a comment in `zfun.rs` say that a theta error is invisible to the self-check because both of its paths share theta. That is wrong for most errors. `hardy_z` stops the run when the imaginary part of e^(i theta) zeta(1/2 + it) excludes 0, and the Euler-Maclaurin zeta it uses never reads theta. A shift of pi changes the sign of the main sum but not of the C0 term, so the two enclosures separate. Only a multiple of 2 pi leaves both paths unchanged, and the self-check looks only at [200, 300].

Theta is correct today. Its tests compare it with mpmath values, so this error would have to be introduced later and pass those tests. No published result is affected.

## Design

`ThetaContext::theta` is the only place theta is computed; the one-shot `theta` function calls it. Before it returns, it compares its enclosure with `asymptotic_theta`, the f64 expansion that the Gram-point search already uses for its starting estimate:

theta(t) ~ (t/2) ln(t / 2 pi) - t/2 - pi/8 + 1/(48 t) + 7/(5760 t^3) + 31/(80640 t^5)

It shares no code with the enclosure: no complex logarithm, no recurrence, no Bernoulli table, no interval arithmetic.

- **When.** For t in [2 pi, 1e9]. Below 2 pi no zero exists and the expansion degrades. The program's largest height is 1e7 (N = 7), so the upper limit is never reached; it is there because f64 rounding grows with t.
- **What fails.** An enclosure that lies wholly more than 1e-4 above or below the expansion. A wide enclosure at a low precision still passes, because it contains the expansion.
- **Why 1e-4.** Measured at 301 heights per band, the expansion is within 2.2e-9 of theta on [2 pi, 14], 1.5e-8 up to 1e7 and 1.3e-6 up to 1e9. The error to catch is 6.28.
- **How it surfaces.** A new `ThetaError` variant that names the height. The existing paths carry it: the self-check reports it with exit 5, and anywhere later it is an internal fault with exit 6. Neither prints a verdict.

Theta is evaluated once per Z value and per Gram point, and the comparison is a few f64 operations. At N = 5, three runs each: 6.36, 6.41 and 6.42 s with the check, 6.53, 6.56 and 6.64 s without.

`asymptotic_theta` also seeds the Gram-point search. The two uses do not weaken each other: the search only proposes a point, and the enclosure decides.

## What this does not catch

- An error below 1e-4 above height 300. The self-check does not reach there, and Euler-Maclaurin runs only below 200 and in the self-check. In the measurements above, errors up to 1e-3 there left the count and the verdict correct.
- The same mistake made in both the enclosure and the expansion.

## Rejected alternatives

- **Check only at the self-check's eight points and at the top height.** It costs the same, needs more code and misses an error that starts between them.
- **A second certified theta by another method**, such as numerical integration. It would catch smaller errors, which change no verdict, and it would add about as much code as theta itself.
- **Compare the count with a table of known N(T).** It works only for the tabulated heights and would hide an error in between.

## Verification

- The existing `theta.rs` tests keep passing, including those at the lowest and highest precision.
- The scratch experiment above is repeated on the finished code: the same error table, with every multiple of 2 pi refused.
- N = 6 runs before and after give the same count, 1747146, and the same table.

## Requirements

- **R1.** `ThetaContext::theta` returns an error, not an enclosure, when t is in [2 pi, 1e9] and its enclosure lies wholly above `asymptotic_theta(t) + 1e-4` or wholly below `asymptotic_theta(t) - 1e-4`.
- **R2.** The error is a new `ThetaError` variant whose message is `theta at t = <t> disagrees with its asymptotic expansion`, with `<t>` the height as f64 prints it.
- **R3.** An enclosure that contains any value within 1e-4 of the expansion is returned unchanged, whatever its width.
- **R4.** Outside [2 pi, 1e9], `ThetaContext::theta` behaves as before.
- **R5.** Unit tests cover, on the comparison itself: an enclosure shifted by +2 pi, by -2 pi, by just over and just under 1e-4 on each side, a wide enclosure that contains the expansion, and heights just below 2 pi, at the first f64 not below 2 pi, at 1e9 and just above 1e9.
- **R6.** A test shows that the failure reaches `Display` through `ZError` and `ZFault` with the height in it.
- **R7.** `zeta/README.md`, the doc comment of `self_check` in `zfun.rs` and `zeta/zeta-rs/CLAUDE.md` say what the self-check catches in theta and what the new check adds; no text says that a theta error is invisible.
- **R8.** The Backlog row "zeta self-check shares theta" is removed.
- **V1.** On a scratch copy of the finished code with theta shifted by -2 pi, +2 pi and -4 pi, at every height and only above 301 and 9990, no run at N = 3 or N = 4 prints `RH verified`, and each exits 5 or 6.
- **V2.** N = 6 on the same machine gives 1747146 zeros before and after, a byte-identical table, and a median of three elapsed times within 3 % of the median before.
- **V3.** `mutation-rs` reports no missed mutant for `zeta-rs`.
- **N1.** No change to any printed line, exit code or file of a run whose theta is right.
- **N2.** No new dependency.
- **N3.** No change to how theta itself is computed.

## Multi-Lens Review

(pending)
