# ADR-0063: Test the sieve at large starts instead of adopting Kani

**Date:** 2026-12-28
**Status:** Accepted

## Context

Two Backlog rows proposed Kani, a bounded model checker for Rust, because index, offset and overflow bugs in the pure-integer crates are only sampled by tests. A trial was designed on `sieve_segment`, which `prime` and `twin-primes` share: check it with Kani, and plant bugs to see whether Kani catches any that tests miss.

The review of that design asked what a cheap test with well-chosen large numbers would catch, and a scratch copy of the crates gave the answer. In `prime`, six planted slips passed every test of the day. Five squeeze a start, an index or a result into 32 bits or an `f64`, and one squeezes a prime into 16 bits. In `twin-primes`, five such slips passed, all of 32 or 16 bits. One test with starts near 2^31, 2^32, 2^53, the square of the largest sieving prime and the largest N catches all eleven in 0.03 s.

## Decision

- **`prime` and `twin-primes` test `sieve_segment` at large starts** (`test_sieve_segment_at_large_starts`). The expected list comes from trial division, not from the sieve. `twin-primes` leaves out 2^53, which is above its largest N.
- **Kani is not adopted, and the trial is not run.** Both Backlog rows are closed.

## Consequences

- A change that breaks the sieve only at large numbers now fails `make test`.
- There is no proof that `sieve_segment` is right for every start up to 10^18. Kani might have given one, for short segments and a few primes. Nobody has measured whether it can.
- `goldbach` needs no such test. Its largest N is 10^8, so every number it sieves is below 2^31.
- The other pure-integer crates (`amicable`, `collatz`, `sq`) were not measured. Closing the rows for them rests on judgement.
- A bug that a user could hit and that a test with well-chosen inputs could not reasonably have caught is the reason to look at Kani again.

## Rejected alternatives

- **Run the full trial.** On a Python model of the sieve, a test like this one caught all 28 harmful slips tried. Planting bugs would have ended in "not worth it" by construction.
- **Run Kani once on the unchanged code.** It could answer whether Kani copes with this function, at the price of a new tool, and no known bug needs the answer.
- **Verus.** Rejected on 2026-11-13: its proof annotations cost 3-10x the code, GMP can only be trusted, and its rayon support is limited.

## Related

- Spec `docs/superpowers/specs/2026-12-28-kani-trial-design.md`: the retired trial and its reviews.
