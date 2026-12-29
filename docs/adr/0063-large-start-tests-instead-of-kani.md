# ADR-0063: Test the sieve at large starts instead of adopting Kani

**Date:** 2026-12-28
**Status:** Accepted

## Context

Two Backlog rows proposed Kani, a bounded model checker for Rust, because index, offset and overflow bugs in the pure-integer crates are only sampled by tests. A trial was designed on `sieve_segment`, which `prime` and `twin-primes` share: check it with Kani, and plant bugs to see whether Kani catches any that tests miss.

The review of that design asked what a cheap test with well-chosen large numbers would catch. Ten slips were then planted, one at a time, in a scratch copy of each crate, and all tests were run:

| Slip in `sieve_segment` | `prime` | `twin-primes` |
| --- | --- | --- |
| `lo` as `u32` in the remainder | new test only | new test only |
| start index from a `u32` | new test only | new test only |
| result as `u32` | new test only | new test only |
| prime as `u16` | new test only | new test only |
| `lo` as `i32` in the remainder | also an older test | new test only |
| remainder through `f64` | new test only | not caught: exact below 2^53 |
| count of odd numbers through `f64` | new test only | not caught: exact below 2^53 |
| first multiple 2p too far | also older tests | also older tests |
| `limit` itself left out | also an older test | older test only |
| one more step of the marking loop, kept inside the bitset | not caught: changes nothing | not caught: changes nothing |

The new test starts near 2^31, 2^32, 2^53, the square of the largest sieving prime and the largest N, and takes 0.03 s or less.

## Decision

- **`prime` and `twin-primes` test `sieve_segment` at large starts** (`test_sieve_segment_at_large_starts`). The expected list comes from trial division, not from the sieve. `twin-primes` leaves out 2^53, which is above its largest N.
- **Kani is not adopted, and the trial is not run.** Both Backlog rows are closed.

## Consequences

- A change that squeezes a value of the sieve into too few bits now fails `make test`, for every such slip in the table that can do harm.
- There is no proof that `sieve_segment` is right for every start up to 10^18. Kani might have given one, for short segments and a few primes. Nobody has measured whether it can.
- `goldbach` needs no such test. Its largest N is 10^8, so every number it sieves is below 2^31.
- The other pure-integer crates (`amicable`, `collatz`, `sq`) were not measured. Closing the rows for them rests on judgement.
- A bug that a user could hit and that a test with well-chosen inputs could not reasonably have caught is the reason to look at Kani again.

## Rejected alternatives

- **Run the full trial.** In the review, a Python model of the sieve was given 28 harmful slips. Small and random cases caught 24, and starts within 9 of 2^32 caught the other four. Planting bugs would have ended in "not worth it" by construction.
- **Run Kani once on the unchanged code.** It could answer whether Kani copes with this function, at the price of a new tool, and no known bug needs the answer.
- **Verus.** Rejected on 2026-11-13: its proof annotations cost 3-10x the code, GMP can only be trusted, and its rayon support is limited.

## Related

- Spec `docs/superpowers/specs/2026-12-28-kani-trial-design.md`: the retired trial and its reviews.
