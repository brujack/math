# ADR-0063: Test the sieve at large starts instead of adopting Kani

**Date:** 2026-12-28
**Status:** Accepted

## Context

Two Backlog rows proposed Kani, a bounded model checker for Rust, because index, offset and overflow bugs in the pure-integer crates are only sampled by tests. A trial was designed on `sieve_segment`, which `prime` and `twin-primes` share: check it with Kani, and plant bugs to see whether Kani catches any that tests miss.

The review of that design asked what a cheap test with well-chosen large numbers would catch. Eleven slips were then planted, one at a time, in a scratch copy of each crate, and all tests were run in debug builds:

| Slip in `sieve_segment` | `prime` | `twin-primes` |
| --- | --- | --- |
| `let rem = (lo as u32 as u64) % p;` | new tests only | new tests only |
| `let rem = (lo as i32 as i64).unsigned_abs() % p;` | new tests only | new tests only |
| `(s as u32 as u64).wrapping_sub(lo) / 2` as the first index | new tests only | new tests only |
| `(lo as u32 + (i as u32) * 2) as u64` as the result | new tests only | new tests only |
| `let p = p as u16 as u64;` before the remainder | new tests only | new tests only |
| `let step = p as u16 as usize;` | new tests only | new tests only |
| `let rem = (lo as f64 % p as f64) as u64;` | new tests only | not caught: exact below 2^53 |
| `((hi as f64 - lo as f64) / 2.0).ceil()` as the count | new tests only | not caught: exact below 2^53 |
| first multiple 2p too far | also older tests | also older tests |
| `limit` itself left out | also an older test | older test only |
| `while idx <= n`, kept inside the bitset | not caught: changes nothing | not caught: changes nothing |

The two new tests take less than 0.1 s together.

## Decision

- **`prime` and `twin-primes` test `sieve_segment` at large starts.** `test_sieve_segment_at_large_starts` starts near 2^31, 2^32, 2^53, the largest prime square within the program's range, and the largest N. `twin-primes` leaves out 2^53, which is above its largest N. `test_sieve_segment_marks_every_multiple_of_a_prime_above_u16` sieves a segment of the real size with the prime 65,537. The expected lists come from trial division, not from the sieve.
- **Kani is not adopted, and the trial is not run.** Both Backlog rows are closed.

## Consequences

- A change that squeezes a value of the sieve into too few bits now fails `make test`, for every such slip in the table that can do harm.
- There is no proof that `sieve_segment` is right for every start up to 10^18. Kani might have given one, for short segments and a few primes. Nobody has measured whether it can.
- `goldbach` needs no such test. Its largest N is 10^8, so every number it sieves is below 2^31.
- The other pure-integer crates (`amicable`, `collatz`, `sq`) were not measured. Closing the rows for them rests on judgement.
- A bug that a user could hit and that a test with well-chosen inputs could not reasonably have caught is the reason to look at Kani again.

## Rejected alternatives

- **Run the full trial.** In the review, a Python model of the sieve gave a wrong result or an overflow for 28 of 31 slips. Small and random cases caught 24, and starts within 9 of 2^32 caught the other four. Planting bugs would have ended in "not worth it" by construction.
- **Run Kani once on the unchanged code.** It could answer whether Kani copes with this function, at the price of a new tool, and no known bug needs the answer.
- **Verus.** Rejected on 2026-11-13: its proof annotations cost 3-10x the code, GMP can only be trusted, and its rayon support is limited.

## Related

- Spec `docs/superpowers/specs/2026-12-28-kani-trial-design.md`: the retired trial and its reviews.
